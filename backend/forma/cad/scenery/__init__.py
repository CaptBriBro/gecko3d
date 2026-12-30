"""Printable scenery: hills, caves, trees and village pieces.

    noise.py      repeatable noise            solids.py    closed solids from flat facets
    terrain.py    ground, pads, path, tiles   caves.py     caves, tunnels and their rock
    trees.py      trees, crown on a peg       grove.py     where trees can stand
    wood.py       trunk and branches by numbers
    hillparts.py  joints, holes, lid          hollow.py    hollow underside
    paving.py     stones, roads, keys         furniture.py benches and lamps
    fountains.py  basins and columns          village.py   the whole square
    rails.py      ground and tracks together  adapt.py     the same for a whole scene
    sample.py     test piece for the fit      steps.py     how it is assembled
    notes.py      notes and view from above   presets.py   ready scenes
Entry points: ``plan`` (no CAD), ``generate`` (scene parts), ``catalog``.
"""
from ...domain.fits import resolve
from ...domain.scenery import TREE_KINDS, ScenerySettings, Tree

MAX_PARTS = 300


def _settings(command):
    return ScenerySettings.model_validate(command) if isinstance(command, dict) else command


def _ground(c):
    from .caves import CaveShape
    from .hillparts import HillParts
    from .terrain import Terrain
    hill, cave, shell = c.hill, None, None
    if c.element == 'cave':                                       # a piece of rock around its cave
        cave = CaveShape(c.cave.model_copy(update=dict(angle=270., offset=0.)), hill.seed)
        shell = cave.shell()
        hill = hill.model_copy(update=dict(height=max(8., round(cave.cover_height(), 1)), outline='organic', peaks=1, steepness=max(hill.steepness, .75),
                                           top=0, pads=[], path=hill.path.model_copy(update=dict(enabled=False))))
    elif c.cave.enabled:
        cave = CaveShape(c.cave, hill.seed)
    if hill.height <= hill.edge + 1:
        raise ValueError('La collina deve essere almeno 1 mm più alta del suo bordo.')
    rails = None
    if c.rails and c.rail.who != 'none':
        from .rails import Rails
        rails = Rails(c.rails, c.rail)
    terrain = Terrain(hill, cave, _bed(c), shell, rails)
    return HillParts(terrain, c.grove, resolve(None, c.clearance), c.tree.wood if c.grove.custom else None)


def _bed(c):
    return (c.bed_x, c.bed_y) if c.split else None


def plan(command):
    """Checks, notes, assembly steps and the view from above, without any solid."""
    c = _settings(command)
    out = dict(pieces=None, map=None)
    out.update(_PLANS.get(c.element, _plan_ground)(c, c.person / 1750, c.clearance))
    return out


def _size(w, d, h):
    return dict(width=round(float(w), 1), depth=round(float(d), 1), height=round(float(h), 1))


def _plan_ground(c, ratio, gap):
    from . import notes, steps
    H = _ground(c)
    lo, hi = H.T.edge_line.min(axis=0), H.T.edge_line.max(axis=0)
    return dict(size=_size(*(hi - lo), H.T.z.max()), pieces=dict(tiles=H.nx * H.ny, pins=len(H.pins), trees=len(H.sites)),
                notes=notes.ground_notes(c, H), steps=steps.ground(c, H), map=notes.ground_map(H))


def _plan_tree(c, ratio, gap):
    from . import notes, steps
    from .trees import Sizes, several
    made = [(t, Sizes(t), x, y) for t, x, y in several(c.tree)]
    wide, deep = (2 * max(abs(q[i]) + max(q[1].reach, q[1].disc) for q in made) for i in (2, 3))
    size = _size(wide, deep, max(s.skeleton.top if s.wooden else t.height for t, s, _, _ in made) + (0 if made[0][1].low else made[0][1].disc_h if c.tree.stand == 'disc' else made[0][1].peg))
    return dict(size=size, pieces=dict(trees=len(made), tufts=sum(len(s.skeleton.tufts) for _, s, _, _ in made if s.wooden)), notes=notes.tree_notes(c.tree, gap), steps=steps.tree(c.tree, gap))


