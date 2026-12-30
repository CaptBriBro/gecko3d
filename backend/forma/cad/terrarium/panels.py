"""What closes the openings of a frame: fixed panes, hinged doors and sliding windows.

``FILLS`` is a registry: a new kind of window is one class.
"""
from copy import copy

from .frame import SIDE_LABEL, Face, Frame
from ...domain.terrarium import SideSettings
from .geometry import EPS, Box, BoxTool, Drill, Motion, Piece
from .joints import FRAME_JOINTS, Meeting, ScrewJoint
from .materials import BOUGHT, PANEL_MATERIALS, PANEL_THICKNESS

DOOR_ANGLE = 100.          # degrees of a fully open leaf
FLAT_ANGLE = 180.          # leaf folded flat on the outside, to clear the whole opening
HINGE_R = 4.


class Opening:
    """Clear rectangle of a vertical side, in the coordinates of its ``Face``."""

    def __init__(self, frame: Frame, side, lip=0.):
        self.frame, self.face = frame, Face(side, frame.W, frame.D)
        z0, z1 = frame.z_open
        self.u, self.v = (frame.p, self.face.length - frame.p), (z0 + lip, z1)
        self.tag, self.angle = '', DOOR_ANGLE

    def part(self, v, tag=''):
        """The same side between two other heights."""
        o = copy(self)
        o.v, o.tag = v, tag
        return o

    @property
    def width(self):
        return self.u[1] - self.u[0]

    @property
    def height(self):
        return self.v[1] - self.v[0]


def pane_thickness(settings, material):
    return settings.thickness or PANEL_THICKNESS[material]


def horizontal_bays(frame, side):
    """Clear X ranges of a floor or top; the top is divided by the support beams."""
    edge, bays = frame.p, []
    for x0, x1 in sorted(frame.beams) if side == 'top' else ():
        bays.append((edge, x0))
        edge = x1
    return [*bays, (edge, frame.W - frame.p)]


def perforate(piece):
    """Coarse openings that make a mesh readable in 3D (the real one is bought by the metre)."""
    size = piece.box.size
    n = min(range(3), key=lambda i: size[i])
    a, b = (i for i in range(3) if i != n)
    na, nb = (max(1, min(10, int((size[i] - 20) / 40))) for i in (a, b))
    for i in range(na):
        for j in range(nb):
            spans = [None] * 3
            spans[n] = (piece.box.lo[n] - 1, piece.box.hi[n] + 1)
            for axis, k, count in ((a, i, na), (b, j, nb)):
                pitch = (size[axis] - 20) / count
                spans[axis] = (piece.box.lo[axis] + 10 + k * pitch + 1.5, piece.box.lo[axis] + 10 + (k + 1) * pitch - 1.5)
            piece.cuts.append(BoxTool(Box.of(*spans), ('profile',)))


class FillMaker:
    id = ''
    label = ''
    hint = ''
    horizontal = False
    fields: tuple = ()

    def build(self, opening: Opening, s, amount: float):
        raise NotImplementedError

    def reach(self, frame, s):
        """Depth taken from the outer face: inner parts (battens, bars, dividers) start behind it."""
        return frame.p / 2


WALL_LABEL = {'front': 'anteriore', 'back': 'posteriore', 'left': 'sinistra', 'right': 'destra'}


class OpenFill(FillMaker):
    id, label, hint, horizontal = 'open', 'Aperto', 'Nessun pannello: passaggio libero', True

    def build(self, opening, s, amount):
        pass


