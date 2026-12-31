"""What every simulated part has: values, pins, circuit elements, behaviour in time, visible state."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path


@cache
def datasheets():
    raw = json.loads((Path(__file__).resolve().parents[1] / 'datasheets.json').read_text(encoding='utf-8'))
    return {p['id']: p for p in raw['parts']}


def sheet(part, name, pick='value'):
    """Value of a datasheet parameter; a missing one is an error of ours, never a guess."""
    v = datasheets()[part]['params'][name][pick]
    if v is None:
        raise KeyError(f'{part}.{name}.{pick} manca in datasheets.json')
    return v


@dataclass(frozen=True)
class Param:
    id: str
    label: str
    default: object
    unit: str = ''
    kind: str = 'number'           # number | choice | bool | text | color
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: tuple = ()
    live: bool = False             # moved by the person while the program runs

    def clean(self, v):
        if self.kind == 'bool':
            return bool(v)
        if self.kind == 'number':
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise ValueError(f'{self.label}: serve un numero') from None
            if v != v or (self.min is not None and v < self.min) or (self.max is not None and v > self.max):
                raise ValueError(f'{self.label}: valore fra {self.min:g} e {self.max:g}')
            return v
        v = str(v)
        if self.kind == 'choice' and v not in {str(o[0]) for o in self.options}:
            raise ValueError(f'{self.label}: scelta non ammessa')
        return v[:200]

    def dump(self):
        return dict(id=self.id, label=self.label, unit=self.unit, kind=self.kind, default=self.default, min=self.min, max=self.max,
                    step=self.step, live=self.live, options=[dict(value=str(a), label=b) for a, b in self.options] or None)


@dataclass(frozen=True)
class PinSpec:
    number: str
    name: str
    kind: str = 'passive'          # kind of domain.models.Pin
    role: str = ''                 # wiring role: vcc33 | vcc5 | vcc12 | gnd | signal | sda | scl | adc | pwm | load+ | load- | free
    voltage: float | None = None


class Notes:
    """Messages for the person, one per id."""

    def __init__(self):
        self.items = {}

    def add(self, id, message, severity='warning', device=None):
        self.items.setdefault(id, dict(id=id, severity=severity, device=device, message=message))

    def drop(self, id):
        self.items.pop(id, None)


@dataclass
class World:
    """Air around the parts. ``temperature``: one volume that heats up and loses heat."""
    ambient_c: float = 20.
    temperature_c: float = 20.
    humidity: float = 50.
    light_lux: float = 200.
    volume_l: float = 60.
    loss_w_per_k: float = 1.5
    react: bool = True
    heat_w: float = 0.             # set by the parts at every slice
    lamp_lux: float = 0.
    extra_loss: float = 0.
    wet_per_min: float = 0.
    rest_humidity: float = field(default=None)
    MASS = 12.                     # J/(litre K): air plus glass, soil and furniture (model choice)

    def __post_init__(self):
        if self.rest_humidity is None:
            self.rest_humidity = self.humidity

    def tick(self, dt):
        if self.react:
            g = self.loss_w_per_k + self.extra_loss
            goal, tau = self.ambient_c + self.heat_w / g, self.MASS * self.volume_l / g
            k = 1 - 2.718281828459045 ** (-dt / tau)
            self.temperature_c += (goal - self.temperature_c) * k
            self.humidity += self.wet_per_min * dt / 60
            self.humidity += (self.rest_humidity - self.humidity) * (1 - 2.718281828459045 ** (-dt / (1200 / (1 + 4 * self.extra_loss))))
            self.humidity = min(100., max(0., self.humidity))
        self.heat_w = self.lamp_lux = self.extra_loss = self.wet_per_min = 0.

    @property
    def lux(self):
        return self.light_lux + self.lamp_lux

    def dump(self):
        return dict(temperature_c=round(self.temperature_c, 2), humidity=round(self.humidity, 1), light_lux=round(self.light_lux, 1), ambient_c=round(self.ambient_c, 2))


class Device:
    """One part. Subclasses are registered in ``devices/__init__.py``."""
    model = label = category = hint = ''
    visual = 'part'
    color = '#8fa3b5'
    size = (10., 10., 5.)
    sheets: tuple = ()             # ids in datasheets.json
    note = ''
    size_known = True
    real = ''                      # id in cad/robot/parts.py whose measures shape the 3D model
    params: tuple[Param, ...] = ()
    pins: tuple[PinSpec, ...] = ()

    def __init__(self, id, label, values, sim):
        self.id, self.label, self.sim = id, label, sim
        self.p = {q.id: q.default for q in self.params}
        for k, v in values.items():
            self.set(k, v)
        self.dead = False
        self.t = 0.                 # seconds integrated since the last frame
        self.amps = 0.              # charge integrated since the last frame
        self.over = 0.              # seconds over the limit

    def set(self, k, v):
        q = next((q for q in self.params if q.id == k), None)
        if q is None:
            raise ValueError(f'{self.label}: il valore «{k}» non esiste')
        self.p[k] = q.clean(v)

    def net(self, pin):
        return self.sim.net_of(self.id, pin)

    def wired(self, *pins):
        return all(self.sim.connected(self.id, q) for q in (pins or [q.number for q in self.pins]))

    # -- electricity
    def elements(self) -> dict:
        return {}

    def flags(self):
        """Everything ``elements`` depends on (hashable)."""
        return ()

    def across(self, sol, a, b):
        return sol.v.get(self.net(a), 0.) - sol.v.get(self.net(b), 0.)

    def volts(self, a, b):
        """Mean voltage between two pins now (PWM included)."""
        return sum(w * self.across(s, a, b) for w, s in self.sim.ops)

    def amp(self, sol, k):
        return sol.i.get((self.id, k), 0.)

    def integrate(self, dt, ops):
        pass

    # -- time and links with the program
    def tick(self, dt):
        pass

    def edge(self, t, net, level):
        """A GPIO wired here changed level at ``t`` (s)."""

    def problems(self):
        """Wiring mistakes that can be seen before running."""
        return []

    def supply(self, plus, minus, low, name='alimentazione', high=None):
        out = []
        if not self.wired(plus) or not self.wired(minus):
            out.append(f'Collega {plus} e {minus}: senza {name} non funziona')
        return out

    def state(self):
        return {}

    def frame(self):
        """Visible state averaged since the last frame, then restart the average."""
        s = dict(kind=self.visual, on=False, brightness=0., color=None, pixels=None, angle=None, rpm=None, value='',
                 current_ma=round(1000 * self.amps / self.t, 2) if self.t else 0., volts=0., damaged=self.dead, display=None)
        if {'VCC', 'GND'} <= {q.number for q in self.pins}:
            s['volts'] = round(self.volts('VCC', 'GND'), 2)
        s.update(self.state())
        self.t = self.amps = 0.
        return s

    @classmethod
    def sources(cls):
        return [dict(title=s['title'], url=s['url']) for k in cls.sheets for s in datasheets()[k]['sources']]


def num(v, digits=1):
    """Italian number."""
    return f'{v:.{digits}f}'.replace('.', ',')
