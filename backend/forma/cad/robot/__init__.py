"""Robots around real parts: arms, turntables, walkers, drones.

    parts.py   catalogue of real parts with sources   joint.py   servo cradle and fork
    solid.py   pieces as data, then exact B-rep       models.py  the four robots
Entry points: ``plan`` (instant, no CAD), ``generate`` (scene parts), ``catalog``.
"""
from ...domain.robot import RobotSettings
from .models import KITS, STEPS, Robot, coupon
from .parts import BOARDS, FIELDS, PARTS, SLOTS

PRESETS = (
    dict(id='arm', label='Braccio robotico', hint='Base rotante, tre snodi e pinza', settings=dict(model='arm')),
    dict(id='arm_small', label='Braccio piccolo', hint='Tutto con micro servi', settings=dict(model='arm', arm=dict(upper=45, forearm=45, hand=40, finger=45, payload=5), parts={k: dict(model='mg90s') for k in ('base', 'shoulder', 'elbow', 'wrist', 'grip')})),
    dict(id='turntable', label='Base rotante', hint='Disco su sfere, con passo-passo', settings=dict(model='turntable')),
    dict(id='turntable_nema', label='Base rotante robusta', hint='Con NEMA 17, 140 mm', settings=dict(model='turntable', turntable=dict(diameter=140), parts=dict(motor=dict(model='nema17')))),
    dict(id='hexapod', label='Esapode', hint='6 zampe, 18 servi', settings=dict(model='walker')),
    dict(id='quadruped', label='Quadrupede', hint='4 zampe, 12 servi', settings=dict(model='walker', walker=dict(legs=4))),
    dict(id='walker', label='Camminatore semplice', hint='4 zampe, 8 servi: basta una PCA9685', settings=dict(model='walker', walker=dict(legs=4, joints=2))),
    dict(id='drone5', label='Drone da 5 pollici', hint='4 motori 2207', settings=dict(model='drone')),
    dict(id='drone3', label='Drone da 3 pollici', hint='Leggero, 4 motori 1404', settings=dict(model='drone', drone=dict(stack_height=18, legs=10), parts=dict(motor=dict(model='m1404'), fc=dict(model='fc20'), battery=dict(model='lipo_small')))),
    dict(id='hexacopter', label='Esacottero', hint='6 motori', settings=dict(model='drone', drone=dict(motors=6))),
)


def _settings(command):
    return RobotSettings.model_validate(command) if isinstance(command, dict) else command


def _planned(c):
    r = Robot(c)
    KITS[c.model](r)
    if c.layout == 'coupon':
        r.pieces = coupon(r)
    for p in r.pieces:
        if not p.bought:
            p.ops = [(op, k, (d[0], d[1] + c.hole_extra, *d[2:]), at) if op == 'cut' and k == 'cyl' and d[1] <= 6.4 else (op, k, d, at) for op, k, d, at in p.ops]
    unsure = [f'{g.label} ({", ".join(FIELDS[k].lower() for k in g.unsure)})' for g in r.used if g.unsure]
    if unsure:
        r.notes.append('Misura con il calibro prima di stampare, i valori qui sono quelli usuali: ' + '; '.join(unsure) + '.')
    big = [p.name for p in r.pieces if not p.bought and sorted(p.size()[:2])[1] > c.bed]
    if big and not c.split:
        r.notes.append(f'⚠ Non entrano nel piano da {c.bed:g} mm: ' + ', '.join(sorted(set(big))) + '.')
    r.notes += [f'⚠ {k["label"]}: {k["value"]:g} {k["unit"]}, limite {k["limit"]:g}. {k["hint"]}.' for k in r.checks if not k['ok']]
    return r


def _size(r):
    pts = [p.pose(q) for p in r.pieces for q in p.points()]
    lo, hi = ([f(q[i] for q in pts) for i in range(3)] for f in (min, max))
    return dict(zip(('width', 'depth', 'height'), (round(b - a, 1) for a, b in zip(lo, hi))))


def plan(command):
    """Size, parts to print and to buy, checks: no CAD."""
    r = _planned(_settings(command))
    printed = [p for p in r.pieces if not p.bought]
    return dict(size=_size(r), weight=round(sum(p.grams for p in r.pieces)), printed_weight=round(sum(p.grams for p in printed)), part_count=len(r.pieces),
                printed=[dict(name=p.name, role=p.role, grams=round(p.grams, 1), size=[round(v, 1) for v in p.size()]) for p in printed],
                buy=[dict(name=k, count=v) for k, v in r.buy.items()], checks=r.checks, notes=r.notes, steps=list(STEPS[_settings(command).model]))


def joints(command):
    """Motors in wiring order and the sizes the walking program needs. No CAD."""
    r = _planned(_settings(command))
    return dict(motors=r.motors, gait=r.gait, size=_size(r))


def run_command(command):
    from .. import progress
    from ..brep_kit import print_layout
    from .solid import build
    c = _settings(command)
    r, cache, parts = _planned(c), {}, []
    pieces = [p for p in r.pieces if not p.bought or (c.show_bought and c.layout == 'assembly')]
    for i, p in enumerate(pieces):
        progress.stage(p.name)
        with progress.span(i / len(pieces), (i + 1) / len(pieces)):
            parts.append(build(p, cache))
    cut = []
    if c.split:
        from ..bedcut import divide
        parts, cut = divide(parts, (c.bed, c.bed, max(c.bed, 250.)), .1, c.clearance)
        if cut and c.model in ('walker', 'drone'):
            cut.append('⚠ Un pezzo del telaio diviso è meno robusto: incolla bene, oppure riduci le misure.')
    if c.layout != 'assembly':
        parts = print_layout(parts)
        for p in parts:                                           # lying on the bed: not a robot that can move
            p.pop('robot_rig', None)
    for p in parts:
        p['recipe_position'] = list(p['position'])
    s = _size(r)
    return parts, [f'Ingombro {s["width"]:g} × {s["depth"]:g} × {s["height"]:g} mm.', *r.notes, *cut]


def generate(command):
    from .. import progress
    from ..brep_kit import finalize
    c = _settings(command)
    with progress.span(0, .92, 'Costruzione del robot'):
        parts, notes = run_command(c)
    with progress.span(.92, 1, 'Salvataggio in cache'):
        return finalize(c, parts), notes


def catalog():
    return dict(
        parts=[dict(id=p.id, kind=p.kind, label=p.label, hint=p.hint, measures=p.measures, nominal=list(p.nominal), sources=list(p.sources)) for p in PARTS.values()],
        fields=FIELDS, slots={m: [dict(id=k, label=v[0], kinds=list(v[1]), default=v[2]) for k, v in s.items()] for m, s in SLOTS.items()}, boards=BOARDS,
        presets=[dict(id=p['id'], label=p['label'], hint=p['hint'], settings=RobotSettings.model_validate(p['settings']).model_dump(mode='json', exclude={'replace_group'})) for p in PRESETS])