def _plan_paving(c, ratio, gap):
    from . import notes, paving, steps
    S = paving.Sheet(c.paving, ratio)
    x0, y0, x1, y1 = S.area.bounds
    paving.check(c.paving)
    n = len(paving._tiles(S.area, _bed(c))[0])
    return dict(size=_size(x1 - x0, y1 - y0, c.paving.thickness + S.kh), pieces=dict(tiles=n), notes=notes.paving_notes(c.paving, S, n, _bed(c)),
                steps=steps.paving(gap, c.paving.keys and (S.ends or n > 1)), map=notes.paving_map(S))


def _plan_bench(c, ratio, gap):
    from . import notes, steps
    from .furniture import BenchSizes
    s = BenchSizes(c.bench, ratio)
    return dict(size=_size(s.length, s.depth, s.height), notes=[notes.scale_note(c)] + notes.bench_notes(c.bench, ratio), steps=steps.bench(c.bench, gap))


def _plan_lamp(c, ratio, gap):
    from . import notes, steps
    from .furniture import LampSizes
    s = LampSizes(c.lamp, ratio, gap)
    wide = 2 * max(s.base_r, s.cup * s.flare + 1.4)
    size = _size(wide, s.arm + wide / 2, s.arm + s.head) if c.lamp.style == 'wall' else _size(wide + 2 * s.arm, wide, s.height)
    return dict(size=size, notes=[notes.scale_note(c)] + notes.lamp_notes(c.lamp, ratio, gap), steps=steps.lamp(c.lamp, gap))


def _plan_fountain(c, ratio, gap):
    from . import notes, steps
    from .fountains import FountainSizes, pieces
    s = FountainSizes(c.fountain, ratio, gap)
    said = notes.fountain_notes(c.fountain, ratio, gap, _bed(c))
    return dict(size=_size(2 * s.reach, 2 * s.reach if c.fountain.style != 'wall' else s.reach + 8, s.height), notes=[notes.scale_note(c)] + said,
                steps=steps.fountain(c.fountain, gap, pieces(s, _bed(c)) > 1))


def _plan_village(c, ratio, gap):
    from . import notes, paving, steps, village
    L = village.Layout(c, ratio, gap)
    sheets = [(name, paving.Sheet(p, ratio, gates), at, turn) for name, p, at, turn, gates, _ in village.pavings(c, L)]
    paving.check(c.paving)
    bed, count = _bed(c), {k: sum(s.kind == k for s in L.spots) for k in ('fountain', 'bench', 'lamp', 'tree')}
    n = sum(len(paving._tiles(S.area, bed)[0]) for _, S, _, _ in sheets)
    said = [notes.scale_note(c), f'Piazza larga {2 * L.half:.0f} mm, {n} pezz{"o" if n == 1 else "i"} di pavimento.'] + L.notes
    if count['lamp'] and L.lamp.led != 'none':
        said.append('Sotto ogni lampione la piazza ha un foro per i fili. Sotto la piazza lascia qualche millimetro per farli passare, per esempio con dei piedini.')
    if count['fountain']:
        said += notes.fountain_notes(L.fountain, ratio, gap, bed)[1:]
    long = 2 * L.half + (2 * sheets[1][1].p.depth if len(L.sides) > 1 else sheets[1][1].p.depth if L.sides else 0)
    deep = 2 * L.half + sum(sheets[i + 1][1].p.depth for i, a in enumerate(L.sides) if a in (90, 270))
    high = c.paving.thickness + max([village.top(s, ratio, gap) for s in L.spots] + [0.])
    return dict(size=_size(long, deep, high), pieces=dict(tiles=n, trees=count['tree'], benches=count['bench'], lamps=count['lamp']), notes=said,
                steps=steps.village(c, L, c.paving.keys and (n > 1 or bool(L.sides))), map=notes.village_map(L, sheets))


def _plan_sample(c, ratio, gap):
    from . import steps
    return dict(size=_size(65, 14, 6), notes=['Pezzo piccolo, si stampa in pochi minuti: serve a scegliere il gioco giusto per la tua stampante.'], steps=steps.sample(gap))


def _plan_prop(c, ratio, gap):
    from .props.registry import plan as run
    return dict(size=None, **run(c, resolve(None, gap)))      # the size is the one of the finished 3D


_PLANS = dict(prop=_plan_prop, tree=_plan_tree, paving=_plan_paving, bench=_plan_bench, lamp=_plan_lamp, fountain=_plan_fountain, village=_plan_village, sample=_plan_sample)


