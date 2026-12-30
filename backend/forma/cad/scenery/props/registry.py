"""Pieces of the themed scenarios: every piece declares its own controls and builds itself from them.

    @piece('islet', 'Isolotto di roccia', 'common', 'Da mettere in mezzo all’acqua',
           [mm('width', 'Larghezza', 60, 20, 300), pct('rough', 'Irregolarità', .5)])
    def islet(v, k):
        return [k.part('Isolotto', shape, ROCK, pins=[(0, 0)])]

``v`` gives the values (``v.width``), already checked and with the defaults filled in; ``k`` is the kit: scale, clearance,
random numbers, size of the vehicles, parts. The panel, the catalogue and the mouse palette are made from these
declarations: a new piece needs nothing else. See docs/SCENERY_KIT.md.

Rules of a piece: mm, Z up, standing on z = 0 and centred on the origin, front towards -Y; each part one closed solid;
parts never share material; joints leave ``k.gap`` on each side; no wall thinner than ``THIN``; no overhang flatter than
45 degrees when printed as told by ``print_frame`` (or a ⚠ note that says it needs supports); the same values and seed
always give the same shape; new fields default to the old result.
"""
from __future__ import annotations

from types import SimpleNamespace

from .. import noise as N
from ..solids import circle, cut, part, ring_solid

THIN = 1.2                         # thinnest wall or tip, mm
PIN_R, PIN_DEEP, PIN_ROOM = 2., 5., .5    # dowels between a piece and what it stands on
THEMES = dict(common='Rocce, acqua e ponti', maya='Tempio Maya', forest='Bosco incantato', crystal='Grotta di cristallo', steampunk='Porto steampunk',
              japan='Villaggio giapponese', ice='Zona ghiacciata', cyberpunk='Città cyberpunk', volcano='Vulcano')
LED = [('0', 'Nessuna'), ('3', 'LED da 3 mm'), ('5', 'LED da 5 mm')]
PIECES: dict[str, SimpleNamespace] = {}


# ---------------------------------------------------------------- controls
def _field(type_, id, label, default, more):
    show = more.pop('when', None)                                # {'other field': value or list of values}
    return dict(type=type_, id=id, label=label, default=default, **({'when': {a: b if isinstance(b, list) else [b] for a, b in show.items()}} if show else {}), **more)


def mm(id, label, default, lo, hi, step=1, **more):
    """A length; ``zero='naturale'`` when 0 means automatic."""
    return _field('slider', id, label, float(default), dict(min=lo, max=hi, step=step, unit='mm', **more))


def deg(id, label, default, lo, hi, step=1, **more):
    return _field('slider', id, label, float(default), dict(min=lo, max=hi, step=step, unit='°', **more))


def pct(id, label, default, **more):
    return _field('slider', id, label, float(default), dict(min=0, max=1, step=.05, unit='%', **more))


def count(id, label, default, lo, hi, **more):
    return _field('slider', id, label, int(default), dict(min=lo, max=hi, step=1, unit='', **more))


def pick(id, label, default, options, **more):
    return _field('pick', id, label, default, dict(options=[dict(id=a, label=b) for a, b in options], **more))


def check(id, label, default=False, **more):
    return _field('check', id, label, default, more)


def light(default='0', **more):
    """Seat for a LED pushed in from below."""
    return pick('led', 'Posto per la luce', default, LED, **more)


def vehicle(**more):
    """Free passage sized on a vehicle of the track kits: use with ``k.passage(v.fits_for, width, height)``."""
    return pick('fits_for', 'Chi deve passarci', 'none', [('none', 'Misure libere')] + [(i, q['label']) for i, q in vehicles().items()], hint='Larghezza e altezza prese dai kit delle piste, con aria intorno', **more)


def vehicles():
    from ..caves import VEHICLES
    # the covered channel: width and height of the module with its cover, measured in tests/test_scenery_props.py
    return {**VEHICLES, 'aquatic': dict(half=AQUATIC[0], height=AQUATIC[1], label='Percorso acquatico')}


AQUATIC = (83., 265.)


# ---------------------------------------------------------------- pieces
def piece(id, label, theme, hint, fields, steps=None, notes=None, seeded=True):
    """``steps`` / ``notes``: function (v, k) -> list of sentences for «Come si monta» / «Note di stampa» (⚠ first = warning)."""
    if theme not in THEMES or id in PIECES:
        raise ValueError(f'piece {id}')

    def keep(build):
        PIECES[id] = SimpleNamespace(id=id, label=label, theme=theme, hint=hint, fields={f['id']: f for f in fields}, build=build, steps=steps, notes=notes, seeded=seeded)
        return build
    return keep


