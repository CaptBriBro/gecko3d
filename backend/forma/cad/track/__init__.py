"""Modular printable tracks: shared core + pluggable families.

Entry points used by the mechanical service and the API:
    generate_piece, generate_support, generate_vehicle, generate_layout,
    catalog, plan_layout
"""
import math
from importlib import import_module

import numpy as np
from ...domain.track import TrackPath, TrackSettings, TrackSupportSettings, TrackVehicleSettings, TrackLayoutSettings
from ...domain.fit_coupon import FitCouponSettings
from .path import frames as path_frames, end_pose, centerline, compose, EndPose, plan_length
from .family import PieceContext, TrackFamily
from .supports import support_parts, levels_for
from .builder import place, print_layout
from ...domain.fits import resolve as resolve_fits

FAMILY_MODULES = {
    'coaster': 'coaster',
    'train': 'train',
    'waterslide': 'waterslide',
    'car': 'car',
    'aquatic': 'aquatic',
}
_cache: dict[str, TrackFamily] = {}


def family(fid: str) -> TrackFamily:
    if fid not in FAMILY_MODULES:
        raise ValueError(f'Famiglia di piste sconosciuta: {fid}')
    if fid not in _cache:
        mod = import_module(f'.families.{FAMILY_MODULES[fid]}', __package__)
        _cache[fid] = mod.FAMILY
    return _cache[fid]


def available_families():
    out = []
    for fid in FAMILY_MODULES:
        try:
            out.append(family(fid))
        except (ImportError, AttributeError):
            continue
    return out


def _path(fam: TrackFamily, piece_id: str, override: TrackPath | None):
    piece = fam.piece(piece_id)
    if override is not None:
        check_path_override(fam, piece, override)
    return piece, override or TrackPath.model_validate(piece.path)


def _path_shape_stats(path: TrackPath):
    """(steepest local grade, bank transition edge grade) of a non-loop path."""
    from math import radians, sin
    if path.loop:
        return 0., 0.
    t = np.array([f.t for f in path_frames(path, 96)], float)
    grade = float(np.max(np.abs(t[:, 2]) / np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)))
    run = max(path.ease, .05) * plan_length(path)
    return grade, abs(sin(radians(path.bank))) / run if path.bank else 0.


_LIMITS: dict = {}


def path_limits(fam: TrackFamily) -> dict:
    """Shape limits of a family's path overrides, from its own catalogue with some headroom
    (family attributes ``max_slope`` / ``max_bank`` override): steepest local grade, bank
    angle, bank transition rate (sin bank over the blend length, 1/mm)."""
    hit = _LIMITS.get(fam.id)
    if hit:
        return hit
    slope = bank = edge = 0.
    for p in fam.pieces():
        if not p.path:
            continue
        pth = TrackPath.model_validate(p.path)
        g, e = _path_shape_stats(pth)
        slope, edge, bank = max(slope, g), max(edge, e), max(bank, abs(pth.bank))
    out = dict(slope=float(getattr(fam, 'max_slope', 0) or max(.25, 1.3 * slope)),
               bank=float(getattr(fam, 'max_bank', 0) or min(80., max(45., 1.5 * bank))),
               edge=max(.006, 1.5 * edge))
    _LIMITS[fam.id] = out
    return out


