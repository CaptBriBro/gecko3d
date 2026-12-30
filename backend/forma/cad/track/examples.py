"""Curated example layouts of every family, plus the geometric checks they pass.

Each family keeps its examples in ``families/<family>_examples.py``::

    CROSSING_CLEARANCE = 75.     # min. vertical gap (mm) between deck undersides at a crossing
    EXAMPLES = [dict(id=..., label=..., description=..., items=[...], elevation=0,
                     supports=True, vehicle=False, closed=True, tags=[...]), ...]

The module is optional and loaded lazily: a family without it simply has no
examples. ``check_example`` is what the tests (and anyone adding examples) use
to prove that a layout closes, stays above the floor, crosses itself only with
enough headroom and never puts a support column on a lower stretch of track.
"""
from copy import deepcopy
from importlib import import_module
import math

import numpy as np

_FIELDS = ('id', 'label', 'description', 'items', 'elevation', 'supports', 'vehicle', 'closed', 'tags', 'train')


def _module(fid: str):
    try:
        return import_module(f'.families.{fid}_examples', __package__)
    except ImportError:
        return None


def _item(it) -> dict:
    if isinstance(it, str):
        it = {'piece': it}
    out = {'piece': str(it['piece']), 'options': dict(it.get('options') or {})}
    if it.get('path'):
        out['path'] = dict(it['path'])
    return out


def _train(t) -> dict | None:
    """Default convoy of an example (for the run simulator / vehicle panel), or None.

    Accepts ``{'modules': 0}``, ``{'lead': id, 'modules': n, 'module': id}`` or
    ``{'lead': id, 'modules': [id, ...]}`` (one module style per convoy: the first id)."""
    if not t:
        return None
    mods = t.get('modules', 0)
    style = str(t.get('module') or t.get('module_style') or 'auto')
    if isinstance(mods, (list, tuple)):
        if mods and style == 'auto':
            style = str(mods[0])
        mods = len(mods)
    return dict(style=str(t.get('lead') or t.get('style') or 'auto'), modules=max(0, min(8, int(mods))),
                module_style=style, options=dict(t.get('options') or {}))


def normalize(ex: dict) -> dict:
    """Fill the defaults of one example (pieces may be given as bare ids)."""
    out = dict(id=str(ex['id']), label=str(ex.get('label') or ex['id']), description=str(ex.get('description', '')),
               items=[_item(i) for i in ex['items']], elevation=float(ex.get('elevation', 0)),
               supports=bool(ex.get('supports', True)), vehicle=bool(ex.get('vehicle', False)),
               closed=bool(ex.get('closed', True)), tags=[str(t) for t in ex.get('tags', [])],
               train=_train(ex.get('train')))
    return {k: out[k] for k in _FIELDS}


def load_examples(fid: str) -> list[dict]:
    """Normalised examples of family ``fid`` ([] if it has none or they are broken)."""
    mod = _module(fid)
    if mod is None:
        return []
    try:
        return [normalize(e) for e in deepcopy(getattr(mod, 'EXAMPLES', []))]
    except (KeyError, TypeError, ValueError):
        return []


def crossing_clearance(fid: str, default: float = 60.) -> float:
    mod = _module(fid)
    return float(getattr(mod, 'CROSSING_CLEARANCE', default)) if mod else default


def layout_settings(fid: str, ex: dict, **kw):
    """TrackLayoutSettings of an example (``kw`` overrides, e.g. layout='print')."""
    from ...domain.track import TrackLayoutSettings
    data = dict(kind='track_layout', family=fid, items=ex['items'], elevation=ex['elevation'],
                supports=ex['supports'], vehicle=ex['vehicle'])
    data.update(kw)
    return TrackLayoutSettings.model_validate(data)


