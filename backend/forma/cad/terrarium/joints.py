"""Joints between frame members and between drawer sides.

``FRAME_JOINTS`` and ``DRAWER_JOINTS`` are registries: a new joint is one class.
A frame joint fixes the end of a horizontal rail into a host. Two rails meeting
in the same post use different ``lane``s, so their tenons or dowels never cross.
"""
from dataclasses import dataclass
from math import radians, tan

from .geometry import Assembly, Box, BoxTool, Drill, Piece, PrismX


@dataclass
class Meeting:
    """The end of ``rail`` (along ``axis``) reaching ``host`` in direction ``sign``."""
    rail: Piece
    host: Piece
    axis: int
    sign: int
    zone: tuple                    # heights free from panel grooves
    lane: int = 0
    lanes: int = 1
    outer: int = -1                # side of the visible face along the other horizontal axis
    corner: bool = True            # rail ends in a post / stile; False = T into another rail

    @property
    def side(self):
        return 1 - self.axis

    @property
    def face(self):
        """Plane where the shoulder of the rail touches the host."""
        return self.rail.box.hi[self.axis] if self.sign > 0 else self.rail.box.lo[self.axis]

    @property
    def host_depth(self):
        return self.host.box.size[self.axis]

    @property
    def thickness(self):
        return self.rail.box.size[self.side]

    def lane_zone(self, gap=1.):
        z0, z1 = self.zone
        h = (z1 - z0) / self.lanes
        return (z0 + h * self.lane + (gap if self.lane else 0), z0 + h * (self.lane + 1) - (gap if self.lane < self.lanes - 1 else 0))

    def box(self, inward, outward, side, z):
        """Box from ``inward`` mm inside the rail to ``outward`` mm inside the host."""
        spans = [None, None, z]
        spans[self.axis] = (self.face - self.sign * inward, self.face + self.sign * outward)
        spans[self.side] = side
        return Box.of(*spans)

    def drill(self, inward, outward, z, diameter, *mark):
        start = [0., 0., z]
        a, b = self.face - self.sign * inward, self.face + self.sign * outward
        start[self.axis] = min(a, b)
        # in the middle of the wood the two parts share: a wide batten may stick out beside the post
        r, h, i = self.rail.box, self.host.box, self.side
        start[i] = (max(r.lo[i], h.lo[i]) + min(r.hi[i], h.hi[i])) / 2
        return Drill(self.axis, tuple(start), abs(b - a), diameter, mark)

    def heights(self, count, diameter):
        """Hole heights of this lane, interleaved with the other lane; fewer when space is short."""
        z0, z1 = self.zone
        for n in range(count, 0, -1):
            slots = n * self.lanes
            pitch = (z1 - z0) / slots
            if pitch >= diameter + 2:
                return [z0 + pitch * (i * self.lanes + self.lane + .5) for i in range(n)]
        raise ValueError(f'{self.rail.name}: fori Ø{diameter:g} troppo grandi per un traverso alto '
                         f'{self.rail.box.size[2]:g} mm. Aumenta l’altezza del traverso o riduci il diametro.')


class FrameJointMaker:
    id = ''
    label = ''
    hint = ''
    fields: tuple = ()             # settings that matter for this joint, for the UI

    def __init__(self, settings):
        self.s = settings

    def make(self, m: Meeting, out: Assembly):
        raise NotImplementedError


class ScrewJoint(FrameJointMaker):
    id, label = 'screw', 'Testa a testa con viti'
    hint = 'La più semplice: foro passante nel montante e preforo nel traverso.'
    fields = ('screw_diameter', 'screw_length', 'count')

    def make(self, m, out):
        d = min(self.s.screw_diameter, m.thickness / 3)
        length = max(self.s.screw_length, m.host_depth + 4 * d)
        zs = m.heights(self.s.count, 2 * d)
        for z in zs:
            m.host.cut(m.drill(0, m.host_depth + 1, z, d + .5, 'Foro per vite', m.rail.name))
            m.rail.cut(m.drill(length - m.host_depth, 0, z, max(1.5, .65 * d), 'Preforo per vite', m.host.name))
        out.buy(f'Vite Ø{d:g} × {length:g} mm', len(zs))


