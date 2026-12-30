"""Interface every track family implements (coaster, train, waterslide, car).

A family only decides *what* its pieces look like; the core decides *where*
(paths, frames, joints placement, supports, chaining, print layout).
"""
from dataclasses import dataclass, field
from typing import Any
from .path import Frame
from .joints import JointSpec
from .supports import SupportSpec
from ...domain.fits import FitTable, resolve


@dataclass(frozen=True)
class PieceDef:
    id: str
    label: str
    group: str                         # e.g. 'Rettilinei', 'Curve', 'Salite', 'Speciali', 'Adattatori'
    description: str
    path: dict                         # TrackPath kwargs
    ends: tuple = ('female', 'male')   # 'female' | 'male' | 'none' (buffer / terminal)
    options: dict = field(default_factory=dict)


@dataclass(frozen=True)
class VehicleDef:
    id: str
    label: str
    description: str
    role: str = 'lead'                 # 'lead' (front vehicle) or 'module' (trailing car)


@dataclass
class PieceContext:
    """Everything a family needs to build one piece."""
    piece: PieceDef
    path: Any                          # TrackPath
    frames: list[Frame]
    joint: JointSpec
    clearance: float                   # sliding fit of the end joints (legacy: the command clearance)
    ties: bool
    options: dict
    fits: FitTable | None = None       # every mating fit: ``ctx.fit('loose')``; None = legacy clearance

    def __post_init__(self):
        if self.fits is None:
            self.fits = resolve(None, self.clearance)

    def fit(self, kind: str, legacy: float | None = None) -> float:
        """Clearance per side of a mating feature of type ``kind`` (see ``forma.domain.fits``)."""
        return self.fits.get(kind, legacy)

    @property
    def first(self):
        return self.frames[0]

    @property
    def last(self):
        return self.frames[-1]


class TrackFamily:
    id = ''
    label = ''
    description = ''
    height_step = 25.0                 # mm, deck underside heights are multiples of this
    gauge = 30.0                       # rail / lane spacing, mm (family meaning)
    deck_width = 40.0                  # width hugged by the support cradle at joints
    color = '#c94f4f'
    support_style = 'lattice'

    # -- catalogue -------------------------------------------------------
    def pieces(self) -> list[PieceDef]:
        raise NotImplementedError

    def vehicles(self) -> list[VehicleDef]:
        raise NotImplementedError

    def piece(self, piece_id: str) -> PieceDef:
        for p in self.pieces():
            if p.id == piece_id:
                return p
        raise ValueError(f'Pezzo «{piece_id}» non presente nel catalogo {self.label}')

    def examples(self) -> list[dict]:
        """Curated example layouts: {id, label, description, items, elevation, supports,
        vehicle, closed, tags, train}. Default: ``families/<id>_examples.py`` if present, else []."""
        from .examples import load_examples
        return load_examples(self.id)

    def vehicle(self, vehicle_id: str, role: str | None = None) -> VehicleDef:
        options = [v for v in self.vehicles() if role is None or v.role == role]
        if vehicle_id in ('', 'auto'):
            if not options:
                raise ValueError('Nessun veicolo disponibile')
            return options[0]
        for v in options:
            if v.id == vehicle_id:
                return v
        raise ValueError(f'Veicolo «{vehicle_id}» non presente nel catalogo {self.label}')

    # -- geometry --------------------------------------------------------
    def joint_spec(self, style: str) -> JointSpec:
        """Joint geometry for ``style`` ('auto' = family default)."""
        raise NotImplementedError

    def support_spec(self, style: str = 'auto') -> SupportSpec:
        raise NotImplementedError

    def build_piece(self, ctx: PieceContext) -> list[dict]:
        """Return the parts of one piece in its local frame (start at origin, +X)."""
        raise NotImplementedError

    def build_vehicle(self, lead: VehicleDef, modules: list[VehicleDef], clearance: float, options: dict) -> list[dict]:
        """Parts of a train of vehicles in running pose.

        Families that accept a ``fits`` keyword (``FitTable``) get every fit
        (loose axles/wheels, snap couplers, seat magnets…); the others receive
        ``clearance`` = the loose fit (legacy: the command clearance).

        Local frame: origin on the track centreline at deck-underside level of a
        straight level piece, heading +X; lead vehicle forward, modules toward -X.
        """
        raise NotImplementedError
