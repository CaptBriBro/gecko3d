"""Supports that always rest on the floor (or on a common plinth), shared by every family.

Two kinds of supports:

* **joint supports** (``supports.support_parts``) under the level joints: foot (step/2) +
  risers (step) + head with cradle (step/2). When the deck height above the base is not
  a multiple of the step (common plinth ``base``, custom rises) ``stack_parts`` inserts a
  filler riser of the exact remainder, so the foot never floats.
* **mid-span supports** (``span_support_task``) along inclined and long pieces (lifts,
  drops, hills, helices, long straights): stations every ``max_span`` mm, a standard foot
  + risers stack and a *saddle head* whose top block follows the local deck frame
  (slope, bank, heading) and is cut by the real B-rep of the piece shifted by the seat fit,
  so it cradles any cross-section exactly (flat decks, troughs, tubular rails / spine)
  with a gap equal to the fit and no penetration.

Family hooks (all optional):
    support_max_span            float, mm between mid-span supports (default 4 × deck width, ≥ 120)
    support_frames(path, options, frames) -> frames   the family's real deck frames
                                (e.g. heartline-rolled coaster frames); default = core frames
    support_saddle(spec, frame, section, fits) -> cq.Solid | None
                                saddle block in the station frame coordinates (x along T,
                                y along L, z along U); None = generic cut saddle
    SupportSpec.extra['saddle_depth']   how far the saddle climbs above the deck underside
"""
import math

import numpy as np

from .builder import Body, EPS, place, rounded_rect, circle
from .supports import SupportSpec, foot, riser, head, _column, _sockets
from ...domain.fits import resolve

SUPPORT_MODES = ('joints', 'full')


# ---------------------------------------------------------------------------
# exact stacks (joint supports)
# ---------------------------------------------------------------------------
def _min_filler(spec: SupportSpec, fits) -> float:
    return spec.tenon_height + fits.get('stacking') + 3.


def stack_heights(spec: SupportSpec, height: float, fits=None):
    """(full risers, filler height or None) for a deck underside ``height`` mm above the base."""
    fits = resolve(fits, .25) if fits is None or not hasattr(fits, 'get') else fits
    if height < spec.step - 1e-6:
        raise ValueError(f'Il piano binario è solo {height:.1f} mm sopra la base dei sostegni: '
                         f'servono almeno {spec.step:g} mm (un livello). Alza il tratto o abbassa la soglia comune.')
    mid = height - spec.step
    n = int(math.floor(mid / spec.step + 1e-6))
    r = mid - n * spec.step
    if r < 1e-6 or spec.step - r < 1e-6:
        return (n + (1 if spec.step - r < 1e-6 else 0)), None
    if r < _min_filler(spec, fits):
        if n < 1:
            raise ValueError(f'Quota {height:.1f} mm sopra la base: lo spessore di compensazione ({r:.1f} mm) '
                             f'sarebbe troppo sottile da stampare; usa un multiplo di {spec.step:g} mm o cambia la soglia comune.')
        n, r = n - 1, r + spec.step
    return n, r


def stack_parts(spec: SupportSpec, height: float, clearance=.25, fits=None, base=0.):
    """Joint support whose foot rests at z = ``base`` and whose cradle floor is at base + height."""
    fits = resolve(fits, clearance)
    n, r = stack_heights(spec, height, fits)
    parts = [place(foot(spec, clearance, fits), 0, 0, base)]
    z = base + spec.foot_height
    if r:
        parts.append(place(riser(spec, 0, clearance, fits, height=r), 0, 0, z))
        z += r
    for i in range(n):
        parts.append(place(riser(spec, i + 1, clearance, fits), 0, 0, z))
        z += spec.step
    parts.append(place(head(spec, clearance, fits), 0, 0, z))
    return parts


def stack_count(spec: SupportSpec, height: float, fits=None) -> int:
    n, r = stack_heights(spec, height, fits)
    return 2 + n + (1 if r else 0)


# ---------------------------------------------------------------------------
# mid-span stations
# ---------------------------------------------------------------------------
def max_span(fam, override=None) -> float:
    if override:
        return float(override)
    v = getattr(fam, 'support_max_span', None) or fam.support_spec().extra.get('max_span')
    return float(v) if v else max(120., 4. * fam.deck_width)


def span_stations(path, z_start: float, span: float, base: float = 0.):
    """``(k, m)`` stations (k = 1..m of m+1 equal arc intervals) for one piece, [] if none needed.

    Inclined pieces (rise or wave) always get at least one; level pieces only when
    elevated above the base and longer than ``span``. Loops get none (the loop is
    self-supporting between its two end joints)."""
    from .path import plan_length
    if path.loop:
        return []
    inclined = abs(path.rise) > 1e-6 or abs(path.wave) > 1e-6
    if not inclined and z_start <= base + 1e-6:
        return []
    length = math.hypot(plan_length(path), path.rise)
    m = max(1 if inclined else 0, math.ceil(length / span - 1e-9) - 1)
    return [(k, m) for k in range(1, m + 1)]


