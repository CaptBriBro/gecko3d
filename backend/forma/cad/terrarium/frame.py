"""The load-bearing frame of a module: posts, rails, beams and their joints."""
from .geometry import Assembly, Box, BoxTool, Drill, Piece
from .joints import FRAME_JOINTS, Meeting, ScrewJoint
from .materials import FRAME_MATERIALS

SIDE_LABEL = {'front': 'anteriore', 'back': 'posteriore', 'left': 'sinistro', 'right': 'destro', 'top': 'superiore', 'bottom': 'inferiore'}


class Face:
    """One vertical side as a drawing: ``u`` to the right seen from outside, ``v`` up, ``n`` inward."""

    def __init__(self, side, width, depth):
        self.side, self.width, self.depth = side, width, depth
        self.axis = 0 if side in ('front', 'back') else 1          # module axis u runs along
        self.length = width if self.axis == 0 else depth
        self.flip = side in ('back', 'left')                       # u runs against the module axis
        self.outer = -1 if side in ('front', 'left') else 1        # outward sign on the normal axis

    def along(self, u):
        return self.length - u if self.flip else u

    def across(self, n):
        return n if self.outer < 0 else (self.depth if self.axis == 0 else self.width) - n

    def box(self, u, v, n):
        spans = [None, None, v]
        spans[self.axis] = (self.along(u[0]), self.along(u[1]))
        spans[1 - self.axis] = (self.across(n[0]), self.across(n[1]))
        return Box.of(*spans)

    def drill(self, u, v, n0, n1, diameter, *mark):
        start = [0., 0., v]
        start[self.axis] = self.along(u)
        a, b = self.across(n0), self.across(n1)
        start[1 - self.axis] = min(a, b)
        return Drill(1 - self.axis, tuple(start), abs(b - a), diameter, mark)

    def pivot(self, u, n):
        """Plan position (x, y) of a hinge."""
        p = [0., 0.]
        p[self.axis], p[1 - self.axis] = self.along(u), self.across(n)
        return tuple(p)

    def open_sign(self, hinge_left):
        """Sign of the yaw that swings a leaf outward."""
        leaf = [0, 0]
        leaf[self.axis] = (1 if hinge_left else -1) * (-1 if self.flip else 1)
        out = [0, 0]
        out[1 - self.axis] = self.outer
        return leaf[0] * out[1] - leaf[1] * out[0]