def check_path_override(fam: TrackFamily, piece, path: TrackPath):
    """Italian ValueError for a path override the family's vehicles and pieces cannot take:
    too steep, banked too much (or too abruptly), or a turn tighter than the deck is wide."""
    lim = path_limits(fam)
    name = f'«{piece.label}»'
    if path.loop:
        return
    r_min = fam.deck_width / 2 + 10.     # inner edge at least 10 mm from the turn centre
    if path.turn and path.radius < r_min:
        raise ValueError(f'{name}: raggio {path.radius:.0f} mm troppo stretto per una pista larga '
                         f'{fam.deck_width:.0f} mm (il bordo interno arriverebbe sul centro della curva): '
                         f'usa almeno {r_min:.0f} mm.')
    if abs(path.bank) > lim['bank'] + 1e-9:
        raise ValueError(f'{name}: sopraelevazione di {abs(path.bank):.0f}° oltre il massimo di '
                         f'{lim["bank"]:.0f}° per questa pista: i veicoli scivolerebbero o uscirebbero dalla guida.')
    grade, edge = _path_shape_stats(path)
    if grade > lim['slope'] + 1e-9:
        from math import atan, degrees
        raise ValueError(f'{name}: pendenza massima {grade * 100:.0f}% ({degrees(atan(grade)):.0f}°) oltre il limite '
                         f'di {lim["slope"] * 100:.0f}% ({degrees(atan(lim["slope"])):.0f}°) di questa pista '
                         f'(dislivello {path.rise:+.0f} mm su {plan_length(path):.0f} mm). '
                         'Allunga il pezzo, riduci il dislivello o l\'onda.')
    if edge > lim['edge'] + 1e-9:
        run = abs(np.sin(np.radians(path.bank))) / lim['edge']        # blend length needed, mm
        ease = run / plan_length(path)
        tip = (f'porta il raccordo (ease) ad almeno {ease:.2f}' if ease <= .5 else
               f'allunga il pezzo ad almeno {2 * run:.0f} mm di sviluppo')
        raise ValueError(f'{name}: la sopraelevazione di {abs(path.bank):.0f}° si raggiunge in troppo poco spazio '
                         f'(raccordo di {max(path.ease, .05) * plan_length(path):.0f} mm, ne servono {run:.0f}): '
                         f'il binario si torcerebbe. Riduci l\'inclinazione oppure {tip}.')


_TASKS = 'forma.cad.track'


def _support_spec(fam, levels, clearance, fits=None):
    if isinstance(levels, dict):       # off-grid height or common plinth: exact stack (support_plan.stack_parts)
        spec = dict(family=fam.id, height=float(levels['height']), base=float(levels['base']), clearance=float(clearance))
    else:
        spec = dict(family=fam.id, levels=int(levels), clearance=float(clearance))
    if fits is not None and not fits.legacy:
        spec['fits'] = fits.spec()     # legacy specs keep their old shape (and cache keys)
    return spec


def _fits(s):
    """FitTable of a command: its ``fits`` or, when absent, the legacy ``clearance``."""
    return resolve_fits(getattr(s, 'fits', None), s.clearance)


def support_task(spec):
    """Worker task: one default support of ``levels`` at the origin (copies are placed by the caller)."""
    fam = family(spec['family'])
    if 'height' in spec:
        from .support_plan import stack_parts
        return stack_parts(fam.support_spec(), spec['height'], spec['clearance'],
                           resolve_fits(spec.get('fits'), spec['clearance']), spec['base']), None
    return support_parts(fam.support_spec(), spec['levels'], spec['clearance'], fits=resolve_fits(spec.get('fits'), spec['clearance'])), None


def _support_jobs(fam, poses, clearance, base=0.):
    """(x, y, levels, yaw) of each support under the elevated joint poses (x, y, z, yaw).

    ``levels`` is the level count when the deck is on the step grid above the floor, else
    ``{'height', 'base'}``: an exact stack with a filler of the remainder (feet never float)."""
    step = fam.support_spec().step
    out, seen = [], set()
    for x, y, z, yaw in poses:
        if z <= base + 1e-6:
            continue
        key = (round(x, 2), round(y, 2), round(z, 2))
        if key in seen:
            continue
        seen.add(key)
        n = round(z / step)
        lv = n if base <= 1e-9 and abs(n * step - z) <= 1e-6 else dict(height=round(z - base, 6), base=float(base))
        out.append((x, y, lv, yaw))
    return out


def resting(u, stretches, closed=False, count=0):
    """True where the track lies on the ground (``u`` in pieces: 1.5 = half way along the second one)."""
    at = [u, count - u] if closed and (u < 1e-6 or u > count - 1e-6) else [u]
    return any(a - 1e-6 <= v <= b + 1e-6 for a, b in stretches for v in at)


def support_spots(fam, s, plan, paths):
    """(u, x, y, deck height, yaw) of the supports this layout asks for, without any solid."""
    from .support_plan import max_span, plan_span_jobs
    out = [(float(k), *info['start']) for k, info in enumerate(plan['pieces'])]
    if not plan['closed']:
        out.append((float(len(paths)), *plan['pieces'][-1]['end']))
    if s.support_mode == 'full':
        for j in plan_span_jobs(fam, plan, paths, max_span(fam, s.support_span), s.support_base)[0]:
            pts = plan['pieces'][j['index']]['points']
            i = min(len(pts) - 2, int(j['k'] / (j['m'] + 1) * (len(pts) - 1)))
            out.append((j['index'] + j['k'] / (j['m'] + 1), *j['point'], math.degrees(math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0]))))
    return [q for q in out if q[3] > s.support_base + 1e-6]


