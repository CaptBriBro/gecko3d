"""Pieces as plain data (boxes, cylinders, prisms with a pose): the plan needs no CAD."""
from dataclasses import dataclass, field
from math import asin, atan2, cos, degrees, pi, radians, sin

DENSITY = 1.24e-3            # g/mm³, PLA
FILL = .6                    # walls and infill of a usual print


class Pose:
    """Rigid motion: 3×3 rotation and translation."""
    def __init__(self, r=((1, 0, 0), (0, 1, 0), (0, 0, 1)), t=(0, 0, 0)):
        self.r, self.t = r, tuple(map(float, t))

    def __mul__(self, o):
        r = tuple(tuple(sum(self.r[i][k] * o.r[k][j] for k in range(3)) for j in range(3)) for i in range(3))
        return Pose(r, self(o.t))

    def __call__(self, p):
        return tuple(sum(self.r[i][k] * p[k] for k in range(3)) + self.t[i] for i in range(3))

    def way(self, v):
        return tuple(sum(self.r[i][k] * v[k] for k in range(3)) for i in range(3))

    def local(self, p, way=False):
        """A point (or a direction) of the scene seen from this frame."""
        d = p if way else tuple(a - b for a, b in zip(p, self.t))
        return tuple(sum(self.r[k][i] * d[k] for k in range(3)) for i in range(3))

    @property
    def euler(self):
        """Roll, pitch, yaw in degrees (Rz·Ry·Rx, scene convention)."""
        r = self.r
        return degrees(atan2(r[2][1], r[2][2])), degrees(-asin(max(-1, min(1, r[2][0])))), degrees(atan2(r[1][0], r[0][0]))


def move(x=0, y=0, z=0):
    return Pose(t=(x, y, z))


def turn(axis, a):
    c, s = cos(radians(a)), sin(radians(a))
    return Pose({'x': ((1, 0, 0), (0, c, -s), (0, s, c)), 'y': ((c, 0, s), (0, 1, 0), (-s, 0, c)), 'z': ((c, -s, 0), (s, c, 0), (0, 0, 1))}[axis])


@dataclass
class Piece:
    name: str
    role: str
    color: str = '#5f8f86'
    pose: Pose = field(default_factory=Pose)
    bought: bool = False
    weight: float = 0.                     # of bought parts
    lie: tuple = (0., 0., 0.)              # roll, pitch, yaw that lay it on the print bed
    clear: float = 0.                      # see-through amount, 0 = solid
    ops: list = field(default_factory=list)
    note: str = ''
    joints: list = field(default_factory=list)   # joints that move it, from the body outwards: (joint, frame when built)
    touch: tuple = ()                      # points that may touch the ground, in its own frame: (x, y, z, radius)

    def _put(self, op, kind, data, at):
        self.ops.append((op, kind, data, at or Pose()))
        return self

    def box(self, op, x, y, z, at=None):
        """From three (min, max) pairs."""
        return self._put(op, 'box', tuple((float(min(p)), float(max(p))) for p in (x, y, z)), at)

    def cyl(self, op, p, d, h, axis=(0, 0, 1), at=None):
        return self._put(op, 'cyl', (tuple(map(float, p)), float(d), float(h), axis), at)

    def prism(self, op, points, z0, z1, at=None):
        return self._put(op, 'prism', (tuple(points), float(z0), float(z1)), at)

    def ring(self, op, r, z, d, at=None):
        """Torus around Z."""
        return self._put(op, 'ring', (float(r), float(z), float(d)), at)

    def merge(self, other, at):
        for op, kind, data, a in other.ops:
            self.ops.append((op, kind, data, at * a))
        return self

    @staticmethod
    def _volume(kind, d):
        if kind == 'box':
            return (d[0][1] - d[0][0]) * (d[1][1] - d[1][0]) * (d[2][1] - d[2][0])
        if kind == 'cyl':
            return pi * d[1] ** 2 / 4 * d[2]
        if kind == 'ring':
            return 2 * pi * d[0] * pi * d[2] ** 2 / 4
        p = d[0]
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2 * (d[2] - d[1])

    @property
    def grams(self):
        if self.bought:
            return self.weight
        v = sum((1 if op == 'add' else -.8) * self._volume(k, d) for op, k, d, _ in self.ops)
        return max(v, 0) * DENSITY * FILL

    def points(self, only='add'):
        """Corners of everything added, in the frame of the piece."""
        for op, kind, d, at in self.ops:
            if op != only:
                continue
            if kind == 'box':
                yield from (at((x, y, z)) for x in d[0] for y in d[1] for z in d[2])
            elif kind == 'cyl':
                p, dia, h, a = d
                n = [(0, 0, 1), (0, 1, 0)] if abs(a[0]) > .5 else [(1, 0, 0), (0, 0, 1)] if abs(a[1]) > .5 else [(1, 0, 0), (0, 1, 0)]
                for e in (0, h):
                    for k in range(24):
                        c, s = cos(k * pi / 12) * dia / 2, sin(k * pi / 12) * dia / 2
                        yield at(tuple(p[i] + a[i] * e + n[0][i] * c + n[1][i] * s for i in range(3)))
            elif kind == 'prism':
                yield from (at((x, y, z)) for x, y in d[0] for z in d[1:])
            else:
                yield from (at((sx * (d[0] + d[2] / 2), sy * (d[0] + d[2] / 2), d[1] + sz * d[2] / 2)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1))

    def size(self, pose=None):
        pose = pose or turn('z', self.lie[2]) * turn('y', self.lie[1]) * turn('x', self.lie[0])
        pts = [pose(p) for p in self.points()]
        return tuple(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))

    @property
    def center(self):
        """Rough centre of mass in the scene."""
        pts = list(self.points())
        return self.pose(tuple((max(p[i] for p in pts) + min(p[i] for p in pts)) / 2 for i in range(3)))