def _build(c):
    """Parts of any element, assembled."""
    from .. import progress
    ratio, gap, fits, bed = c.person / 1750, c.clearance, resolve(None, c.clearance), _bed(c)
    if c.element == 'tree':
        from . import trees
        out, made = [], trees.several(c.tree)
        for i, (t, x, y) in enumerate(made):
            progress.report(i, len(made), f'Albero {i + 1} di {len(made)}')
            s = trees.Sizes(t)
            out += trees.build(t, fits, (x, y, s.peg if t.stand == 'peg' else 0. if s.low else s.disc_h), 0., f'{trees.LABELS[t.kind]} {i + 1}' if len(made) > 1 else None)
        return out
    if c.element == 'paving':
        from . import paving
        return paving.build(c.paving, ratio, fits, bed)[0]
    if c.element in ('bench', 'lamp'):
        from . import furniture
        return furniture.bench(c.bench, ratio, gap) if c.element == 'bench' else furniture.lamp(c.lamp, ratio, gap)
    if c.element == 'fountain':
        from . import fountains
        return fountains.fountain(c.fountain, ratio, gap, bed)
    if c.element == 'village':
        from . import village
        progress.stage('Disposizione della piazza')
        return village.build(c, ratio, fits, gap, bed)[0]
    if c.element == 'prop':
        from .props.registry import build
        return build(c, fits)
    if c.element == 'sample':
        from . import sample
        return sample.build(gap)
    progress.stage('Disegno del terreno')
    return _ground(c).build('Collina' if c.element == 'hill' else 'Grotta')


def run_command(command):
    """Parts with live ``_shape`` and the notes for the user."""
    from ..bedcut import divide
    from ..brep_kit import print_layout
    c = _settings(command)
    said = plan(c)['notes']
    parts = _build(c)
    if c.rails and c.rail.who != 'none' and c.element == 'prop':
        from .rails import carve
        parts = carve(parts, c.rails, c.rail)
    if c.split:                           # whatever is still larger than the printer, in width or in height
        fits = resolve(None, c.clearance)
        parts, cut = divide(parts, (c.bed_x, c.bed_y, c.bed_z), fits.get('press'), fits.get('sliding'))
        said = said + cut
    if len(parts) > MAX_PARTS:
        raise ValueError(f'Troppi pezzi per una scena ({len(parts)}, massimo {MAX_PARTS}): riduci gli alberi, i ciuffi o le tessere.')
    if c.layout == 'print':
        for p in parts:
            p.pop('snap_faces', None)
        parts = print_layout(parts)
    for p in parts:                       # where the recipe puts it: a moved group is updated in place
        p['recipe_position'] = list(p['position'])
    return parts, said


def generate(command):
    from .. import progress
    from ..brep_kit import finalize
    command = _settings(command)
    with progress.span(0, .92, 'Costruzione dello scenario'):
        parts, said = run_command(command)
    with progress.span(.92, 1, 'Salvataggio in cache'):
        return finalize(command, parts), said


def catalog():
    """Everything the panel offers; defaults are declared once, in the domain model."""
    from .caves import VEHICLES
    from . import presets as P
    from .presets import PRESETS, TREE_HINTS
    from .trees import LABELS, NATURAL
    from .wood import natural
    from .props.registry import catalog as props

    def full(command):
        return ScenerySettings.model_validate(command).model_dump(mode='json', exclude={'replace_group'})
    return dict(
        defaults=full({}), props=props(),
        trees=[dict(id=k, label=LABELS[k], hint=TREE_HINTS[k], width=NATURAL[k],
                    woods={k2: natural(k, k2).model_dump(mode='json') for k2 in ('one', 'tufts', 'none')},
                    defaults=Tree(kind=k, height=25 if k == 'bush' else 70).model_dump(mode='json')) for k in TREE_KINDS],
        vehicles=[dict(id=k, label=v['label'], width=2 * v['half'], height=v['height']) for k, v in VEHICLES.items()],
        styles={k: [dict(id=i, label=t) for i, t in v.items()] for k, v in dict(patterns=P.PATTERNS, shapes=P.SHAPES, benches=P.BENCHES, lamps=P.LAMPS, fountains=P.FOUNTAINS).items()},
        presets=[dict(id=p['id'], label=p['label'], hint=p['hint'], command=full(p['command'])) for p in PRESETS])
