"""Progress reporting for long CAD jobs (percent bar, stall detection, cancel).

The client picks a ``progress_id`` (header ``X-Progress-Id``), polls
``GET /api/progress/{id}`` while the request runs and may cancel it with
``POST /api/progress/{id}/cancel``.

Endpoint side (already done for /cad/mechanical and /cad/mesh)::

    with progress.task(progress_id, span=(0, .85), label='Generazione'):
        result = service.execute(...)

Generator side (any CAD module, no plumbing needed: a contextvar carries the
active task; every call is a cheap no-op when no task is active)::

    from forma.cad import progress

    for i, s in enumerate(structures):
        progress.report(i, len(structures), f'Torre {i + 1} di {len(structures)}')
        build(s)

    with progress.span(0, .7, 'Mura e torri'):      # this block fills 0–70 % of the
        for i, w in enumerate(walls):                # current range (nesting maps
            progress.report(i, len(walls))           # into the parent range)
            ...
    with progress.span(.7, 1, 'Decori'):
        for d in progress.each(decor, 'Decoro'):     # report() per item
            ...

    progress.stage('Unione dei pezzi')               # label + heartbeat only
    progress.heartbeat()                             # heartbeat + cancel check only

Rules:
* fractions only grow (a report lower than the current value only updates the
  label and the heartbeat), so nested/overlapping reports never move the bar back;
* every call is also a heartbeat (``updated_at``) and a cancel checkpoint: after
  ``cancel(id)`` the next call raises :class:`Cancelled` (an ``Exception`` that
  is not a ``ValueError``, so validation handlers don't turn it into a 400);
* a single long OCC operation cannot report: the client judges staleness from
  ``idle_seconds``. Report before long fuses/cuts, not after;
* entries expire 10 minutes after their last update.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Iterable, Iterator, TypeVar

EXPIRE_SECONDS = 600.0
MAX_ENTRIES = 500
_T = TypeVar('_T')


class Cancelled(Exception):
    """Raised at the next checkpoint after the client cancelled the job."""

    def __init__(self, message: str = 'Calcolo annullato'):
        super().__init__(message)


@dataclass
class _Entry:
    id: str
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    fraction: float = 0.0
    label: str = ''
    done: bool = False
    error: str | None = None
    cancelled: bool = False


@dataclass(frozen=True)
class _Ctx:
    entry: _Entry
    lo: float
    hi: float


_lock = threading.Lock()
_entries: dict[str, _Entry] = {}
_current: ContextVar[_Ctx | None] = ContextVar('forma_progress', default=None)


def _now() -> float:
    return time.time()


def _purge(now: float) -> None:
    for k in [k for k, e in _entries.items() if now - e.updated_at > EXPIRE_SECONDS]:
        del _entries[k]
    if len(_entries) > MAX_ENTRIES:
        for k, _ in sorted(_entries.items(), key=lambda kv: kv[1].updated_at)[: len(_entries) - MAX_ENTRIES]:
            del _entries[k]


def _clean_id(progress_id: str | None) -> str | None:
    if not progress_id:
        return None
    pid = str(progress_id).strip()[:100]
    return pid or None


@contextmanager
def task(progress_id: str | None, span: tuple[float, float] = (0.0, 1.0), label: str = '') -> Iterator[None]:
    """Make ``progress_id`` the active task in this context for the block.

    ``span`` is the part of the overall bar this request fills (a client may
    run several requests under one id, e.g. generation 0–0.85 then meshing
    0.85–1). The entry is (re)started when ``span`` starts at 0; it is marked
    ``done`` when a block whose span ends at 1 finishes without error.
    """
    pid = _clean_id(progress_id)
    if pid is None:
        yield
        return
    lo, hi = max(0.0, min(1.0, span[0])), max(0.0, min(1.0, span[1]))
    if hi < lo:
        lo, hi = hi, lo
    now = _now()
    with _lock:
        _purge(now)
        entry = _entries.get(pid)
        if entry is None or (lo == 0.0 and not entry.cancelled):
            entry = _Entry(pid, started_at=now, updated_at=now)
            _entries[pid] = entry
        entry.fraction = max(entry.fraction, lo)
        entry.done = False
        entry.error = None
        entry.updated_at = now
        if label:
            entry.label = label
    token = _current.set(_Ctx(entry, lo, hi))
    try:
        if entry.cancelled:
            raise Cancelled()
        yield
    except Cancelled as e:
        with _lock:
            entry.error = str(e)
            entry.updated_at = _now()
        raise
    except Exception as e:  # noqa: BLE001 - recorded for the poller, then re-raised
        with _lock:
            entry.error = str(e)[:300] or e.__class__.__name__
            entry.updated_at = _now()
        raise
    else:
        with _lock:
            entry.fraction = max(entry.fraction, hi)
            entry.updated_at = _now()
            if hi >= 1.0:
                entry.done = True
    finally:
        _current.reset(token)


def active() -> bool:
    return _current.get() is not None


def _touch(ctx: _Ctx, fraction: float | None, label: str | None) -> None:
    with _lock:
        e = ctx.entry
        if e.cancelled:
            raise Cancelled()
        if fraction is not None:
            f = ctx.lo + (ctx.hi - ctx.lo) * max(0.0, min(1.0, fraction))
            e.fraction = max(e.fraction, min(f, 0.999 if not e.done else 1.0))
        if label:
            e.label = str(label)[:120]
        e.updated_at = _now()


def report(done: float, total: float, label: str | None = None) -> None:
    """``done`` of ``total`` steps of the current range are finished."""
    ctx = _current.get()
    if ctx is None:
        return
    frac = (done / total) if total and total > 0 else 0.0
    _touch(ctx, frac, label)


def fraction(value: float, label: str | None = None) -> None:
    """Set the current range to ``value`` (0–1)."""
    ctx = _current.get()
    if ctx is None:
        return
    _touch(ctx, value, label)


def stage(label: str) -> None:
    """New stage label + heartbeat + cancel checkpoint (bar unchanged)."""
    ctx = _current.get()
    if ctx is None:
        return
    _touch(ctx, None, label)


def heartbeat() -> None:
    """Heartbeat + cancel checkpoint, label and bar unchanged (cheap: call it
    before any long kernel operation)."""
    ctx = _current.get()
    if ctx is None:
        return
    _touch(ctx, None, None)


checkpoint = heartbeat


@contextmanager
def span(start: float, end: float, label: str | None = None) -> Iterator[None]:
    """Map reports inside the block to ``start``–``end`` of the current range."""
    ctx = _current.get()
    if ctx is None:
        yield
        return
    w = ctx.hi - ctx.lo
    s, t = max(0.0, min(1.0, start)), max(0.0, min(1.0, end))
    sub = _Ctx(ctx.entry, ctx.lo + w * s, ctx.lo + w * max(s, t))
    _touch(sub, 0.0, label)
    token = _current.set(sub)
    try:
        yield
        _touch(sub, 1.0, None)
    finally:
        _current.reset(token)


def each(items: Iterable[_T], label: str | None = None) -> Iterator[_T]:
    """Iterate and report ``i / n`` before each item ("<label> i di n")."""
    seq = list(items)
    n = len(seq)
    for i, it in enumerate(seq):
        report(i, n, f'{label} {i + 1} di {n}' if label else None)
        yield it
    report(n, n)


# ----------------------------------------------------------------- client side

def get(progress_id: str) -> dict | None:
    """JSON-ready snapshot, or None when unknown/expired."""
    pid = _clean_id(progress_id)
    if pid is None:
        return None
    now = _now()
    with _lock:
        _purge(now)
        e = _entries.get(pid)
        if e is None:
            return None
        return dict(
            id=e.id,
            fraction=round(e.fraction, 4),
            label=e.label,
            started_at=e.started_at,
            updated_at=e.updated_at,
            elapsed=round(now - e.started_at, 2),
            idle_seconds=round(now - e.updated_at, 2),
            done=e.done,
            error=e.error,
            cancelled=e.cancelled,
        )


def cancel(progress_id: str) -> bool:
    """Ask the job to stop at its next checkpoint. Unknown ids are remembered
    (the cancel may arrive before the request starts). Returns True if known."""
    pid = _clean_id(progress_id)
    if pid is None:
        return False
    now = _now()
    with _lock:
        _purge(now)
        e = _entries.get(pid)
        known = e is not None
        if e is None:
            e = _Entry(pid, started_at=now, updated_at=now)
            _entries[pid] = e
        e.cancelled = True
        e.updated_at = now
        return known


def clear() -> None:
    """Forget everything (tests)."""
    with _lock:
        _entries.clear()