def _supports_for(fam, z_values, poses, clearance, fits=None, base=0.):
    """Supports under each elevated joint pose (x, y, z, yaw); equal heights are built once."""
    from .. import parallel
    import math
    jobs = _support_jobs(fam, poses, clearance, base)
    built = parallel.run([(f'{_TASKS}:support_task', _support_spec(fam, lv, clearance, fits)) for _, _, lv, _ in jobs])
    parts = []
    for (x, y, _, yaw), (sp, _) in zip(jobs, built):
        a = math.radians(yaw)
        for p in sp:  # same pose rule as support_parts(spec, levels, clearance, x, y, yaw)
            px, py, pz = p['position']
            parts.append(place(p, x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), pz, yaw))
    return parts


def _piece_spec(fam, piece, path, connector, clearance, ties, options, fits=None):
    spec = dict(family=fam.id, piece=piece.id, path=path.model_dump(mode='json'), connector=connector,
                clearance=float(clearance), ties=bool(ties), options=dict(options))
    if fits is not None and not fits.legacy:
        spec['fits'] = fits.spec()
    return spec


def piece_task(spec):
    """Worker task: one catalogue piece in local coordinates."""
    fam = family(spec['family'])
    piece = fam.piece(spec['piece'])
    path = TrackPath.model_validate(spec['path'])
    return _build_piece_now(fam, piece, path, spec['connector'], spec['clearance'], spec['ties'], spec['options'],
                            resolve_fits(spec.get('fits'), spec['clearance'])), None


def _build_piece(fam, piece, path, connector, clearance, ties, options, fits=None):
    """Cached (memory + disk) build of one piece; identical pieces are built once."""
    from .. import parallel
    return parallel.run([(f'{_TASKS}:piece_task', _piece_spec(fam, piece, path, connector, clearance, ties, options, fits))])[0][0]


def _vehicle_build(fam, lead, modules, spec):
    """``fam.build_vehicle`` with the fits: families accepting ``fits=`` get the FitTable,
    the others the loose fit as their single clearance (legacy: the command clearance)."""
    import inspect
    fits = resolve_fits(spec.get('fits'), spec['clearance'])
    options = spec.get('options', {})
    if 'fits' in inspect.signature(fam.build_vehicle).parameters:
        return fam.build_vehicle(lead, modules, spec['clearance'], options, fits=fits)
    return fam.build_vehicle(lead, modules, fits.get('loose'), options)


def vehicle_task(spec):
    """Worker task: a lead vehicle with its trailing modules (assembly pose)."""
    fam = family(spec['family'])
    lead = fam.vehicle(spec['style'], 'lead')
    modules = [fam.vehicle(spec['module_style'], 'module') for _ in range(spec['modules'])]
    return _vehicle_build(fam, lead, modules, spec), None


def _vehicle_spec(fam, clearance, fits=None):
    spec = dict(family=fam.id, clearance=float(clearance))
    if fits is not None and not fits.legacy:
        spec['fits'] = fits.spec()
    return spec


def layout_vehicle_task(spec):
    """Worker task: the default convoy placed on layouts."""
    fam = family(spec['family'])
    lead = fam.vehicle('auto', 'lead')
    mods = [fam.vehicle('auto', 'module')] if any(v.role == 'module' for v in fam.vehicles()) else []
    return _vehicle_build(fam, lead, mods, {**spec, 'options': {}}), None


def _prefetch_layout(fam, s, plan):
    """Build every distinct piece / support / vehicle of a layout at once on the worker pool.

    Results land in the shape cache, so the sequential assembly below only copies them.
    """
    from .. import parallel
    tasks, labels, poses = [], [], []
    fits = _fits(s)
    for k, (item, info) in enumerate(zip(s.items, plan['pieces'])):
        piece, path = _path(fam, item.piece, item.path)
        if info['start'][2] + min(0, path.rise) < -1e-6:
            return  # the assembly loop raises the proper error
        tasks.append((f'{_TASKS}:piece_task', _piece_spec(fam, piece, path, s.connector, s.clearance, s.ties, _item_options(s, item.options), fits)))
        labels.append(f'Pezzo {k + 1} di {len(s.items)}: {piece.label}')
        poses += [tuple(info['start']), tuple(info['end'])]
    if s.supports and s.layout == 'assembly':
        try:
            for _, _, lv, _ in _support_jobs(fam, poses, s.clearance, s.support_base):
                tasks.append((f'{_TASKS}:support_task', _support_spec(fam, lv, s.clearance, fits)))
                labels.append(f'Sostegno da {lv} livelli' if isinstance(lv, int) else f'Sostegno da {lv["height"]:g} mm')
        except ValueError:
            pass
    if s.vehicle and s.layout == 'assembly':
        tasks.append((f'{_TASKS}:layout_vehicle_task', _vehicle_spec(fam, s.clearance, fits)))
        labels.append('Convoglio')
    if len(tasks) > 1 and parallel.workers() >= 2:
        parallel.run(tasks, labels)


