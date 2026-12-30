"""Run independent CAD tasks on a warm pool of worker processes (exact B-rep results).

A task is ``('package.module:function', spec)``: ``function(spec) -> (parts, extra)``
where ``spec`` is JSON-ready and ``parts`` carry live ``_shape`` solids. Workers
send back the parts as binary BRep (``shape_cache.dumps``), so results are
bit-identical to an in-process run. Every result goes through ``shape_cache``
(memory + disk), identical specs are built once.

* ``FORMA_CAD_WORKERS=0`` (or a single task, or inside a worker) runs in-process.
* A crashed worker (OpenCascade segfault) breaks only the pool: the pending tasks
  are retried once in a fresh pool, then a clean Italian ``ValueError`` is raised
  instead of killing the API server.
* Progress (``forma.cad.progress``) is reported from the parent process, one step
  per finished task; waiting is a cancel checkpoint.
"""
from __future__ import annotations

import atexit
import copy
import importlib
import os
import sys
import threading
from multiprocessing import context as _mpctx
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool

from . import shape_cache

CRASH_MESSAGE = ('Il motore geometrico (OpenCascade) si è interrotto durante la generazione di «{label}». '
                 'Riprova; se succede ancora cambia leggermente le misure del pezzo.')

_pool: ProcessPoolExecutor | None = None
_pool_size = 0
_pool_used = 0                    # tasks given to the current pool
_pool_lock = threading.RLock()
TASKS_PER_WORKER = 40             # then the pool is replaced: OCC memory only grows


# ---------------------------------------------------------------------------- config
def in_worker() -> bool:
    return os.environ.get('FORMA_CAD_IN_WORKER') == '1'


def workers() -> int:
    """Pool size: ``FORMA_CAD_WORKERS`` or (CPU cores - 1, at most 8, limited by RAM); 0 inside a worker."""
    if in_worker():
        return 0
    env = os.environ.get('FORMA_CAD_WORKERS')
    if env in (None, ''):
        env = os.environ.get('FORMA_CASTLE_WORKERS')  # older name used by the castle layouts
    if env not in (None, ''):
        try:
            return max(0, int(env))
        except ValueError:
            return 0
    return max(0, min(8, (os.cpu_count() or 2) - 1, _ram_cap()))


def _ram_cap() -> int:
    """Limit workers by memory: a heavy CAD worker can peak around 1 GB.

    About one worker every 4 GB of RAM (16 GB → 4); only 2 under pytest, where several
    suites often run side by side. ``FORMA_CAD_WORKERS`` overrides all of this."""
    try:
        total = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (ValueError, OSError, AttributeError):
        total = 8 << 30
    cap = max(1, int(total / (4 << 30)))
    if 'PYTEST_CURRENT_TEST' in os.environ or 'pytest' in os.path.basename(sys.argv[0] if sys.argv else ''):
        cap = min(cap, 2)
    return cap


def _progress():
    try:
        from . import progress
        return progress
    except Exception:  # pragma: no cover - progress module missing: silent no-ops
        class _Nop:
            def __getattr__(self, _):
                return lambda *a, **k: None
        return _Nop()


# ---------------------------------------------------------------------------- worker side
def _init_worker(salt=None, family_salts=None):
    os.environ['FORMA_CAD_IN_WORKER'] = '1'
    os.environ['OMP_NUM_THREADS'] = '1'
    import forma.cad  # noqa: F401  (installs the OCP speed patches)
    import cadquery  # noqa: F401
    # same cache keys as the parent even if a source file changed after it started
    # (otherwise a worker misses the parent's entries and rebuilds whole recipes)
    if salt:
        shape_cache._salt = salt
    if family_salts:
        shape_cache._family_salts.update(family_salts)


def resolve(fn_path: str):
    mod, _, name = fn_path.partition(':')
    return getattr(importlib.import_module(mod), name)


def call(fn_path: str, spec):
    out = resolve(fn_path)(spec)
    if isinstance(out, tuple):
        return out[0], (out[1] if len(out) > 1 else None)
    return out, None


def _worker_run(fn_path: str, spec) -> bytes:
    parts, extra = call(fn_path, spec)
    return shape_cache.dumps(parts, extra, mesh=True)  # preview meshes made here, in parallel


def _noop(_=None):
    return os.getpid()


# ---------------------------------------------------------------------------- pool
_tls = threading.local()


def _install_no_main():
    from multiprocessing import spawn
    if getattr(spawn.get_preparation_data, '_forma', False):
        return
    original = spawn.get_preparation_data

    def get_preparation_data(name):
        d = original(name)
        if getattr(_tls, 'no_main', False):
            d.pop('init_main_from_path', None)
            d.pop('init_main_from_name', None)
        return d
    get_preparation_data._forma = True
    spawn.get_preparation_data = get_preparation_data


class _Process(_mpctx.SpawnProcess):
    """Spawned worker that does NOT re-run the parent's ``__main__``: workers only need
    importable ``forma`` modules, and re-running a launcher or an ad-hoc script without
    the ``if __name__ == '__main__'`` guard would be slow or crash every worker."""

    @staticmethod
    def _Popen(process_obj):
        _install_no_main()
        _tls.no_main = True
        try:
            return _mpctx.SpawnProcess._Popen(process_obj)
        finally:
            _tls.no_main = False


class _Context(_mpctx.SpawnContext):
    Process = _Process


def _spawn_context():
    return _Context()


