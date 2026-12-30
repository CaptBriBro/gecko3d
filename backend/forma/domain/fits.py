"""Printing fits / tolerances shared by every kit (tracks, castle, decor, moat…).

One ``Fits`` per command (or per project, as the default). A fit is the
clearance **per side** in mm between two printed parts that mate:

    sliding   joints that slide together: puzzle/dovetail track joints, castle
              dovetail receivers/tenons, tunnel and tube spigots
    press     parts pushed in to stay: pins/pegs, filament pins, dowels
    loose     parts that must turn freely: axles in bores, wheels on axles,
              hinge pins, drawbridge, doors
    snap      parts that click: ball-socket couplers, clips, click ridges
    stacking  parts stacked on top of each other: support tenons/sockets, brick
              studs / tongues / pin holes, section centring pegs
    seat      inserts sitting in a pocket: LEDs, tube ports, magnets, panels,
              gaskets, bearings

plus ``gasket`` = O-ring / gasket compression in %.

Resolution: preset (Stretto / Normale / Largo) + material + nozzle modifiers,
then any explicit per-fit override. ``resolve(fits, clearance)`` returns the
``FitTable`` generators read through ``fits.get('sliding')``; when ``fits`` is
None the table reproduces the legacy single ``clearance`` exactly (old projects
and recipes regenerate identically).
"""
from typing import Literal
from pydantic import Field, ConfigDict
from sqlmodel import SQLModel


class Model(SQLModel):
    """Same base as ``forma.domain.models.Model`` (kept local: models.Project imports this module)."""
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


FitKind = Literal['sliding', 'press', 'loose', 'snap', 'stacking', 'seat']
FIT_KINDS: tuple[str, ...] = ('sliding', 'press', 'loose', 'snap', 'stacking', 'seat')
FitPreset = Literal['stretto', 'normale', 'largo']
FitMaterial = Literal['PLA', 'PETG', 'ASA', 'TPU']

# label, help, (min, max) in mm per side
FIT_INFO: dict[str, dict] = {
    'sliding': dict(label='Incastro scorrevole', range=(0., 1.),
                    help='Giunti a puzzle e a coda di rondine dei binari, code di rondine del castello, innesti di tunnel e tubi: '
                         'si infilano a mano e restano allineati.'),
    'press': dict(label='Incastro a pressione', range=(-.1, .6),
                  help='Perni, spine, pioli e tasselli (anche spezzoni di filamento): entrano spingendo e restano fermi.'),
    'loose': dict(label='Gioco rotante', range=(.05, 1.2),
                  help='Assi nei fori, ruote sugli assi, cerniere, ponte levatoio, porte: devono girare liberi.'),
    'snap': dict(label='Aggancio a scatto', range=(0., .8),
                 help='Ganci a sfera dei vagoni, clip, nervature a scatto: entrano con un clic e si staccano a mano.'),
    'stacking': dict(label='Impilamento', range=(0., .8),
                     help='Tenoni e sedi dei sostegni, bottoncini/lingue/fori dei mattoni, pioli di centraggio delle sezioni.'),
    'seat': dict(label='Sedi e alloggiamenti', range=(0., .8),
                 help='Sedi di LED, porte e innesti dei tubi, tasche dei magneti, pannelli e guarnizioni, cuscinetti.'),
}
GASKET_INFO = dict(label='Compressione guarnizioni', range=(5., 45.), unit='%',
                   help='Quanto viene schiacciato un O-ring o una guarnizione nella sua gola (percentuale dello spessore).')

PRESETS: dict[str, dict[str, float]] = {
    'stretto': dict(sliding=.15, press=.05, loose=.2, snap=.12, stacking=.12, seat=.12, gasket=25.),
    'normale': dict(sliding=.25, press=.1, loose=.3, snap=.2, stacking=.2, seat=.2, gasket=25.),
    'largo': dict(sliding=.35, press=.18, loose=.45, snap=.3, stacking=.3, seat=.3, gasket=20.),
}
PRESET_INFO = {
    'stretto': dict(label='Stretto', help='Stampante ben tarata: incastri precisi, poco gioco.'),
    'normale': dict(label='Normale', help='Valori consigliati per la maggior parte delle stampanti.'),
    'largo': dict(label='Largo', help='Prime stampe, PETG che fa fili, stampanti poco tarate.'),
}
# mm added to every fit (TPU is flexible: press/snap fits can be tighter)
MATERIAL_MOD: dict[str, dict[str, float]] = {
    'PLA': {},
    'PETG': dict(sliding=.05, press=.05, loose=.05, snap=.05, stacking=.05, seat=.05),
    'ASA': dict(sliding=.05, press=.03, loose=.05, snap=.03, stacking=.05, seat=.05),
    'TPU': dict(sliding=.1, press=-.05, loose=.1, snap=-.05, stacking=.05, seat=0.),
}
NOZZLE_MOD: dict[float, float] = {.4: 0., .6: .05}