class DowelJoint(FrameJointMaker):
    id, label = 'dowel', 'Spine di legno'
    hint = 'Spine incollate a metà fra montante e traverso: invisibili dall’esterno.'
    fields = ('dowel_diameter', 'dowel_length', 'count', 'clearance')

    def make(self, m, out):
        d = min(self.s.dowel_diameter, round(m.thickness / 2.5, 1))
        half = min(self.s.dowel_length / 2, m.host_depth - 3)
        zs = m.heights(self.s.count, d)
        for z in zs:
            hole = d + self.s.clearance
            m.host.cut(m.drill(0, half + 1, z, hole, 'Foro per spina', m.rail.name))
            m.rail.cut(m.drill(half + 1, 0, z, hole, 'Foro per spina', m.host.name))
        out.buy(f'Spina di legno Ø{d:g} × {2 * half:g} mm', len(zs))


class TenonJoint(FrameJointMaker):
    id, label = 'mortise_tenon', 'Tenone e mortasa'
    hint = 'Il classico della falegnameria: il traverso entra nel montante, molto robusto.'
    fields = ('tenon_length', 'tenon_thickness', 'clearance')

    def make(self, m, out):
        c = self.s.clearance
        length = min(self.s.tenon_length or .65 * m.host_depth, m.host_depth - 3)
        thick = min(self.s.tenon_thickness or m.thickness / 3, m.thickness - 4)
        z0, z1 = m.lane_zone()
        if z1 - z0 < 5:
            raise ValueError(f'{m.rail.name}: traverso alto {m.rail.box.size[2]:g} mm troppo basso per due tenoni '
                             'sfalsati. Aumenta l’altezza del traverso o usa le viti.')
        mid = m.rail.box.center[m.side]
        side = (mid - thick / 2, mid + thick / 2)
        m.rail.adds.append(BoxTool(m.box(1, length, side, (z0, z1)), ('Tenone', m.host.name)))
        m.host.cut(BoxTool(m.box(0, length + 1, (side[0] - c, side[1] + c), (z0 - c, z1 + c)), ('Mortasa', m.rail.name)))


class HalfLapJoint(FrameJointMaker):
    id, label = 'half_lap', 'Mezzo legno'
    hint = 'Le due parti si sovrappongono a metà spessore: facile da tagliare, si vede dall’esterno.'
    fields = ('clearance',)

    def make(self, m, out):
        if not m.corner:           # a T between rails: a hidden tenon keeps both members whole
            return TenonJoint(self.s).make(m, out)
        c = self.s.clearance
        lo, hi = m.rail.box.lo[m.side], m.rail.box.hi[m.side]
        mid = (lo + hi) / 2
        side = (lo, mid) if m.outer < 0 else (mid, hi)
        # the second rail stops against the lap of the first one, already inside the post
        reach = m.host_depth if m.lane == 0 else m.host_depth / 2 - c
        z = (m.rail.box.lo[2], m.rail.box.hi[2])
        m.rail.adds.append(BoxTool(m.box(1, reach, side, z), ('Mezzo legno, linguetta', m.host.name)))
        inner = (side[0] - 1, mid + c) if m.outer < 0 else (mid - c, side[1] + 1)
        ends = reach + (1 if m.lane == 0 else 0)
        m.host.cut(BoxTool(m.box(0, ends, inner, (z[0] - c, z[1] + c)), ('Mezzo legno, scasso', m.rail.name)))


class BracketJoint(FrameJointMaker):
    id, label = 'bracket', 'Angolari metallici'
    hint = 'Nessuna lavorazione: angolari avvitati all’interno, smontabile.'

    def make(self, m, out):
        out.buy('Angolare metallico con viti', 1)


FRAME_JOINTS = {j.id: j for j in (TenonJoint, DowelJoint, HalfLapJoint, ScrewJoint, BracketJoint)}