def _get_pool(n: int) -> ProcessPoolExecutor:
    global _pool, _pool_size, _pool_used
    with _pool_lock:
        if _pool is None or _pool_size != n:
            if _pool is not None:
                _pool.shutdown(wait=False, cancel_futures=True)
            kw = dict(max_workers=n, mp_context=_spawn_context(), initializer=_init_worker,
                      initargs=(shape_cache.code_salt(), shape_cache.all_family_salts()))
            # not max_tasks_per_child: workers that reach it may not be replaced while tasks are
            # still queued, and the wait never ends (CPython gh-115634). See _retire_if_used.
            _pool = ProcessPoolExecutor(**kw)
            _pool_size, _pool_used = n, 0
        return _pool


def _submit(batch, n):
    """Give a batch to the pool, atomically: another request cannot retire it in between."""
    global _pool_used
    with _pool_lock:
        pool = _get_pool(n)
        futs = {pool.submit(_worker_run, fn, spec): k for k, (fn, spec, _) in batch}
        _pool_used += len(futs)
    return pool, futs


def _retire_if_used(pool, n):
    """Replace a pool that has done its share; tasks other requests gave it still finish."""
    global _pool
    with _pool_lock:
        if _pool is pool and _pool_used >= TASKS_PER_WORKER * n:
            _pool = None
            pool.shutdown(wait=False)


def _reset_pool(broken: ProcessPoolExecutor | None = None):
    global _pool
    with _pool_lock:
        if _pool is not None and (broken is None or _pool is broken):
            try:
                _pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            _pool = None


def shutdown():
    _reset_pool()


atexit.register(shutdown)


def warm():
    """Start the workers now (imports take a few seconds) without waiting for them."""
    n = workers()
    if n < 2:
        return
    try:
        pool = _get_pool(n)
        for _ in range(n):
            pool.submit(_noop)
    except Exception:
        pass


def warm_async():
    threading.Thread(target=warm, daemon=True).start()


# ---------------------------------------------------------------------------- API
def run(tasks, labels=None):
    """``tasks``: list of (fn_path, spec). Returns, in order, (parts copies, extra) per task."""
    pg = _progress()
    labels = list(labels) if labels else [None] * len(tasks)
    keys = [shape_cache.key_for('task:' + fn, spec) for fn, spec in tasks]
    results: dict[str, tuple] = {}
    todo, seen = [], set()
    for k, (fn, spec), lab in zip(keys, tasks, labels):
        if k in seen:
            continue
        seen.add(k)
        hit = shape_cache.get(k)
        if hit is not None:
            results[k] = hit
        else:
            todo.append((k, fn, spec, lab))
    total = len(todo)
    state = dict(done=0)

    def finished(k, parts, extra, data=None):
        shape_cache.put(k, parts, extra, data=data)
        results[k] = (parts, extra)
        state['done'] += 1
        pg.report(state['done'], total, None)

    n = workers()
    if total >= 2 and n >= 2:
        _run_pool(todo, n, finished, pg)
    else:
        for k, fn, spec, lab in todo:
            if lab:
                pg.report(state['done'], total, lab)
            else:
                pg.heartbeat()
            parts, extra = call(fn, spec)
            finished(k, parts, extra)
    return [(shape_cache.copy_parts(results[k][0]), copy.deepcopy(results[k][1])) for k in keys]


def _run_pool(todo, n, finished, pg):
    pending = {k: (fn, spec, lab) for k, fn, spec, lab in todo}
    crashes = 0
    while pending:
        pool, futs = None, {}
        try:
            pool, futs = _submit(list(pending.items())[:TASKS_PER_WORKER * n], n)
            waiting = set(futs)
            while waiting:
                ready, waiting = wait(waiting, timeout=.5, return_when=FIRST_COMPLETED)
                pg.heartbeat()  # cancel checkpoint while workers run
                for f in ready:
                    k = futs[f]
                    data = f.result()  # re-raises the generator's own error (e.g. ValueError)
                    parts, extra = shape_cache.loads(data)
                    finished(k, parts, extra, data)
                    lab = pending.pop(k)[2]
                    if lab:
                        pg.stage(lab)
            _retire_if_used(pool, n)
        except BrokenProcessPool:
            _reset_pool(pool)
            crashes += 1
            if crashes == 2:
                lab = next((v[2] for v in pending.values() if v[2]), None) or 'un pezzo'
                raise ValueError(CRASH_MESSAGE.format(label=lab)) from None
        except Exception as e:
            for f in futs:
                f.cancel()
            if not _is_generator_error(e):
                _terminate(pool)  # cancelled by the client: stop the running workers too
            raise
        except BaseException:
            for f in futs:
                f.cancel()
            _terminate(pool)
            raise


def _is_generator_error(e) -> bool:
    try:
        from .progress import Cancelled
        return not isinstance(e, Cancelled)
    except Exception:  # pragma: no cover
        return True


def _terminate(pool):
    """Kill the pool's processes (a long OCC boolean cannot be interrupted otherwise)."""
    for proc in list((getattr(pool, '_processes', None) or {}).values()):
        try:
            proc.terminate()
        except Exception:
            pass
    _reset_pool(pool)


# ---------------------------------------------------------------------------- test helpers
def crash_task(spec):
    """Deliberately kill the worker process (tests of the crash recovery)."""
    if in_worker():
        os._exit(int(spec.get('code', 3)))
    raise RuntimeError('crash_task must run in a worker')


def echo_task(spec):
    """Tiny task (tests): a box part of the given size."""
    import cadquery as cq
    from .model import create
    p = create('track_part', {}, (0, 0, 0), spec.get('name', 'Cubo'))
    p['_shape'] = cq.Solid.makeBox(*spec['size'])
    return [p], {'pid': os.getpid()}