def _station_frame(fam, path, options, k, m):
    from .path import frames as path_frames, Frame
    n = 8 * (m + 1) + 1
    fr = path_frames(path, n)
    hook = getattr(fam, 'support_frames', None)
    if hook:
        try:
            got = hook(path, dict(options), fr)
            if got and len(got) == len(fr):
                fr = got
        except Exception:
            pass
    f = fr[8 * k]
    if f.u[2] < .5:   # rolled past 60° (corkscrew): saddle on the unrolled (world-up) frame
        t = np.array(f.t)
        u = np.array((0., 0., 1.)) - t[2] * t
        u /= np.linalg.norm(u)
        l = np.cross(u, t)
        f = Frame(f.p, f.t, tuple(map(float, u)), tuple(map(float, l)), f.s)
    return f


def station_point(fam, path, options, k, m):
    """Approximate piece-local (x, y, z) of a station (centreline), for planning."""
    from .path import frames as path_frames
    fr = path_frames(path, 8 * (m + 1) + 1)
    return fr[8 * k].p


def estimate_parts(spec: SupportSpec, top: float, fits=None) -> int:
    """Parts of a mid-span support whose saddle block bottom is ``top`` mm above the base."""
    fits = resolve(fits, .25) if fits is None or not hasattr(fits, 'get') else fits
    head_min = spec.tenon_height + fits.get('stacking') + 4.
    k = math.floor((top - spec.foot_height - head_min) / spec.step)
    return 1 if k < 0 else k + 2


# ---------------------------------------------------------------------------
# saddle geometry
# ---------------------------------------------------------------------------
def _placed(part):
    s = part['_shape']
    rx, ry, rz = (math.degrees(a) for a in part.get('rotation', (0, 0, 0)))
    if rx:
        s = s.rotate((0, 0, 0), (1, 0, 0), rx)
    if ry:
        s = s.rotate((0, 0, 0), (0, 1, 0), ry)
    if rz:
        s = s.rotate((0, 0, 0), (0, 0, 1), rz)
    px, py, pz = part.get('position', (0, 0, 0))
    return s.translate((px, py, pz)) if (px or py or pz) else s


def _box(x0, y0, z0, x1, y1, z1):
    import cadquery as cq
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def _vol(shape):
    try:
        return shape.Volume() if shape is not None and shape.Solids() else 0.
    except Exception:
        return 0.


def _cut_all(blk, tools, deck):
    """Cut every tool (one at a time: OCCT may silently skip one of several overlapping
    tools), then make sure no deck material is left inside (fuzzy retry); None if it is."""
    cup = blk
    for t in tools:
        cup = cup.cut(t)
    if _vol(cup.intersect(deck)) > 1e-3:
        for t in tools:
            cup = cup.cut(t, tol=1e-4)
        if _vol(cup.intersect(deck)) > 1e-3:
            return None
    return cup.clean()


def saddle_block(spec: SupportSpec, local, fits, depth=None):
    """Saddle block in station-frame coordinates, cut by the deck ``local`` (same coordinates).

    Returns (block, info) or (None, reason). Block: x ∈ ±cradle_length/2, laterally centred on
    the deck section, from (deck underside − fit − floor) to (underside + depth); the deck is
    removed shifted by the seat fit down and sideways, so the cup clears it by the fit."""
    c = fits.get('seat')
    L, W = spec.cradle_length, spec.cradle_width
    probe = local.intersect(_box(-L / 2 - 3, -1.6 * W - 20, -300, L / 2 + 3, 1.6 * W + 20, 300))
    if _vol(probe) <= 1e-6:
        return None, 'nessun piano binario sopra la stazione'
    mid = probe.intersect(_box(-L / 2, -1.6 * W - 20, -300, L / 2, 1.6 * W + 20, 300))
    bb = mid.BoundingBox()
    yc = (bb.ymin + bb.ymax) / 2
    half = max(W / 2, (bb.ymax - bb.ymin) / 2) + c + spec.lip_thickness
    band = mid.intersect(_box(-L / 2, yc - half, -300, L / 2, yc + half, 300))
    vmin = band.BoundingBox().zmin
    z0 = vmin - c - spec.floor
    # the whole deck, not a cropped chunk: a boolean crop of a feature-heavy piece can silently
    # lose a member (a cross tie), and the saddle would then penetrate it
    chunk = local
    # the deck shifted by the seat fit down, sideways and along the track: the cup clears it by the fit
    tools = [chunk.translate(v) for v in ((0, 0, -c), (0, c, 0), (0, -c, 0), (c, 0, 0), (-c, 0, 0))]
    depth0 = spec.extra.get('saddle_depth', spec.lip / 2) if depth is None else depth
    for d in (depth0, depth0 / 2, .8):
        blk = _box(-L / 2, yc - half, z0, L / 2, yc + half, vmin + d)
        try:
            cup = _cut_all(blk, tools, chunk)
        except Exception:
            continue
        if cup is None:
            continue
        solids = sorted(cup.Solids(), key=lambda q: q.Volume(), reverse=True)
        if not solids or solids[0].Volume() < .5 * blk.Volume():
            continue
        cup = solids[0]   # loose slivers trapped between the deck members are not part of the saddle
        # the deck must lift off along the frame up without hitting the cup
        free = all(_vol(cup.intersect(chunk.translate((0, 0, dz)))) < 1e-3 for dz in (d / 2, d + c + .5))
        if free:
            return cup, dict(yc=yc, vmin=vmin, z0=z0, depth=d)
    return None, 'sella non ricavabile dalla sezione del pezzo'


