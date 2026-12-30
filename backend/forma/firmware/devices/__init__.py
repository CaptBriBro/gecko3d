"""Registry of the simulated parts and their library components."""
from __future__ import annotations

from functools import cache

from ...domain.models import Component, Pin
from . import actuators as A, boards as B, expanders as E, lights as L, sensors as S
from .base import Device, Notes, World, sheet  # noqa: F401
from .boards import Board  # noqa: F401

MODELS: dict[str, type[Device]] = {c.model: c for c in (
    B.SuperMini, B.DevKit, L.LedRed, L.LedGreen, L.LedYellow, L.LedBlue, L.LedWhite, L.LedRgb, L.PixelStrip, L.Strip12, L.Lamp,
    S.Dht22, S.Sht31, S.Ds18b20, S.Bh1750, S.Ldr, S.Ultrasonic, S.Pir, S.Soil, S.Button, S.Pot, S.Oled,
    A.Servo, A.Mg90s, A.Mg996r, A.Ds3235, E.Pca9685, A.Byj48, A.Nema17, A.Brushless, A.Coreless, A.Fan, A.Pump, A.RelayModule, A.Mosfet, A.Heater, A.Supply, A.Buzzer, A.Piezo, A.Resistor, A.Diode)}
PREFIX = 'sim-'
KNOWN = {'esp32-c3-supermini': 'esp32c3_supermini'}       # components already in the catalogue


def model_of(component_id: str) -> str | None:
    m = component_id[len(PREFIX):] if component_id.startswith(PREFIX) else KNOWN.get(component_id)
    return m if m in MODELS else None


def _places(n, w, l, two_rows):
    """Contacts inside the outline: one row on the front edge, or two rows along the sides."""
    if two_rows:
        k = n // 2
        step = min(2.54, (l - 2.) / max(k - 1, 1))
        x = min(w / 2 - 1.27, 7.62) if w < 20 else w / 2 - 1.5
        return [(-x, step * ((k - 1) / 2 - i)) for i in range(k)] + [(x, step * ((k - 1) / 2 - i)) for i in range(n - k)]
    step = min(2.54, max(.6, (w - 1.) / max(n - 1, 1)))
    return [(step * (i - (n - 1) / 2), -max(0., l / 2 - 1.)) for i in range(n)]


@cache
def component(model: str) -> Component:
    """Library part with the outline and the contacts the simulator knows. Contacts are placed for the drawing only."""
    c = MODELS[model]
    w, l, h = c.size
    xy = _places(len(c.pins), w, l, issubclass(c, Board))
    size = 'ingombro dal datasheet' if c.size_known and c.sheets else 'ingombro indicativo'
    src = '; '.join(s['title'] for s in c.sources()[:3]) or 'valori scelti da chi progetta'
    return Component(id=PREFIX + model, name=c.label, width=w, length=l, height=h, source=f'{src}. {size}; posizione dei contatti da verificare sul pezzo.'[:900],
                     pins=[Pin(number=q.number, name=q.name, kind=q.kind, voltage=q.voltage, x=round(x, 3), y=round(y, 3)) for q, (x, y) in zip(c.pins, xy)])


def describe(model: str) -> dict:
    c = MODELS[model]
    return dict(model=model, label=c.label, category=c.category, hint=c.hint, component=component(model), params=[q.dump() for q in c.params],
                pins=[dict(number=q.number, name=q.name, role=q.role) for q in c.pins], visual=dict(kind=c.visual, color=c.color, size=list(c.size)),
                sources=c.sources(), notes=c.note)