class FixedFill(FillMaker):
    """Captive panel in a groove, with optional holes."""
    horizontal = True

    def __init__(self, mid, label, hint):
        self.id, self.label, self.hint = mid, label, hint
        self.fields = ('thickness', 'holes')

    def build(self, opening, s, amount):
        frame, face, out = opening.frame, opening.face, opening.frame.out
        t = self.checked_thickness(frame, s)
        g, mid = frame.groove - frame.s.panel_clearance, frame.p / 2
        box = face.box((opening.u[0] - g, opening.u[1] + g), (opening.v[0] - g, opening.v[1] + g), (mid - t / 2, mid + t / 2))
        pane = out.add(self.piece(f'{SIDE_LABEL[face.side]}{opening.tag}', box))
        inward = {'front': '+Y', 'back': '-Y', 'left': '+X', 'right': '-X'}[face.side]
        pane.snap = ((inward, f'Parete {WALL_LABEL[face.side]}{opening.tag}', g),)
        frame.groove_for(pane, 1 - face.axis)
        cu, cv = sum(opening.u) / 2, sum(opening.v) / 2
        for h in s.holes:
            self._hole(pane, h, opening.width, opening.height,
                       lambda u, v, d: face.drill(cu + u, cv + v, 0, frame.p, d),
                       lambda u, v: face.box((cu + u[0], cu + u[1]), (cv + v[0], cv + v[1]), (0, frame.p)))
        self._supplier_note(out, s)
        return pane

    def build_horizontal(self, frame: Frame, side, s):
        """Floor or top; the top is divided by the support beams."""
        t, out = self.checked_thickness(frame, s), frame.out
        g = frame.groove - frame.s.panel_clearance
        z = frame.rh / 2 if side == 'bottom' else frame.H - frame.rh / 2
        bays = horizontal_bays(frame, side)
        cx, cy = frame.W / 2, frame.D / 2
        # a ring (stand or lid) has no room inside: its panel is a plain top
        under, over = ('Soffitto', 'Sopra il tetto') if frame.bottom_rails else ('Sotto', 'Sopra')
        clear = [(a, b) for a, b in bays if b - a > 5]
        for i, (a, b) in enumerate(clear):
            suffix = f' {i + 1}' if len(clear) > 1 else ''
            pane = out.add(self.piece(SIDE_LABEL[side] + suffix, Box.of((a - g, b + g), (frame.p - g, frame.D - frame.p + g), (z - t / 2, z + t / 2))))
            pane.snap = ((('+Z', 'Fondo', g),) if side == 'bottom' else
                         (('-Z', f'{under}{suffix}', g), ('+Z', f'{over}{suffix}', g)))
            frame.groove_for(pane, 2)
            for h in s.holes:
                self._hole(pane, h, frame.W - 2 * frame.p, frame.D - 2 * frame.p,
                           lambda u, v, d: Drill(2, (cx + u, cy + v, z - t), 2 * t, d),
                           lambda u, v: Box.of((cx + u[0], cx + u[1]), (cy + v[0], cy + v[1]), (z - t, z + t)))
        self._supplier_note(out, s)

    def reach(self, frame, s):
        return frame.p / 2 + pane_thickness(s, self.id) / 2

    def checked_thickness(self, frame, s):
        t = pane_thickness(s, self.id)
        if t > frame.p / 2 - 4:
            raise ValueError(f'{frame.title}: pannello da {t:g} mm troppo spesso per montanti da {frame.p:g} mm.')
        return t

    def piece(self, where, box):
        name = {'glass': 'Vetro fisso', 'acrylic': 'Plexiglas fisso', 'wood': 'Pannello', 'mesh': 'Rete'}[self.id]
        piece = Piece(f'{name} {where}', 'panel', box, self.id, bought=self.id in BOUGHT)
        if self.id == 'mesh':
            perforate(piece)
        return piece

    @staticmethod
    def _hole(pane, h, width, height, drill, rect):
        w, v = h.width, h.width if h.shape == 'round' else h.height
        if abs(h.x) + w / 2 > width / 2 - 3 or abs(h.y) + v / 2 > height / 2 - 3:
            raise ValueError(f'{pane.name}: il foro in ({h.x:g}, {h.y:g}) esce dal pannello ({width:g} × {height:g} mm visibili).')
        pane.cut(drill(h.x, h.y, h.width) if h.shape == 'round'
                 else BoxTool(rect((h.x - w / 2, h.x + w / 2), (h.y - v / 2, h.y + v / 2))))

    def _supplier_note(self, out, s):
        if self.id == 'glass' and s.holes:
            out.note('I fori nel vetro vanno chiesti al vetraio prima della tempra; con il plexiglas si fanno in casa.')