def _capped_column(spec, z0, h, cap, label):
    """Column solid(s) from z0 up by h, trimmed by ``cap`` (the half-space above the tilted
    saddle floor): on slopes and banks the column ends inside the saddle floor everywhere and
    never pokes through the cup into the deck."""
    tmp = Body('tmp', spec.color)
    _column(tmp, spec, z0, h, label, windows=False)
    col = tmp.shape()
    return col.cut(cap) if cap is not None else col


def _saddle_parts(spec, fits, clearance, cup, h_top, cap=None, lift=0.):
    """Foot + risers + saddle head (support-local coordinates, origin on the base).

    ``h_top``: saddle floor bottom at the column axis; ``lift``: how much higher the tilted
    floor gets over the column footprint (the column is cut back to the floor by ``cap``)."""
    cs = fits.get('stacking')
    head_min = spec.tenon_height + cs + 4.
    k = math.floor((h_top - lift - spec.foot_height - head_min) / spec.step)
    top = h_top + lift + spec.floor
    if k < 0:
        f = spec.foot
        b = Body('Sostegno basso con sella', spec.color, 'support_saddle')
        b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-f / 2, -f / 2, f / 2, f / 2, f * .18), spec.foot_thickness, 'Piastra di base')
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cylinder('cut', (sx * f * .34, sy * f * .34, -EPS), (0, 0, 1), 3.4, spec.foot_thickness + 2 * EPS, 'Foro fissaggio a terra')
        b.solid('add', _capped_column(spec, spec.foot_thickness - EPS, max(1., top - spec.foot_thickness + EPS), cap, 'Fusto'), 'Fusto')
        b.solid('add', cup, 'Sella')
        return [place(b.part(), 0, 0, 0)]
    parts = [place(foot(spec, clearance, fits), 0, 0, 0)]
    z = spec.foot_height
    for i in range(k):
        parts.append(place(riser(spec, i + 1, clearance, fits), 0, 0, z))
        z += spec.step
    b = Body('Testa a sella (sostegno intermedio)', spec.color, 'support_saddle')
    b.solid('add', _capped_column(spec, 0, top - z, None if cap is None else cap.translate((0, 0, -z)), 'Testa'), 'Fusto')
    b.solid('add', cup.translate((0, 0, -z)), 'Sella')
    _sockets(b, spec, cs)
    parts.append(place(b.part(), 0, 0, z))
    return parts


