"""Turns planned pieces into exact B-rep scene parts."""
import cadquery as cq

from ..brep_kit import Body
from .geometry import BoxTool, Drill
from .materials import SEE_THROUGH
from .report import color


class PartMaker:
    def make(self, placed, piece, layout):
        body = Body(f'{placed.title} · {piece.name}', color(piece), piece.role)
        if piece.round_axis is None:
            self._box(body, 'add', piece.box)
        else:
            a = piece.round_axis
            start = list(piece.box.center)
            start[a] = piece.box.lo[a]
            self._drill(body, 'add', Drill(a, tuple(start), piece.box.size[a], min(s for i, s in enumerate(piece.box.size) if i != a)))
        for op, tools in (('add', piece.adds), ('cut', piece.cuts)):
            for t in tools:
                self._tool(body, op, t)
        blank = piece.blank
        origin = (blank.center[0], blank.center[1], blank.lo[2])     # handle of the part in the scene
        shape = body.shape().moved(cq.Location(cq.Vector(*(-v for v in origin))))
        part = body.part()
        part['_shape'] = shape
        x, y, z = piece.motion.apply(origin) if piece.motion else origin
        yaw = piece.motion.yaw if piece.motion else 0.
        self._pose(part, (x + placed.x, y + placed.y, z + placed.z), yaw)
        part['terrarium_role'], part['terrarium_module'] = piece.role, placed.m.id
        if piece.bought:
            part['manufacturing_reference'] = True
        if piece.material in SEE_THROUGH:
            part['see_through'] = SEE_THROUGH[piece.material]
        if piece.snap and layout == 'assembly':
            part['snap_faces'] = [dict(face=f, label=f'{placed.title} · {label}', inset=round(float(i), 3), **(dict(depth=round(float(d[0]), 3)) if d else {})) for f, label, i, *d in piece.snap]
        w, d, h = blank.size
        if h > max(w, d):                                            # long parts lie down when spread out
            part['print_frame'] = (0., 90., 0.)
        elif min(w, d) < h:
            part['print_frame'] = (90., 0., 0.) if d < w else (0., 90., 0.)
        return part

    @staticmethod
    def _pose(part, position, yaw):
        from ..brep_kit import place
        place(part, *position, yaw=yaw)

    @staticmethod
    def _box(body, op, b):
        body.solid(op, cq.Solid.makeBox(*b.size, cq.Vector(*b.lo)), check=False)

    @staticmethod
    def _drill(body, op, t):
        axis = tuple(1. if i == t.axis else 0. for i in range(3))
        body.cylinder(op, t.start, axis, t.diameter, t.length)

    def _tool(self, body, op, t):
        if isinstance(t, BoxTool):
            self._box(body, op, t.box)
        elif isinstance(t, Drill):
            self._drill(body, op, t)
        else:                                                        # PrismX: profile in (y, z)
            body.prism(op, (t.x0, 0, 0), (1, 0, 0), (0, 1, 0), list(t.points), t.x1 - t.x0)