class DoorFill(FillMaker):
    fields = ('pane', 'thickness', 'framed', 'leaf_width', 'gap', 'leaf_panel', 'fittings')

    def __init__(self, leaves):
        self.leaves = leaves
        self.id = 'door' if leaves == 1 else 'double_door'
        self.label = 'Anta singola' if leaves == 1 else 'Anta doppia'
        self.hint = 'Una finestra a battente' if leaves == 1 else 'Due ante che si aprono dal centro'
        if leaves == 1:
            self.fields = (*self.fields, 'hinge')

    def build(self, opening, s, amount):
        width = (opening.width - s.gap * (self.leaves + 1)) / self.leaves
        for i in range(self.leaves):
            u0 = opening.u[0] + s.gap + i * (width + s.gap)
            left = s.hinge == 'left' if self.leaves == 1 else i == 0
            name = 'Anta' if self.leaves == 1 else 'Anta sinistra' if i == 0 else 'Anta destra'
            self._leaf(opening, s, (u0, u0 + width), left, name, amount)

    @staticmethod
    def leaf_depth(frame, t):
        return max(t + 8, min(18., .6 * frame.p))

    def reach(self, frame, s):
        t = pane_thickness(s, s.pane)
        return self.leaf_depth(frame, t) if s.framed else t

    def _leaf(self, opening, s, u, hinge_left, name, amount):
        frame, face, out = opening.frame, opening.face, opening.frame.out
        v = (opening.v[0] + s.gap, opening.v[1] - s.gap)
        t = pane_thickness(s, s.pane)
        edge = u[0] if hinge_left else u[1]
        # a leaf folded flat turns about the knuckle of its hinge, clear of the frame
        out_by = 2 * HINGE_R + 1 if opening.angle > 170 else 0
        motion = Motion(pivot=face.pivot(edge, -out_by), yaw=opening.angle * amount * face.open_sign(hinge_left))
        if s.pane == 'mesh' and not s.framed:
            raise ValueError(f'{frame.title}: un’anta in rete ha bisogno del suo telaio.')
        first = len(out.pieces)
        if s.framed:
            self._framed(opening, s, u, v, t, name)
        else:
            if min(u[1] - u[0], v[1] - v[0]) < 40:
                raise ValueError(f'{frame.title}: ante troppo piccole.')
            out.add(Piece(f'{name} · lastra {face.side}', 'pane', face.box(u, v, (0, t)), s.pane, bought=s.pane in BOUGHT))
        grip = out.pieces[-1] if not s.framed else next(p for p in out.pieces[first:] if p.role == ('stile_r' if hinge_left else 'stile_l'))
        off = s.leaf_width / 2 if s.framed else 25
        at = u[1] - off if hinge_left else u[0] + off
        grip.cut(face.drill(at, sum(v) / 2, -1, frame.p, 5, 'Foro per il pomello'))
        hinges = 2 if v[1] - v[0] < 700 else 3
        if s.fittings:
            self._fittings(opening, name, edge, at, v, hinges, s.gap, -1 if hinge_left else 1)
        for piece in out.pieces[first:]:
            if piece.role != 'hinge':
                piece.motion = motion
        out.buy('Cerniera' if s.framed else 'Cerniera per vetro senza telaio', hinges)
        out.buy('Pomello Ø5 con vite')
        out.buy('Calamita di chiusura')

    @staticmethod
    def _fittings(opening, name, edge, grip, v, hinges, gap, away):
        """Knuckles beside the leaf and the knob on it: bought, shown so that the opening side is clear."""
        face, out = opening.face, opening.frame.out
        where, r = SIDE_LABEL[face.side], HINGE_R
        u = edge + away * (gap + r + 1)
        long = min(50., (v[1] - v[0]) / 4)
        for i in range(hinges):
            z = v[0] + (v[1] - v[0]) * (.14 + .72 * i / (hinges - 1))
            out.add(Piece(f'{name} {where} · cerniera {i + 1}', 'hinge', face.box((u - r, u + r), (z - long / 2, z + long / 2), (-2 * r, 0)),
                          'device', bought=True, round_axis=2, color='#aab2b8'))
        z = sum(v) / 2
        out.add(Piece(f'{name} {where} · pomello', 'knob', face.box((grip - 9, grip + 9), (z - 9, z + 9), (-18, 0)),
                      'device', bought=True, round_axis=1 - face.axis, color='#8d979e'))

    def _framed(self, opening, s, u, v, t, name):
        frame, face, out = opening.frame, opening.face, opening.frame.out
        w, depth = s.leaf_width, self.leaf_depth(frame, t)
        if depth > frame.p:
            raise ValueError(f'{frame.title}: lastra da {t:g} mm troppo spessa per un’anta in montanti da {frame.p:g} mm.')
        if u[1] - u[0] < 2 * w + 20 or v[1] - v[0] < 2 * w + 20:
            raise ValueError(f'{frame.title}: ante troppo strette per un telaio da {w:g} mm. Usa l’anta singola, ante senza telaio o allarga il modulo.')
        groove = min(6., .4 * w)
        material = 'fir' if frame.material.slotted else frame.s.material
        where = SIDE_LABEL[face.side]

        def member(label, role, uu, vv):
            return out.add(Piece(f'{name} {where} · {label}', role, face.box(uu, vv, (0, depth)), material))

        stiles = member('montante sx', 'stile_l', (u[0], u[0] + w), v), member('montante dx', 'stile_r', (u[1] - w, u[1]), v)
        joint = frame.joint if frame.s.joint.kind != 'bracket' else ScrewJoint(frame.s.joint)
        if isinstance(joint, FRAME_JOINTS['mortise_tenon']):       # the lengths set for the big frame do not fit a leaf
            joint = type(joint)(frame.s.joint.model_copy(update=dict(tenon_length=0, tenon_thickness=0)))
        rails = [('traverso basso', (v[0], v[0] + w), (v[0] + 2, v[0] + w - groove - 1)),
                 ('traverso alto', (v[1] - w, v[1]), (v[1] - w + groove + 1, v[1] - 2))]
        fields = [((v[0] + w, v[1] - w), s.pane, t)]                # clear heights of the panes, their material and thickness
        if s.leaf_panel != 'none':
            mid = max(w, 2 * groove + 13)
            low = s.leaf_panel_height or (v[1] - v[0] - 2 * w) / 3
            split = v[0] + w + low
            if low < 20 or split + mid > v[1] - w - 20:
                raise ValueError(f'{frame.title}: pannello basso dell’anta alto {low:g} mm non possibile (da 20 a {v[1] - v[0] - 2 * w - mid - 20:.0f} mm).')
            rails.append(('traverso medio', (split, split + mid), (split + groove + 1, split + mid - groove - 1)))
            fields = [((split + mid, v[1] - w), s.pane, t), ((v[0] + w, split), s.leaf_panel, min(PANEL_THICKNESS[s.leaf_panel], depth - 8))]
        for label, vv, zone in rails:
            rail = member(label, 'leaf_rail', (u[0] + w, u[1] - w), vv)
            for stile in stiles:
                sign = 1 if stile.box.center[face.axis] > rail.box.center[face.axis] else -1
                joint.make(Meeting(rail, stile, face.axis, sign, zone, outer=face.outer), out)
        g, c = groove - frame.s.panel_clearance, frame.s.panel_clearance
        grow = [c, c, c]
        grow[1 - face.axis] = min(c, .3)
        leaf = [p for p in out.pieces if p.role in ('stile_l', 'stile_r', 'leaf_rail')]
        for i, (vv, mat, thick) in enumerate(fields):
            pane = face.box((u[0] + w - g, u[1] - w + g), (vv[0] - g, vv[1] + g), (depth / 2 - thick / 2, depth / 2 + thick / 2))
            made = out.add(Piece(f'{name} {where} · {PANEL_MATERIALS[mat].label.lower()}' + (' basso' if i else ''), 'pane', pane, mat, bought=mat in BOUGHT))
            for piece in leaf:
                piece.cut(BoxTool(pane.grown(*grow), ('Scanalatura', made.name)))
            if mat == 'mesh':
                perforate(made)