def span_support_task(spec):
    """Worker task: one mid-span support of a piece.

    ``spec``: piece (piece_task spec), k, m (station), z_start (world z of the piece start),
    base (world z of the floor / plinth). Returns parts in support-local coordinates (origin on
    the base, X along the local heading) and ``extra`` = {x, y, yaw} of that origin in the
    piece frame, or {skip: reason}."""
    import cadquery as cq
    from . import family, piece_task
    from .. import parallel
    from ...domain.track import TrackPath
    fam = family(spec['piece']['family'])
    ps = spec['piece']
    fits = resolve(ps.get('fits'), ps['clearance'])
    sspec = fam.support_spec()
    piece_parts = parallel.run([('forma.cad.track:piece_task', ps)])[0][0]
    shapes = [_placed(p) for p in piece_parts]
    deck = shapes[0] if len(shapes) == 1 else cq.Compound.makeCompound(shapes)
    path = TrackPath.model_validate(ps['path'])
    piece = fam.piece(ps['piece'])
    f = _station_frame(fam, path, {**piece.options, **ps.get('options', {})}, spec['k'], spec['m'])
    pl = cq.Plane(origin=f.p, xDir=f.t, normal=f.u)
    local = pl.toLocalCoords(deck)
    hook = getattr(fam, 'support_saddle', None)
    cup, info = (None, None)
    if hook:
        try:
            got = hook(sspec, f, local, fits)
            if got is not None:
                cup, info = got
        except Exception:
            cup = None
    if cup is None:
        cup, info = saddle_block(sspec, local, fits)
    if cup is None:
        return [], dict(skip=info)
    base_local = spec['base'] - spec['z_start']
    o = f.at(info['yc'], info['z0'])
    yaw = math.degrees(math.atan2(f.t[1], f.t[0]))
    h_top = o[2] - base_local
    if h_top < sspec.foot_thickness + 4:
        return [], dict(skip='piano binario quasi a terra')
    def to_support(shape):
        return shape.transformShape(pl.rG).translate((-o[0], -o[1], -base_local)).rotate((0, 0, 0), (0, 0, 1), -yaw)
    cup = to_support(cup)
    big = 4 * (sspec.foot + sspec.cradle_length + sspec.cradle_width)
    cap = to_support(_box(-big, -big, info['z0'] + .6 * sspec.floor, big, big, info['z0'] + big))
    # rise of the tilted saddle floor over the column footprint (legs of a trestle included)
    from .supports import _legs, _leg_size
    ex = _leg_size(sspec) / 2
    ey = max(abs(y) for _, y in _legs(sspec)) + _leg_size(sspec) / 2
    a = math.radians(yaw)
    X, Y = (math.cos(a), math.sin(a), 0.), (-math.sin(a), math.cos(a), 0.)
    ux = sum(f.u[i] * X[i] for i in range(3))
    uy = sum(f.u[i] * Y[i] for i in range(3))
    lift = (abs(ux) * ex + abs(uy) * ey) / max(f.u[2], .2)
    parts = _saddle_parts(sspec, fits, ps['clearance'], cup, h_top, cap, lift)
    return parts, dict(x=float(o[0]), y=float(o[1]), yaw=float(yaw), depth=float(info.get('depth', 0)))


# ---------------------------------------------------------------------------
# layout planning
# ---------------------------------------------------------------------------
def _plan_arrays(plan):
    pts, arc, starts = [], [], []
    s = 0.
    for p in plan['pieces']:
        starts.append(s)
        for k, q in enumerate(p['points']):
            if pts and k:
                s += math.dist(pts[-1], q)
            if k or not pts:
                pts.append(q)
                arc.append(s)
    starts.append(s)
    return np.array(pts), np.array(arc), starts


def lower_track_below(fam, plan, closed, point, arc_at):
    """True if another stretch of track passes under the foot of a support at ``point``."""
    P, A, _ = _plan_arrays(plan)
    total = A[-1]
    spec = fam.support_spec()
    reach = fam.deck_width / 2 + spec.foot / 2 + 4
    sep = 2.5 * (fam.deck_width + 10)
    far = np.abs(A - arc_at)
    if closed:
        far = np.minimum(far, total - far)
    hit = (far > sep) & (np.hypot(P[:, 0] - point[0], P[:, 1] - point[1]) < reach) & (P[:, 2] < point[2] - 1e-6)
    return bool(hit.any())


def plan_span_jobs(fam, plan, paths, span, base=0., fits=None):
    """Mid-span stations of a planned layout: list of dicts (piece index, k, m, world point,
    priority, estimated parts) and the notes about skipped stations."""
    from .path import plan_length
    P, A, starts = _plan_arrays(plan)
    spec = fam.support_spec()
    jobs, notes, crossing = [], [], 0
    loops = 0
    for i, (info, path) in enumerate(zip(plan['pieces'], paths)):
        x, y, z, yaw = info['start']
        if path.loop:
            loops += 1
        a = math.radians(yaw)
        for k, m in span_stations(path, z, span, base):
            px, py, pz = station_point(fam, path, {}, k, m)
            w = (x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), z + pz)
            arc_at = starts[i] + (starts[i + 1] - starts[i]) * k / (m + 1)
            if lower_track_below(fam, plan, plan['closed'], w, arc_at):
                crossing += 1
                continue
            inclined = abs(path.rise) > 1e-6 or abs(path.wave) > 1e-6
            jobs.append(dict(index=i, k=k, m=m, point=w, priority=0 if inclined else 1,
                             parts=estimate_parts(spec, w[2] - base, fits)))
    if crossing:
        notes.append(f'{crossing} sostegni intermedi omessi: sotto passa un altro tratto della pista.')
    if loops:
        notes.append('Giri della morte senza sostegni intermedi: poggiano sui sostegni dei giunti.')
    return jobs, notes


def trim_to_budget(jobs, budget):
    """Keep the most needed stations (inclined first) within ``budget`` parts."""
    keep, used = [], 0
    for j in sorted(jobs, key=lambda j: (j['priority'], -j['point'][2])):
        if used + j['parts'] <= budget:
            keep.append(j)
            used += j['parts']
    keep.sort(key=lambda j: (j['index'], j['k']))
    return keep, len(jobs) - len(keep)