def values(prop):
    """Checked values of a design, missing ones at their default."""
    load()
    p = PIECES.get(prop.piece)
    if p is None:
        raise ValueError(f'Il pezzo «{prop.piece}» non esiste in questa versione.')
    out = {}
    for i, x in prop.values.items():
        f = p.fields.get(i)
        if f is None:
            raise ValueError(f'{p.label}: il valore «{i}» non esiste.')
        if f['type'] == 'slider':
            if isinstance(x, (bool, str)) or not f['min'] - 1e-6 <= x <= f['max'] + 1e-6:
                raise ValueError(f'{p.label}: «{f["label"]}» va da {f["min"]:g} a {f["max"]:g}.')
            x = int(round(x)) if isinstance(f['default'], int) else float(x)
        elif f['type'] == 'pick' and x not in [o['id'] for o in f['options']]:
            raise ValueError(f'{p.label}: scelta non valida per «{f["label"]}».')
        elif f['type'] == 'check' and not isinstance(x, bool):
            raise ValueError(f'{p.label}: «{f["label"]}» è sì o no.')
        out[i] = x
    return p, SimpleNamespace(**{i: out.get(i, f['default']) for i, f in p.fields.items()})


class Kit:
    """What every piece may need."""

    def __init__(self, c, fits):
        self.seed, self.gap, self.fits, self.peg = c.prop.seed, c.clearance, fits, c.prop.mount == 'peg'
        self.scale = c.person / 1750                              # real millimetres -> millimetres of the scene

    def rng(self, *tag):
        """Random numbers of one named choice: adding a choice never changes the others."""
        return N.rng(self.seed, *tag)

    def passage(self, who, width, height):
        """Free (width, height): the asked ones or those of the vehicle."""
        if who == 'none':
            return width, height
        from ..caves import AIR
        q = vehicles()[who]
        return 2 * (q['half'] + AIR), q['height'] + AIR

    def part(self, name, shape, color, role='scenery_prop', at=(0., 0., 0.), print_frame=None, pins=()):
        """A part of the piece. Roles: scenery_prop, scenery_glass (lets the light through), scenery_water.

        ``pins``: points (x, y) under a part standing on z = 0 where a dowel may go, at least 4 mm inside its edge."""
        if pins and self.peg:
            r = PIN_R + self.fits.get('press')
            shape = cut(shape, [ring_solid([circle(r, -1, 20, (x, y), outside=True), circle(r, PIN_DEEP + PIN_ROOM, 20, (x, y), outside=True)]) for x, y in pins], 'foro per la spina')
        o = part(name, shape, color, role, at, print_frame)
        o['_pins'] = [(at[0] + x, at[1] + y) for x, y in pins] if self.peg else []
        return o


def dowel():
    c, h = .4, PIN_DEEP
    return ring_solid([circle(PIN_R - c, -h, 20), circle(PIN_R, -h + c, 20), circle(PIN_R, h - c, 20), circle(PIN_R - c, h, 20)])


def build(c, fits):
    p, v = values(c.prop)
    k = Kit(c, fits)
    out = p.build(v, k)
    pins = [q for o in out for q in o.pop('_pins')]
    return out + [part('Spina', dowel(), '#c9a36a', 'scenery_pin', (x, y, 0.)) for x, y in pins]


def plan(c, fits):
    p, v = values(c.prop)
    k = Kit(c, fits)
    notes, steps = list(p.notes(v, k)) if p.notes else [], list(p.steps(v, k)) if p.steps else [f'{p.label}: stampa i pezzi e appoggiali al loro posto.']
    if getattr(v, 'fits_for', 'none') != 'none':
        w, h = k.passage(v.fits_for, 0, 0)
        notes.append(f'Passaggio libero {w:.0f} × {h:.0f} mm, per: {vehicles()[v.fits_for]["label"]}. Vale sul dritto: in curva i veicoli sporgono, lascia più spazio.')
    if k.peg:
        steps.append(f'Sotto ci sono fori per spine da {2 * PIN_R:g} mm: infila le spine nella base del kit, oppure fai nel tuo piano fori da {2 * (PIN_R + fits.get("press")):.1f} mm profondi {PIN_DEEP + PIN_ROOM:g} mm.')
    return dict(notes=notes, steps=steps)


def load():
    """Imports every module of this folder once: they register their pieces."""
    import importlib
    import pkgutil
    from . import __path__ as here
    for m in sorted(q.name for q in pkgutil.iter_modules(here)):
        if m != 'registry':
            importlib.import_module(f'{__package__}.{m}')


def catalog():
    from ..scenarios import SCENARIOS
    load()
    order = list(THEMES)
    return dict(themes=[dict(id=i, label=t) for i, t in THEMES.items()], vehicles=vehicles(), scenarios=SCENARIOS,
                pieces=[dict(id=p.id, label=p.label, theme=p.theme, hint=p.hint, seeded=p.seeded, fields=[{a: b for a, b in f.items() if a != 'default'} for f in p.fields.values()],
                             values={i: f['default'] for i, f in p.fields.items()}) for p in sorted(PIECES.values(), key=lambda p: order.index(p.theme))])