class SlidingFill(FillMaker):
    """Two overlapping panes in double-groove tracks; the deeper top track lets them lift out."""
    id, label, hint = 'sliding', 'Scorrevole', 'Due lastre che scorrono una davanti all’altra'
    fields = ('pane', 'thickness')
    WALL, PLAY = 3., .6
    BOTTOM, TOP = 10., 18.
    OVERLAP = 30.

    def track_width(self, s):
        return 2 * (pane_thickness(s, s.pane) + 2 * self.PLAY) + 3 * self.WALL

    def reach(self, frame, s):
        return (frame.p + self.track_width(s)) / 2

    def build(self, opening, s, amount):
        frame, face, out = opening.frame, opening.face, opening.frame.out
        t = pane_thickness(s, s.pane)
        if s.pane == 'mesh':
            raise ValueError(f'{frame.title}: le ante scorrevoli possono essere di vetro, plexiglas o legno. Per la rete usa un’anta a battente.')
        slot = t + 2 * self.PLAY
        width = self.track_width(s)
        if width > frame.p:
            raise ValueError(f'{frame.title}: i binari per due lastre da {t:g} mm sono larghi {width:g} mm, più del montante ({frame.p:g} mm).')
        if opening.width < 160 or opening.height < 80:
            raise ValueError(f'{frame.title}: apertura troppo piccola per ante scorrevoli (minimo 160 × 80 mm).')
        n0 = (frame.p - width) / 2
        lower, upper = 5., 12.             # groove depths
        v0, v1 = opening.v
        track_material = 'fir' if frame.material.slotted else frame.s.material
        where = SIDE_LABEL[face.side]
        tracks = [out.add(Piece(f'Binario {label} {where}', 'track', face.box(opening.u, v, (n0, n0 + width)), track_material))
                  for label, v in (('basso', (v0, v0 + self.BOTTOM)), ('alto', (v1 - self.TOP, v1)))]
        pane_w = (opening.width + self.OVERLAP) / 2 - 1
        z0, z1 = v0 + self.BOTTOM - lower, v1 - self.TOP + upper - lower - 1.5
        for i, side_label in enumerate(('esterna', 'interna')):
            a = n0 + self.WALL + i * (slot + self.WALL)
            for track, v in zip(tracks, ((z0, z0 + lower + 1), (v1 - self.TOP - 1, v1 - self.TOP + upper))):
                track.cuts.append(BoxTool(face.box((opening.u[0] - 1, opening.u[1] + 1), v, (a, a + slot)), ('Binario',)))
            u0 = opening.u[0] + 1 if i == 0 else opening.u[1] - 1 - pane_w
            pane = out.add(Piece(f'Lastra scorrevole {side_label} {where}', 'pane',
                                 face.box((u0, u0 + pane_w), (z0 + .3, z1), (a + self.PLAY, a + self.PLAY + t)), s.pane, bought=s.pane in BOUGHT))
            grip = u0 + 25 if i == 0 else u0 + pane_w - 25
            pane.cut(face.drill(grip, (z0 + z1) / 2, 0, frame.p, 20, 'Foro per il dito'))
            if i == 0 and amount:
                shift = [0., 0., 0.]
                shift[face.axis] = (face.along(1) - face.along(0)) * amount * (opening.width - pane_w - 2)
                pane.motion = Motion(shift=tuple(shift))
        out.note('Lastre scorrevoli: si tolgono alzandole nel binario alto, che ha la gola più profonda.')