# ------------------------------------------------------------------ drawer corners
class DrawerCorner:
    """Joins a drawer side into the front / back board. ``end``: -1 front, +1 back."""
    id = ''
    label = ''
    hint = ''

    def __init__(self, settings):
        self.s = settings

    def make(self, side: Piece, board: Piece, end: int):
        pass

    def reach(self, board, end):
        """(outer face, contact face) of the board along Y."""
        return (board.box.lo[1], board.box.hi[1]) if end < 0 else (board.box.hi[1], board.box.lo[1])


class ButtCorner(DrawerCorner):
    id, label, hint = 'butt', 'Testa a testa', 'Incollato e avvitato: il più rapido.'


class RabbetCorner(DrawerCorner):
    id, label, hint = 'rabbet', 'A battuta', 'Il fianco entra per metà nel frontale: allineamento facile.'

    def make(self, side, board, end):
        outer, inner = self.reach(board, end)
        mid, c = (outer + inner) / 2, self.s.clearance
        x, z = (side.box.lo[0], side.box.hi[0]), (side.box.lo[2], side.box.hi[2])
        side.adds.append(BoxTool(Box.of(x, (mid, inner - end), z), ('Battuta, linguetta', board.name)))
        board.cut(BoxTool(Box.of((x[0] - c, x[1] + c), (mid + end * c, inner - end), (z[0] - 1, z[1] + 1)), ('Battuta, scasso', side.name)))


class FingerCorner(DrawerCorner):
    id, label, hint = 'finger', 'A pettine', 'Dita alternate: molta superficie di colla, si taglia anche al laser.'

    def slots(self, z0, z1):
        """Heights of the fingers of the side: every second slot, an odd total keeps the ends on the board."""
        n = max(3, round((z1 - z0) / self.s.finger_width))
        n += 1 - n % 2
        w = (z1 - z0) / n
        return [(z0 + i * w, z0 + (i + 1) * w) for i in range(1, n, 2)]

    def make(self, side, board, end):
        outer, inner = self.reach(board, end)
        c = self.s.clearance
        x = (side.box.lo[0], side.box.hi[0])
        for z in self.slots(side.box.lo[2], side.box.hi[2]):
            side.adds.append(BoxTool(Box.of(x, (outer, inner - end), z), ('Dente del pettine', board.name)))
            board.cut(BoxTool(Box.of((x[0] - c, x[1] + c), (outer + end, inner - end), (z[0] - c, z[1] + c)), ('Incavo del pettine', side.name)))


class DovetailCorner(FingerCorner):
    id, label, hint = 'dovetail', 'Coda di rondine', 'Code svasate che non si sfilano tirando il cassetto: la più bella e resistente.'
    ANGLE = 10

    def make(self, side, board, end):
        outer, inner = self.reach(board, end)
        c, x = self.s.clearance, (side.box.lo[0], side.box.hi[0])
        slope = tan(radians(self.ANGLE))

        def tail(z, grow, y_out, y_in):
            def half(y):           # narrow at the root (inner face), wide at the tip
                return (z[1] - z[0]) / 2 + (abs(y - inner) if (y - inner) * end > 0 else -abs(y - inner)) * slope + grow
            mid = (z[0] + z[1]) / 2
            return ((y_out, mid - half(y_out)), (y_in, mid - half(y_in)), (y_in, mid + half(y_in)), (y_out, mid + half(y_out)))

        for z in self.slots(side.box.lo[2], side.box.hi[2]):
            if (z[1] - z[0]) <= 2.5 * abs(outer - inner) * slope:
                raise ValueError('Code di rondine troppo strette: aumenta la larghezza delle dita o riduci lo spessore del frontale')
            side.adds.append(PrismX(*x, tail(z, 0, outer, inner - end), ('Coda di rondine', board.name)))
            board.cut(PrismX(x[0] - c, x[1] + c, tail(z, c, outer + end, inner - end), ('Incavo per coda di rondine', side.name)))


DRAWER_JOINTS = {j.id: j for j in (FingerCorner, DovetailCorner, RabbetCorner, ButtCorner)}