def _build_piece_now(fam, piece, path, connector, clearance, ties, options, fits=None):
    joint = fam.joint_spec(connector)
    fits = resolve_fits(fits, clearance)
    # ctx.clearance = sliding fit of the end joints (families not yet reading ctx.fits still follow it)
    ctx = PieceContext(piece=piece, path=path, frames=path_frames(path), joint=joint,
                       clearance=fits.get('sliding'), ties=ties, options={**piece.options, **options}, fits=fits)
    parts = fam.build_piece(ctx)
    for p in parts:
        p.setdefault('track_piece', piece.id)
    if not getattr(fam, 'splits_to_bed', False):
        from .print_split import parse_bed, split_parts
        bed = parse_bed(ctx.options.get('bed'))
        if bed:
            parts, _ = split_parts(parts, path, bed, fits)
    return parts


def _item_options(s, options):
    """Piece options with the command's print bed (``bed``) unless the item sets its own."""
    bed = getattr(s, 'bed', None)
    if bed and 'bed' not in options:
        return {**options, 'bed': bed}
    return options


def _lift(parts, dz):
    for p in parts:
        x, y, z = p['position']
        p['position'] = [x, y, z + dz]
        p['assembly_pose'] = {'position': p['position'], 'rotation': p['assembly_pose']['rotation']}
    return parts


def generate_piece(s: TrackSettings):
    from .print_split import parse_bed
    parse_bed(s.bed)              # a wrong print volume fails before the CAD work
    fam = family(s.family)
    piece, path = _path(fam, s.piece, s.path)
    fits = _fits(s)
    parts = _build_piece(fam, piece, path, s.connector, s.clearance, s.ties, _item_options(s, s.options), fits)
    notes = [f'{fam.label} · {piece.label}: estremità in piano, giunto femmina all’inizio e maschio alla fine.']
    if s.elevation:
        levels_for(s.elevation, fam.height_step)
        _lift(parts, s.elevation)
    if s.elevation + min(0, path.rise) < -1e-6:
        raise ValueError('Il pezzo scende sotto il pavimento: aumenta la quota di partenza')
    if s.supports and s.layout == 'assembly':
        e = end_pose(path)
        plan = plan_layout(fam, [_one_item(s)], s.elevation)
        _check_base(fam, plan, s.support_base)
        parts += _supports_for(fam, None, [(0, 0, s.elevation, 0), (e.x, e.y, s.elevation + e.z, e.yaw)], s.clearance, fits, s.support_base)
        if s.support_mode == 'full':
            more, extra = _span_supports(fam, s, plan, [_one_item(s)], fits, 140 - len(parts))
            parts += more
            notes += extra
    elif s.elevation > 1e-6 or abs(path.rise) > 1e-6 or abs(path.wave) > 1e-6:
        notes.append('Pista sospesa: attiva i sostegni (il pezzo non tocca terra).')
    notes += _family_notes(fam, parts)
    if s.layout == 'print':
        parts = print_layout(parts)
        notes.append('Disposizione di stampa: i pezzi in pendenza o con giro della morte richiedono supporti di stampa.')
    return parts, notes


def _layout_rule_notes(fam, s):
    """Family rules of the layout for the default convoy (hook ``layout_issues`` in
    ``families/<fid>_simkin.py``, shared with the run simulator)."""
    from .sim_kinematics import layout_rules
    modules = 1 if any(v.role == 'module' for v in fam.vehicles()) else 0
    leads = [v for v in fam.vehicles() if v.role == 'lead']     # families without vehicles: no lead
    vinfo = dict(lead=leads[0].id if leads else None, module=fam.vehicle('auto', 'module').id if modules else None,
                 modules=modules)
    out = []
    for sev, k, msg in layout_rules(fam.id, [i.piece for i in s.items], modules, vinfo):
        where = f'pezzo {k + 1}' if 0 <= k < len(s.items) else 'circuito'
        tag = 'Attenzione' if sev == 'error' else 'Nota'
        out.append(f'{tag} ({where}{"" if s.vehicle else ", con rimorchi"}): {msg}')
    return out