class SlatFill(FillMaker):
    """Boards with gaps, mortised at both ends: floors that let air and water through."""
    id, label, hint, horizontal = 'slats', 'Doghe', 'Listelli distanziati: lasciano passare aria e acqua', True
    fields = ('thickness', 'slats')

    def _thickness(self, frame, s):
        t, most = s.thickness or min(10., frame.p / 2 - 4), frame.p / 2 - 4
        if t > most or t < 3:
            raise ValueError(f'{frame.title}: doghe da {t:g} mm non adatte a montanti da {frame.p:g} mm.')
        return t

    def reach(self, frame, s):
        return frame.p / 2 + self._thickness(frame, s) / 2

    @staticmethod
    def rows(a, b, s):
        """Boards of equal width spread between ``a`` and ``b``; the gap is rounded so that they fill it."""
        n = int((b - a - s.slat_gap) / (s.slat_width + s.slat_gap) + EPS)
        gap = (b - a - n * s.slat_width) / (n + 1)
        return [(a + gap + i * (s.slat_width + gap), a + (i + 1) * (s.slat_width + gap)) for i in range(n)]

    def _boards(self, frame, name, spans, box, normal, s):
        rows = [r for a, b in spans for r in self.rows(a, b, s)]
        if not rows:
            raise ValueError(f'{frame.title}: doghe da {s.slat_width:g} mm troppo larghe per questo lato.')
        for i, r in enumerate(rows, 1):
            frame.groove_for(frame.out.add(Piece(f'Doga {name} {i}', 'slat', box(r), 'wood')), normal)

    def build(self, opening, s, amount):
        frame, face = opening.frame, opening.face
        t, g = self._thickness(frame, s), frame.groove - frame.s.panel_clearance
        n, v = (frame.p / 2 - t / 2, frame.p / 2 + t / 2), (opening.v[0] - g, opening.v[1] + g)
        self._boards(frame, SIDE_LABEL[face.side], [opening.u], lambda r: face.box(r, v, n), 1 - face.axis, s)

    def build_horizontal(self, frame, side, s):
        t, g = self._thickness(frame, s), frame.groove - frame.s.panel_clearance
        z = frame.rh / 2 if side == 'bottom' else frame.H - frame.rh / 2
        y = (frame.p - g, frame.D - frame.p + g)
        self._boards(frame, SIDE_LABEL[side], horizontal_bays(frame, side), lambda r: Box.of(r, y, (z - t / 2, z + t / 2)), 2, s)