def _clamp(kind: str, v: float) -> float:
    lo, hi = FIT_INFO[kind]['range']
    return round(min(hi, max(lo, v)), 4)


class Fits(Model):
    """Fit preset + modifiers + optional explicit overrides (mm per side)."""
    preset: FitPreset = 'normale'
    material: FitMaterial = 'PLA'
    nozzle: float = Field(default=.4, ge=.2, le=1.2)
    sliding: float | None = Field(default=None, ge=-.1, le=1.2)
    press: float | None = Field(default=None, ge=-.1, le=1.2)
    loose: float | None = Field(default=None, ge=-.1, le=1.2)
    snap: float | None = Field(default=None, ge=-.1, le=1.2)
    stacking: float | None = Field(default=None, ge=-.1, le=1.2)
    seat: float | None = Field(default=None, ge=-.1, le=1.2)
    gasket: float | None = Field(default=None, ge=5, le=45)

    def base(self, kind: str) -> float:
        """Preset + material + nozzle value of ``kind`` (no override)."""
        base = PRESETS[self.preset]
        if kind == 'gasket':
            return base['gasket']
        nz = min(NOZZLE_MOD, key=lambda n: abs(n - self.nozzle))
        return _clamp(kind, base[kind] + MATERIAL_MOD[self.material].get(kind, 0.) + NOZZLE_MOD[nz])

    def value(self, kind: str) -> float:
        v = getattr(self, kind)
        return float(v) if v is not None else self.base(kind)

    def resolved(self) -> dict[str, float]:
        return {k: self.value(k) for k in (*FIT_KINDS, 'gasket')}

    def offset(self, kind: str, delta: float) -> 'Fits':
        """Copy with ``kind`` shifted by ``delta`` mm (calibration coupons)."""
        return self.model_copy(update={kind: round(self.value(kind) + delta, 4)})


class FitTable:
    """Resolved fits handed to generators.

    ``get(kind, legacy=…)``: with explicit fits the per-kind value; in legacy mode
    (command without ``fits``) the old geometry: ``legacy`` when the site used a
    different expression of ``clearance``, otherwise ``clearance`` itself.
    """
    __slots__ = ('values', 'clearance', 'legacy')

    def __init__(self, values: dict[str, float] | None, clearance: float):
        self.legacy = values is None
        self.values = values or {}
        self.clearance = float(clearance)

    def get(self, kind: str, legacy: float | None = None) -> float:
        if kind not in FIT_KINDS:
            raise KeyError(f'Tipo di incastro sconosciuto: {kind}')
        if self.legacy:
            return self.clearance if legacy is None else float(legacy)
        return self.values[kind]

    def diametral(self, kind: str, legacy: float | None = None) -> float:
        """Clearance on a diameter (hole Ø = part Ø + this): 2 × fit; legacy: ``legacy`` or ``clearance``."""
        if self.legacy:
            return self.clearance if legacy is None else float(legacy)
        return 2 * self.values[kind]

    def explicit(self, kind: str) -> float | None:
        """The fit, or None in legacy mode (callee keeps its own historical constant)."""
        return None if self.legacy else self.get(kind)

    def gasket(self, legacy: float = 25.) -> float:
        """O-ring / gasket compression in %."""
        return float(legacy) if self.legacy else self.values['gasket']

    def spec(self) -> dict | None:
        """JSON-ready form for worker specs / cache keys (None = legacy)."""
        return None if self.legacy else dict(self.values)

    def __repr__(self):
        return f'FitTable(legacy, {self.clearance})' if self.legacy else f'FitTable({self.values})'


def resolve(fits: 'Fits | dict | FitTable | None', clearance: float) -> FitTable:
    """FitTable from a command's ``fits`` (model, dict, table or None) and legacy ``clearance``."""
    if isinstance(fits, FitTable):
        return fits
    if fits is None:
        return FitTable(None, clearance)
    if isinstance(fits, dict):
        if set(fits) >= set(FIT_KINDS) and 'preset' not in fits:
            return FitTable({k: float(v) for k, v in fits.items()}, clearance)  # already resolved (FitTable.spec)
        fits = Fits.model_validate(fits)
    return FitTable(fits.resolved(), clearance)


def catalog() -> dict:
    """JSON-ready description for the UI (labels, help, ranges, presets, modifiers)."""
    return dict(kinds=[dict(id=k, **{**FIT_INFO[k], 'range': list(FIT_INFO[k]['range'])}) for k in FIT_KINDS],
                gasket={**GASKET_INFO, 'range': list(GASKET_INFO['range'])},
                presets=[dict(id=k, **PRESET_INFO[k], values=PRESETS[k]) for k in PRESETS],
                materials={k: MATERIAL_MOD[k] for k in MATERIAL_MOD},
                nozzles={str(k): v for k, v in NOZZLE_MOD.items()})