def rig(piece):
    """How the piece moves, in its own frame: it stays true wherever the robot is put in the scene."""
    r = lambda v: [round(x, 4) for x in v]
    pts = list(piece.points())
    mid = [(max(p[i] for p in pts) + min(p[i] for p in pts)) / 2 for i in range(3)]
    out = dict(mass=r([piece.grams, *mid]), joints=[dict(j, pivot=r(piece.pose.local(at.t)), axis=r(piece.pose.local(at.way((0, 0, 1)), True))) for j, at in piece.joints])
    return dict(out, touch=[r(t) for t in piece.touch]) if piece.touch else out


def build(piece, cache):
    """Exact scene part; equal pieces share one shape."""
    import cadquery as cq
    from ..brep_kit import Body, place
    key = repr([(o, k, d, a.r, a.t) for o, k, d, a in piece.ops])
    body = Body(piece.name, piece.color, piece.role)
    if key in cache:
        body.adds, body._shape = [(cache[key], '')], cache[key]
    else:
        for op, kind, d, at in piece.ops:
            if kind == 'cyl':
                body.cylinder(op, at(d[0]), at.way(d[3]), d[1], d[2])
                continue
            if kind == 'box':
                s = cq.Solid.makeBox(*(b - a for a, b in d), cq.Vector(*(a for a, _ in d)))
            elif kind == 'ring':
                s = cq.Solid.makeTorus(d[0], d[2] / 2, cq.Vector(0, 0, d[1]), cq.Vector(0, 0, 1))
            else:
                w = cq.Wire.makePolygon([cq.Vector(x, y, d[1]) for x, y in d[0]], close=True)
                s = cq.Solid.extrudeLinear(cq.Face.makeFromWires(w), cq.Vector(0, 0, d[2] - d[1]))
            plane = cq.Plane(origin=at.t, xDir=at.way((1, 0, 0)), normal=at.way((0, 0, 1)))
            body.solid(op, s.moved(cq.Location(plane)), check=False)
    part = body.part()
    cache[key] = part['_shape']
    roll, pitch, yaw = piece.pose.euler
    place(part, *piece.pose.t, yaw=yaw, pitch=pitch, roll=roll)
    part['robot_role'] = piece.role
    part['robot_rig'] = rig(piece)
    if piece.bought:
        part['manufacturing_reference'] = True
    if piece.clear:
        part['see_through'] = piece.clear
    if any(piece.lie):
        part['print_frame'] = piece.lie
    return part
