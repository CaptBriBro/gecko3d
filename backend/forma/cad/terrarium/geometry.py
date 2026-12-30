"""Pure-data geometry of the kit: axis-aligned boxes, cut tools and pieces (no CAD).

Everything the generator decides lives here as numbers, so the cut list and the
instant drawing need no B-rep; ``solids.py`` turns the same data into exact solids.
"""
from dataclasses import dataclass, field
from math import cos, radians, sin

EPS = 1e-6
AXES = {'x': 0, 'y': 1, 'z': 2}


@dataclass(frozen=True)
class Box:
    lo: tuple
    hi: tuple

    def __post_init__(self):
        if any(b - a <= EPS for a, b in zip(self.lo, self.hi)):
            raise ValueError('Le misure scelte non lasciano spazio a un elemento: aumenta il modulo o riduci le sezioni')

    @classmethod
    def of(cls, x, y, z):
        """From three (min, max) pairs, in any order inside the pair."""
        return cls(tuple(float(min(p)) for p in (x, y, z)), tuple(float(max(p)) for p in (x, y, z)))

    @property
    def size(self):
        return tuple(b - a for a, b in zip(self.lo, self.hi))

    @property
    def center(self):
        return tuple((a + b) / 2 for a, b in zip(self.lo, self.hi))

    def grown(self, *by):
        return Box(tuple(a - d for a, d in zip(self.lo, by)), tuple(b + d for b, d in zip(self.hi, by)))

    def moved(self, d):
        return Box(tuple(a + t for a, t in zip(self.lo, d)), tuple(b + t for b, t in zip(self.hi, d)))

    def union(self, o):
        return Box(tuple(map(min, self.lo, o.lo)), tuple(map(max, self.hi, o.hi)))

    def hits(self, o, tol=1e-4):
        return all(a0 < b1 - tol and b0 < a1 - tol for a0, a1, b0, b1 in zip(self.lo, self.hi, o.lo, o.hi))


@dataclass(frozen=True)
class BoxTool:
    box: Box
    mark: tuple = ()              # (what it is, the piece it fits) for the workshop drawing

    @property
    def bounds(self):
        return self.box


@dataclass(frozen=True)
class Drill:
    """Cylinder along a main axis, from ``start`` for ``length`` (positive direction)."""
    axis: int
    start: tuple
    length: float
    diameter: float
    mark: tuple = ()              # (what it is, the piece it fits) for the workshop drawing

    @property
    def bounds(self):
        r = self.diameter / 2
        lo, hi = [c - r for c in self.start], [c + r for c in self.start]
        lo[self.axis], hi[self.axis] = self.start[self.axis], self.start[self.axis] + self.length
        return Box(tuple(lo), tuple(hi))


@dataclass(frozen=True)
class PrismX:
    """Polygon in (y, z) extruded along X (dovetails)."""
    x0: float
    x1: float
    points: tuple
    mark: tuple = ()              # (what it is, the piece it fits) for the workshop drawing

    @property
    def bounds(self):
        ys, zs = [p[0] for p in self.points], [p[1] for p in self.points]
        return Box.of((self.x0, self.x1), (min(ys), max(ys)), (min(zs), max(zs)))


@dataclass
class Motion:
    """Pose of an opened part: turn about a vertical hinge, then slide."""
    pivot: tuple = (0., 0.)
    yaw: float = 0.
    shift: tuple = (0., 0., 0.)

    def apply(self, p):
        a = radians(self.yaw)
        dx, dy = p[0] - self.pivot[0], p[1] - self.pivot[1]
        return (self.pivot[0] + dx * cos(a) - dy * sin(a) + self.shift[0],
                self.pivot[1] + dx * sin(a) + dy * cos(a) + self.shift[1], p[2] + self.shift[2])


@dataclass
class Piece:
    """One part to make or buy."""
    name: str
    role: str
    box: Box
    material: str
    adds: list = field(default_factory=list)      # tenons, fingers… beyond the main box
    cuts: list = field(default_factory=list)
    motion: Motion | None = None
    module: str = ''
    bought: bool = False                          # glass, mesh, devices: not made here, never exported
    round_axis: int | None = None                 # cylinder along this axis instead of a block
    color: str = ''                               # overrides the colour of the material
    snap: tuple = ()                              # faces other parts can be laid on: (face, label, inset[, depth below the box])

    @property
    def blank(self):
        """Smallest block the part is cut from, tenons included."""
        b = self.box
        for t in self.adds:
            b = b.union(t.bounds)
        return b

    def cut(self, tool):
        """Add a cut if it reaches the part; True when it does."""
        t = tool.bounds
        if self.box.hits(t) or any(a.bounds.hits(t) for a in self.adds):
            self.cuts.append(tool)
            return True
        return False


@dataclass
class Assembly:
    """Pieces, bought hardware and notes of one module (local coordinates)."""
    pieces: list = field(default_factory=list)
    hardware: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)

    def add(self, piece):
        self.pieces.append(piece)
        return piece

    def buy(self, what, count=1):
        if count:
            self.hardware[what] = self.hardware.get(what, 0) + count

    def note(self, text):
        if text not in self.notes:
            self.notes.append(text)