def _family_notes(fam, parts):
    """Optional family hook ``notes_for(parts)`` (e.g. bill of materials, cut lists)."""
    hook = getattr(fam, 'notes_for', None)
    out = list(hook(parts)) if hook else []
    return out + _bed_notes(fam, parts)


PRINT_BED = 256.   # common large consumer bed (Bambu Lab X1/P1/A1); families may split pieces themselves


def print_footprint(shape):
    """Print footprint of a part lying as built: (length, width, height, fit) with length x width
    the smallest-area rectangle over rotations about Z and ``fit`` the side of the smallest
    square bed that holds it (diagonal placement allowed). Edge samples (0.5 mm deflection) +
    numpy rotations: fast (milliseconds) and within ~1.5 mm of the exact B-rep box."""
    import numpy as np
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    pts = []
    for e in shape.Edges():
        d = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(e.wrapped), .5)
        if d.IsDone():
            pts += [d.Value(i).Coord() for i in range(1, d.NbPoints() + 1)]
    if not pts:
        bb = shape.BoundingBox()
        pts = [(bb.xmin, bb.ymin, bb.zmin), (bb.xmax, bb.ymax, bb.zmax)]
    P = np.array(pts, float)
    lo, hi = P.min(0), P.max(0)
    h = float(hi[2] - lo[2])
    if max(hi[:2] - lo[:2]) <= PRINT_BED:
        a, b = sorted(map(float, hi[:2] - lo[:2]), reverse=True)
        return [a, b, h, a]
    xy = P[:, :2]
    ang = np.radians(np.arange(0., 90., 1.))
    c, sn = np.cos(ang), np.sin(ang)
    X = xy[:, :1] * c - xy[:, 1:] * sn
    Y = xy[:, :1] * sn + xy[:, 1:] * c
    ext = np.stack([X.max(0) - X.min(0), Y.max(0) - Y.min(0)], 1)
    fit = float(ext.max(1).min())
    k = int(np.argmin(ext[:, 0] * ext[:, 1]))
    a, b = sorted((float(ext[k, 0]), float(ext[k, 1])), reverse=True)
    return [a, b, h, fit]


def _bed_notes(fam, parts):
    """Warn about printable parts that do not fit a 256 mm bed (families that split their
    modules to the chosen bed, e.g. the aquatic channel, declare ``splits_to_bed``); pieces
    split for the chosen bed (option ``bed``, see print_split) get a summary instead."""
    if getattr(fam, 'splits_to_bed', False):
        return []
    from .print_split import split_notes
    seen, split = set(), []
    for p in parts:
        i = p.get('print_split')
        if i and i['name'] not in seen:
            seen.add(i['name'])
            split.append(i)
    out = split_notes(split)
    big = {}
    for p in parts:
        if p.get('mechanical_role') == 'reference' or '_shape' not in p or p.get('print_segment'):
            continue
        name = p.get('name', 'parte')
        if name in big:
            continue
        a, b, h, fit = print_footprint(p['_shape'])
        if fit > PRINT_BED + 1e-6 or h > PRINT_BED + 1e-6:
            big[name] = (a, b, h, fit)
    if not big:
        return out
    items = '; '.join(f'«{n}» {a:.0f}×{b:.0f}×{h:.0f} mm (piatto minimo {fit:.0f} mm)'
                      for n, (a, b, h, fit) in list(big.items())[:6])
    more = f' (+{len(big) - 6} altri)' if len(big) > 6 else ''
    return out + [f'Stampa: {len(big)} pezzi superano un piatto da {PRINT_BED:.0f} mm: {items}{more}. '
                  'Scegli il piatto della tua stampante (opzione «bed», es. 256x256x256) per dividerli '
                  'in tratti con spine di allineamento, oppure usa pezzi più corti / curve di raggio minore.']