FILLS = {f.id: f for f in (
    FixedFill('glass', 'Vetro fisso', 'Finestra non apribile, incastrata nel telaio'),
    FixedFill('acrylic', 'Plexiglas fisso', 'Non apribile, leggero e facile da forare'),
    DoorFill(1), DoorFill(2), SlidingFill(),
    FixedFill('wood', 'Pannello di legno', 'Parete cieca, si può forare per cavi e tubi'),
    FixedFill('mesh', 'Rete', 'Aerazione e luce, a prova di fuga'),
    SlatFill(),
    OpenFill(),
)}


class SidePanels:
    """Closes every side of a framed module."""

    def __init__(self, frame, sides, opening=0., lip=0., bands=False):
        self.frame, self.sides, self.amount, self.lip = frame, sides, opening, lip
        self.bands = bands             # whether the inside of the module can live with a divided side
        self.flat = None               # side whose doors must fold flat to clear the whole opening

    def build(self, skip=()):
        for side in ('back', 'left', 'right', 'front'):
            if side not in skip:
                s = getattr(self.sides, side)
                main, band = self.openings(side)
                if band is not None:
                    self.frame.transom(side, (band.v[1], main.v[0]) if s.band == 'below' else (main.v[1], band.v[0]))
                    if s.band_fill != 'open':
                        FILLS[s.band_fill].build(band, SideSettings(fill=s.band_fill), 0)
                main.angle = FLAT_ANGLE if side == self.flat else DOOR_ANGLE
                FILLS[s.fill].build(main, s, self.amount)
        self.horizontal('bottom')
        self.horizontal('top')

    def openings(self, side):
        """Opening of the main closure and of the fixed strip beside it (None without one)."""
        s, f = getattr(self.sides, side), self.frame
        whole = Opening(f, side, self.lip if side == 'front' else 0.)
        if s.band == 'none':
            return whole, None
        if not self.bands:
            raise ValueError(f'{f.title}: la fascia fissa è disponibile solo nel vano terrario.')
        (v0, v1), t = whole.v, f.transom_height()
        if whole.height - t - s.band_height < 60:
            raise ValueError(f'{f.title}: fascia da {s.band_height:g} mm troppo alta, il massimo qui è {max(0, whole.height - t - 60):.0f} mm.')
        if s.band == 'below':
            cut = v0 + s.band_height
            return whole.part((cut + t, v1)), whole.part((v0, cut), ' (fascia)')
        cut = v1 - s.band_height
        return whole.part((v0, cut - t)), whole.part((cut, v1), ' (fascia)')

    def horizontal(self, side):
        s, frame = getattr(self.sides, side), self.frame
        ring = frame.top_rails if side == 'top' else frame.bottom_rails
        if s.fill != 'open' and ring:
            FILLS[s.fill].build_horizontal(frame, side, s)

    def reach(self, side):
        """Depth taken by what closes a side, from its outer face."""
        s = getattr(self.sides, side)
        own = FILLS[s.fill].reach(self.frame, s)
        return own if s.band == 'none' else max(own, FILLS[s.band_fill].reach(self.frame, SideSettings(fill=s.band_fill)))