class Frame:
    """Builds posts and rails and offers the openings the other parts are fitted into."""

    SLOT = .3                      # depth of an aluminium slot, share of the section
    STRIP = 6.                     # smallest useful width of an inner strip

    def __init__(self, module, settings, out: Assembly, rails=('bottom', 'top')):
        self.m, self.s, self.out, self.rails = module, settings, out, rails
        self.W, self.D, self.H = module.width, module.depth, module.height
        self.material = FRAME_MATERIALS[settings.material]
        if settings.joint.kind not in self.material.joints:
            allowed = ', '.join(FRAME_JOINTS[j].label.lower() for j in self.material.joints)
            raise ValueError(f'{self.material.label}: giunto «{FRAME_JOINTS[settings.joint.kind].label}» non adatto. Usa: {allowed}.')
        self.p = settings.post
        ring = module.height if len(rails) == 1 and rails[0] == 'ring' else None
        self.rh = ring or (self.p if self.material.slotted else settings.rail_height)
        # an extrusion holds the panel in its own slot: a deeper groove would cut the profile in two
        self.groove = min(settings.groove, (self.SLOT if self.material.slotted else .35) * self.p)
        self.joint = FRAME_JOINTS[settings.joint.kind](settings.joint)
        if min(self.W, self.D) - 2 * self.p < 40:
            raise ValueError(f'{self.title}: tra i montanti da {self.p:g} mm restano meno di 40 mm. Allarga il modulo o riduci la sezione.')
        if ring is None and self.H - self.rh * len(rails) < 30:
            raise ValueError(f'{self.title}: altezza {self.H:g} mm troppo bassa per traversi da {self.rh:g} mm.')
        self.posts, self.beams, self.transoms = {}, [], {}
        self.top_rails, self.bottom_rails = {}, {}

    @property
    def title(self):
        return self.m.label or self.m.kind

    @property
    def z_open(self):
        """Clear heights between bottom and top rails."""
        return (self.rh if self.bottom_rails else 0., self.H - (self.rh if self.top_rails else 0.))

    # -- building --------------------------------------------------------
    def build(self, beams=()):
        W, D, H, p = self.W, self.D, self.H, self.p
        for name, x, y in (('anteriore sinistro', 0, 0), ('anteriore destro', W - p, 0),
                           ('posteriore sinistro', 0, D - p), ('posteriore destro', W - p, D - p)):
            self.posts[name] = self.member(f'Montante {name}', 'post', Box.of((x, x + p), (y, y + p), (0, H)))
        for level in self.rails:
            z = {'bottom': (0, self.rh), 'top': (H - self.rh, H), 'ring': (0, H)}[level]
            zone = self._zone(level, z)
            ring = {side: self._rail(side, level, z, zone) for side in ('front', 'back', 'left', 'right')}
            if level != 'top':
                self.bottom_rails = ring
            if level != 'bottom':
                self.top_rails = ring
        if self.rails == ('ring',):
            self.bottom_rails = {}
        for x0, x1 in beams:
            self._beam(x0, x1)
        return self

    def member(self, name, role, box, material=None):
        piece = self.out.add(Piece(name, role, box, material or self.s.material))
        if self.material.slotted and role in ('post', 'rail', 'beam'):
            self._slots(piece)
        return piece

    def _zone(self, level, z):
        keep = self.groove + 2
        return (z[0] + 3, z[1] - 3) if level == 'ring' else (z[0] + 3, z[1] - keep) if level == 'bottom' else (z[0] + keep, z[1] - 3)

    def _rail(self, side, level, z, zone):
        face, p = Face(side, self.W, self.D), self.p
        name = f'Traverso {SIDE_LABEL[side]}' + ('' if level == 'ring' else ' basso' if level == 'bottom' else ' alto')
        rail = self.member(name, 'rail', face.box((p, face.length - p), z, (0, p)))
        self.join(rail, zone, lane=face.axis, lanes=2, outer=face.outer)
        return rail

    def transom_height(self):
        """Room for two staggered joints between the grooves of the panels above and below."""
        return self.rh if self.material.slotted else max(self.rh, 2 * (self.groove + 2) + 14)

    def transom(self, side, z):
        """Rail that divides a side in two openings, one above the other."""
        keep = self.groove + 2
        rail = self._side_rail(side, 'divisorio', z, (z[0] + keep, z[1] - keep))
        self.transoms[side] = z
        return rail

    def _side_rail(self, side, label, z, zone):
        face, p = Face(side, self.W, self.D), self.p
        rail = self.member(f'Traverso {SIDE_LABEL[side]} {label}', 'rail', face.box((p, face.length - p), z, (0, p)))
        self.join(rail, zone, lane=face.axis, lanes=2, outer=face.outer)
        return rail

    def low_shelf(self, height, board=12.):
        """Shelf between the legs of a stand: four rails and a board notched around the posts."""
        rail = max(25., min(self.rh, 40.))
        z = (height - board - rail, height - board)
        if z[0] < 5 or height > self.z_open[1] - 40:
            raise ValueError(f'{self.title}: ripiano basso a {height:g} mm non possibile (da {board + rail + 5:.0f} a {self.z_open[1] - 40:.0f} mm, oppure 0 per toglierlo).')
        for side in ('front', 'back', 'left', 'right'):
            self._side_rail(side, 'ripiano', z, (z[0] + 3, z[1] - 3))
        shelf = self.out.add(Piece('Ripiano basso', 'shelf', Box.of((0, self.W), (0, self.D), (height - board, height)), 'wood',
                                   snap=(('+Z', 'Ripiano basso', self.p + 1),)))
        for post in self.posts.values():
            shelf.cut(BoxTool(post.box.grown(1, 1, 0), ('Scasso d’angolo', post.name)))
        return shelf

    def _beam(self, x0, x1):
        """Cross beam (front to back) in the top ring: carries the sides of a smaller module above."""
        z = (self.H - self.rh, self.H)
        beam = self.member(f'Traversa di sostegno {len(self.beams) + 1}', 'beam', Box.of((x0, x1), (self.p, self.D - self.p), z))
        zone = (z[0] + 3, z[1] - 3)
        for sign, host in ((-1, self.top_rails['front']), (1, self.top_rails['back'])):
            self.joint.make(Meeting(beam, host, 1, sign, zone, corner=False), self.out)
        self.beams.append((x0, x1))

    def join(self, rail, zone, lane=0, lanes=1, outer=-1, maker=None):
        """Fix both ends of a rail into the posts it touches."""
        axis = 0 if rail.box.size[0] >= rail.box.size[1] else 1
        for sign in (-1, 1):
            face = rail.box.hi[axis] if sign > 0 else rail.box.lo[axis]
            host = next((p for p in self.posts.values()
                         if abs((p.box.lo if sign > 0 else p.box.hi)[axis] - face) < .01
                         and p.box.lo[1 - axis] < rail.box.center[1 - axis] < p.box.hi[1 - axis]), None)
            if host is None:
                raise ValueError(f'{self.title}: montanti da {self.p:g} mm troppo sottili per fissare «{rail.name}». Aumenta la sezione dei montanti.')
            (maker or self.joint).make(Meeting(rail, host, axis, sign, zone, lane, lanes, outer), self.out)

    def batten(self, name, box):
        """Small strip screwed between two posts (shelf battens, drawer runners)."""
        piece = self.out.add(Piece(name, 'batten', box, 'fir' if self.material.slotted else self.s.material))
        if self.material.slotted:
            self.out.buy('Angolare metallico con viti', 2)
        else:
            joint = self.s.joint.model_copy(update=dict(screw_diameter=min(4, self.s.joint.screw_diameter), count=1))
            self.join(piece, (box.lo[2] + 1, box.hi[2] - 1), maker=ScrewJoint(joint))
        return piece

    def _slots(self, piece):
        """Native slots of an aluminium extrusion on its four long faces."""
        b, p = piece.box, self.p
        axis = max(range(3), key=lambda i: b.size[i])
        width, depth = .27 * p, self.SLOT * p
        for i in (i for i in range(3) if i != axis):
            j = 3 - axis - i
            for lo, hi in ((b.lo[i] - 1, b.lo[i] + depth), (b.hi[i] - depth, b.hi[i] + 1)):
                spans = [None] * 3
                spans[axis] = (b.lo[axis] - 1, b.hi[axis] + 1)
                spans[i], spans[j] = (lo, hi), (b.center[j] - width / 2, b.center[j] + width / 2)
                piece.cuts.append(BoxTool(Box.of(*spans), ('profile',)))

    # -- fitting ---------------------------------------------------------
    def groove_for(self, pane, normal):
        """Cut the groove of a captive panel in every member it reaches."""
        c = self.s.panel_clearance
        grow = [c, c, c]
        grow[normal] = min(c, .3)
        tool = BoxTool(pane.box.grown(*grow), ('Scanalatura', pane.name))
        for piece in self.out.pieces:
            if piece is not pane and piece.role in ('post', 'rail', 'beam', 'lip'):
                piece.cut(tool)

    def has_strip(self, reach):
        return self.p - reach - 1 >= self.STRIP

    def inner_strip(self, side, reach):
        """Free depth (from the outer face) between what closes a side and the inner face of the posts."""
        if not self.has_strip(reach):
            where = {'front': 'davanti', 'back': 'dietro', 'left': 'a sinistra', 'right': 'a destra'}[side]
            raise ValueError(f'{self.title}: la chiusura {where} non lascia spazio ai sostegni interni. '
                             'Usa montanti più grandi oppure un pannello fisso su quel lato.')
        return reach + 1, self.p