def check_example(fam, ex: dict, clearance: float | None = None) -> dict:
    """Plan an example and list what is wrong with it (empty ``issues`` = good).

    Checks: declared closure; joints on the support grid; nothing below the
    floor; open courses end on the floor; wherever the track passes over itself
    (points far apart along the track but closer than a deck width in plan) the
    vertical gap is at least ``clearance``; no elevated joint (support column)
    stands on a lower stretch of track.
    """
    from . import plan_layout
    from ...domain.track import TrackLayoutItem
    clearance = crossing_clearance(fam.id) if clearance is None else clearance
    items = [TrackLayoutItem.model_validate(i) for i in ex['items']]
    plan = plan_layout(fam, items, ex['elevation'])
    issues = []
    step = fam.height_step
    if ex['closed'] and not plan['closed']:
        issues.append(f'non si chiude: scarto {plan["closure_gap"]:.2f} mm, {plan["closure_yaw"]:.2f}°')
    joints = [p['start'] for p in plan['pieces']] + [plan['pieces'][-1]['end']]
    for j in joints:
        if abs(j[2] / step - round(j[2] / step)) > 1e-3:
            issues.append(f'giunto a quota {j[2]:.2f} mm fuori passo {step:g}')
            break
    pts, arc = [], []
    s = 0.
    for p in plan['pieces']:
        for k, q in enumerate(p['points']):
            if pts and k:
                s += math.dist(pts[-1], q)
            if k or not pts:
                pts.append(q)
                arc.append(s)
    P = np.array(pts)
    A = np.array(arc)
    total = A[-1]
    zmin = float(P[:, 2].min())
    if zmin < -1e-6:
        issues.append(f'scende sotto il pavimento ({zmin:.1f} mm)')
    if not ex['closed'] and abs(plan['pieces'][-1]['end'][2]) > 1e-6:
        issues.append(f'il percorso aperto finisce a {plan["pieces"][-1]["end"][2]:.0f} mm invece che a terra')
    width = fam.deck_width + 2             # decks closer than this in plan overlap
    sep = 2.5 * (fam.deck_width + 10)      # closer along the track = same stretch
    dA = np.abs(A[:, None] - A[None, :])
    if ex['closed']:
        dA = np.minimum(dA, total - dA)
    dxy = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
    dz = np.abs(P[:, None, 2] - P[None, :, 2])
    bad = (dA > sep) & (dxy < width) & (dz < clearance - 1e-6)
    crossings = int(((dA > sep) & (dxy < width)).sum() // 2)
    if bad.any():
        i, j = np.argwhere(bad)[0]
        issues.append(f'incrocio senza spazio: ({P[i, 0]:.0f}, {P[i, 1]:.0f}) dislivello {dz[i, j]:.0f} mm < {clearance:g} mm')
    spec = fam.support_spec()
    reach = fam.deck_width / 2 + spec.foot / 2 + 4
    for j in joints:
        if j[2] <= 1e-6:
            continue
        sj = A[np.argmin(np.hypot(P[:, 0] - j[0], P[:, 1] - j[1]) + np.abs(P[:, 2] - j[2]))]
        far = np.abs(A - sj)
        if ex['closed']:
            far = np.minimum(far, total - far)
        hit = (far > sep) & (np.hypot(P[:, 0] - j[0], P[:, 1] - j[1]) < reach) & (P[:, 2] < j[2] - 1e-6)
        if hit.any():
            issues.append(f'il sostegno del giunto ({j[0]:.0f}, {j[1]:.0f}, {j[2]:.0f}) poggia su un tratto più basso')
            break
    xs, ys = P[:, 0], P[:, 1]
    return dict(plan=plan, issues=issues, crossings=crossings, zmin=zmin, zmax=float(P[:, 2].max()),
                size=(float(xs.max() - xs.min()), float(ys.max() - ys.min())), length=float(total))


def support_count(fam, ex: dict) -> int:
    """Exact number of support parts ``generate_layout`` adds (foot + risers + head each)."""
    from . import plan_layout
    from ...domain.track import TrackLayoutItem
    if not ex['supports']:
        return 0
    plan = plan_layout(fam, [TrackLayoutItem.model_validate(i) for i in ex['items']], ex['elevation'])
    seen, n = set(), 0
    step = fam.support_spec().step
    for p in plan['pieces']:
        for x, y, z, _ in (p['start'], p['end']):
            key = (round(x, 2), round(y, 2), round(z, 2))
            if z > 1e-6 and key not in seen:
                seen.add(key)
                n += round(z / step) + 1
    return n