def generate_support(s: TrackSupportSettings):
    fam = family(s.family)
    spec = fam.support_spec(s.style)
    parts = support_parts(spec, s.levels, s.clearance, fits=_fits(s))
    if s.layout == 'print':
        parts = print_layout(parts)
    return parts, [f'Sostegno {fam.label}: {s.levels} livelli × {spec.step:g} mm = {s.levels * spec.step:g} mm sotto il piano binario.']


def generate_vehicle(s: TrackVehicleSettings):
    fam = family(s.family)
    lead = fam.vehicle(s.style, 'lead')
    from .. import parallel
    spec = dict(family=fam.id, style=s.style, modules=s.modules, module_style=s.module_style,
                clearance=float(s.clearance), options=dict(s.options))
    if s.fits is not None:
        spec['fits'] = _fits(s).spec()
    parts = parallel.run([(f'{_TASKS}:vehicle_task', spec)])[0][0]
    if s.layout == 'print':
        parts = print_layout(parts)
    return parts, [f'{fam.label}: {lead.label} con {s.modules} moduli agganciati. Ruote e perni sono parti separate.']


def plan_layout(fam: TrackFamily, items, elevation=0.):
    """Cheap chaining for previews: start pose of each piece, centreline in world."""
    pose = EndPose(0, 0, elevation, 0)
    out = []
    for item in items:
        piece, path = _path(fam, item.piece, item.path)
        local = end_pose(path)
        pts = []
        import math
        a = math.radians(pose.yaw)
        for x, y, z in centerline(path, 32):
            pts.append([pose.x + x * math.cos(a) - y * math.sin(a), pose.y + x * math.sin(a) + y * math.cos(a), pose.z + z])
        nxt = compose(pose, local)
        out.append(dict(piece=piece.id, label=piece.label, start=[pose.x, pose.y, pose.z, pose.yaw], end=[nxt.x, nxt.y, nxt.z, nxt.yaw], points=pts))
        pose = nxt
    start = out[0]['start']
    gap = ((pose.x - start[0]) ** 2 + (pose.y - start[1]) ** 2 + (pose.z - start[2]) ** 2) ** .5
    yaw_gap = abs((pose.yaw - start[3] + 180) % 360 - 180)
    return dict(pieces=out, closed=gap < 1 and yaw_gap < .5, closure_gap=gap, closure_yaw=yaw_gap)


def _one_item(s):
    from ...domain.track import TrackLayoutItem
    return TrackLayoutItem(piece=s.piece, path=s.path, options=dict(s.options))


def _check_base(fam, plan, base):
    """Every joint and every point of the track must stay on or above the common plinth."""
    if base <= 1e-9:
        return
    low = min(min(q[2] for q in p['points']) for p in plan['pieces'])
    if low < base - 1e-6:
        raise ValueError(f'La pista scende a {low:.0f} mm, sotto la soglia comune dei sostegni ({base:g} mm): '
                         'abbassa la soglia o alza il circuito.')


def _span_supports(fam, s, plan, items, fits, budget):
    """Mid-span supports along inclined / long pieces (``support_mode='full'``), world placed."""
    import math
    from .. import parallel
    from .support_plan import plan_span_jobs, trim_to_budget, max_span
    paths = [_path(fam, it.piece, it.path)[1] for it in items]
    jobs, notes = plan_span_jobs(fam, plan, paths, max_span(fam, s.support_span), s.support_base, fits)
    jobs = [j for j in jobs if not resting(j['index'] + j['k'] / (j['m'] + 1), getattr(s, 'resting', []))]
    if not jobs:
        return [], notes
    jobs, dropped = trim_to_budget(jobs, max(0, budget))
    if dropped:
        notes.append(f'{dropped} sostegni intermedi omessi per restare entro 140 parti: dividi il circuito in sezioni '
                     'o aumenta la distanza fra i sostegni.')
    tasks = []
    for j in jobs:
        it = items[j['index']]
        piece, path = _path(fam, it.piece, it.path)
        tasks.append((f'{_TASKS}.support_plan:span_support_task',
                      dict(piece=_piece_spec(fam, piece, path, s.connector, s.clearance, s.ties, it.options, fits),
                           k=j['k'], m=j['m'], z_start=float(plan['pieces'][j['index']]['start'][2]), base=float(s.support_base))))
    built = parallel.run(tasks, [f'Sostegno intermedio {i + 1} di {len(tasks)}' for i in range(len(tasks))])
    parts, skipped = [], 0
    for j, (sp, extra) in zip(jobs, built):
        if not sp:
            skipped += 1
            continue
        x, y, z, yaw = plan['pieces'][j['index']]['start']
        a = math.radians(yaw)
        b = math.radians(extra['yaw'])
        ox, oy = extra['x'], extra['y']
        zb = s.support_base
        for p in sp:
            px, py, pz = p['position']
            lx, ly = ox + px * math.cos(b) - py * math.sin(b), oy + px * math.sin(b) + py * math.cos(b)
            place(p, x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a), zb + pz, yaw + extra['yaw'])
            p['support_station'] = dict(piece=j['index'], k=j['k'], m=j['m'])
        parts += sp
    if skipped:
        notes.append(f'{skipped} sostegni intermedi non posati: piano binario troppo vicino a terra o sezione non adatta.')
    if parts:
        notes.append(f'Sostegni intermedi: {sum(1 for p in parts if p.get("mechanical_role") == "support_saddle")} lungo i pezzi '
                     'inclinati o lunghi, con sella che segue pendenza e sopraelevazione.')
    return parts, notes


def generate_layout(s: TrackLayoutSettings):
    from .print_split import parse_bed
    parse_bed(s.bed)
    fam = family(s.family)
    if s.elevation:
        levels_for(s.elevation, fam.height_step)
    plan = plan_layout(fam, s.items, s.elevation)
    parts, poses = [], []
    fits = _fits(s)
    from .. import progress
    n_items = len(s.items)
    with progress.span(0, .8, 'Costruzione in parallelo dei pezzi'):
        _prefetch_layout(fam, s, plan)
    for k, (item, info) in enumerate(zip(s.items, plan['pieces'])):
        piece, path = _path(fam, item.piece, item.path)
        # pieces fill 0–80 %, supports/vehicle/print layout the rest
        progress.report(.8 * k, n_items, f'Pezzo {k + 1} di {n_items}: {piece.label}')
        x, y, z, yaw = info['start']
        if z + min(0, path.rise) < -1e-6:
            raise ValueError(f'«{piece.label}» scende sotto il pavimento: aumenta la quota di partenza')
        built = _build_piece(fam, piece, path, s.connector, s.clearance, s.ties, _item_options(s, item.options), fits)
        import math
        a = math.radians(yaw)
        for p in built:
            px, py, pz = p['position']
            r = p['rotation']
            place(p, x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), z + pz,
                  yaw + math.degrees(r[2]), math.degrees(r[1]), math.degrees(r[0]))
        parts += built
        poses.append(tuple(info['start']))
        poses.append(tuple(info['end']))
    notes = [f'Circuito {fam.label}: {len(s.items)} pezzi.']
    notes.append('Circuito chiuso.' if plan['closed'] else f'Circuito aperto: distanza di chiusura {plan["closure_gap"]:.1f} mm, angolo {plan["closure_yaw"]:.1f}°.')
    progress.fraction(.8, 'Sostegni e veicolo')
    if s.supports and s.layout == 'assembly':
        _check_base(fam, plan, s.support_base)
        lying = lambda u: resting(u, s.resting, plan['closed'], n_items)
        parts += _supports_for(fam, None, [q for i, q in enumerate(poses) if not lying(i // 2 + i % 2)], s.clearance, fits, s.support_base)
        if s.resting:
            notes.append('Dove la pista poggia sul terreno non ci sono sostegni.')
    elif s.layout == 'assembly' and any(max(q[2] for q in p['points']) > 1e-6 for p in plan['pieces']):
        notes.append('Pista sospesa: attiva i sostegni (alcuni tratti non toccano terra).')
    if s.vehicle and s.layout == 'assembly':
        from .. import parallel
        v = parallel.run([(f'{_TASKS}:layout_vehicle_task', _vehicle_spec(fam, s.clearance, fits))])[0][0]
        import math
        # Put the train on the longest level straight of the circuit, centred on it.
        best, best_len = 0, -1.
        for i, item in enumerate(s.items):
            pth = _path(fam, item.piece, item.path)[1]
            if not (pth.turn or pth.loop or pth.rise or pth.offset or pth.twist) and pth.length > best_len:
                best, best_len = i, pth.length
        if best_len < 0:
            best_len = plan_length(_path(fam, s.items[0].piece, s.items[0].path)[1])
            notes.append('Nessun rettilineo in piano: il convoglio è posato sul primo pezzo, verifica che non sporga.')
        xs = []
        for p in v:
            bb = p['_shape'].BoundingBox()
            xs += [p['position'][0] + bb.xmin, p['position'][0] + bb.xmax]
        span = max(xs) - min(xs)
        off = best_len / 2 - (max(xs) + min(xs)) / 2
        if span > best_len + 1e-6:
            notes.append(f'Il convoglio ({span:.0f} mm) è più lungo del rettilineo più lungo ({best_len:.0f} mm): alcuni vagoni sporgono sui pezzi vicini.')
        x, y, z, yaw = plan['pieces'][best]['start']
        a = math.radians(yaw)
        for p in v:
            px, py, pz = p['position']
            px += off
            r = p['rotation']
            place(p, x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), z + pz,
                  yaw + math.degrees(r[2]), math.degrees(r[1]), math.degrees(r[0]))
        parts += v
    if s.supports and s.layout == 'assembly' and s.support_mode == 'full':
        progress.fraction(.88, 'Sostegni lungo i pezzi inclinati')
        more, extra = _span_supports(fam, s, plan, s.items, fits, 140 - len(parts))
        parts += more   # appended last: indices of pieces / joint supports / vehicle keep their recipe order
        notes += extra
    notes += _layout_rule_notes(fam, s)
    notes += _family_notes(fam, parts)
    if len(parts) > 140:
        raise ValueError(f'Circuito troppo grande per una scena ({len(parts)} parti, max 140): dividilo in sezioni')
    if s.layout == 'print':
        progress.fraction(.95, 'Disposizione sul piatto di stampa')
        parts = print_layout(parts)
    return parts, notes


def catalog(fid: str | None = None):
    """JSON-ready description of families, pieces and vehicles (no CAD)."""
    from .. import parallel
    parallel.warm_async()  # the builder UI is opening: start the CAD workers now
    fams = [family(fid)] if fid else available_families()
    out = []
    for f in fams:
        try:
            out.append(_family_catalog(f))
        except Exception:
            if fid:
                raise
            continue  # one broken family must not hide the others
    return out


def _family_catalog(f):
    if True:
        spec = f.support_spec()
        pieces = []
        for p in f.pieces():
            path = TrackPath.model_validate(p.path)
            e = end_pose(path)
            pieces.append(dict(id=p.id, label=p.label, group=p.group, description=p.description, ends=list(p.ends),
                               path=path.model_dump(), end=[e.x, e.y, e.z, e.yaw], length=plan_length(path),
                               points=centerline(path, 32), options=p.options))
        return dict(id=f.id, label=f.label, description=f.description, height_step=f.height_step, gauge=f.gauge,
                    deck_width=f.deck_width, color=f.color, support_style=spec.style,
                    pieces=pieces, vehicles=[dict(id=v.id, label=v.label, description=v.description, role=v.role) for v in f.vehicles()],
                    examples=_examples_of(f))


def _examples_of(f):
    """Curated layouts of a family; a broken examples module must not hide the catalogue."""
    try:
        return f.examples()
    except Exception:
        return []


def generate_fit_coupon(s: FitCouponSettings):
    """Calibration coupon «Provino tolleranze» (track, castle or general kit)."""
    from ..fit_coupon import generate_coupon
    return generate_coupon(s)


SETTINGS = {
    'fit_coupon': (FitCouponSettings, generate_fit_coupon),
    'modular_track': (TrackSettings, generate_piece),
    'track_support': (TrackSupportSettings, generate_support),
    'track_vehicle': (TrackVehicleSettings, generate_vehicle),
    'track_layout': (TrackLayoutSettings, generate_layout),
}


def run_command(command):
    """Generate parts (with in-memory ``_shape``) for a command model or dict."""
    if isinstance(command, dict):
        model, fn = SETTINGS[command['kind']]
        command = model.model_validate(command)
    else:
        fn = SETTINGS[command.kind][1]
    try:
        return fn(command)
    except NotImplementedError as e:
        raise ValueError(f'Funzione non ancora disponibile per questa famiglia di piste{": " + str(e) if str(e) else ""}') from e


def generate(command):
    """Service entry point: parts ready for the scene (recipe attached, no live shapes)."""
    from .store import finalize
    from .. import progress
    with progress.span(0, .92, 'Costruzione dei pezzi'):
        parts, notes = run_command(command)
    with progress.span(.92, 1, f'Salvataggio in cache di {len(parts)} pezzi'):
        return finalize(command, parts), notes
