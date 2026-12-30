"""Plastic tub on wooden guides that slides out of one side: hanging by its rim, or on runners screwed to the floor (small bowls)."""
from .frame import Face, Frame
from .geometry import Box, BoxTool, Motion, Piece

SIDE = {'front': 'davanti', 'back': 'dietro', 'left': 'a sinistra', 'right': 'a destra'}


class TubFitter:
    """Sizes are decided before the sides are built: a door may have to fold flat to let the tub pass."""
    GUIDE, RIM, REACH = 18., 3., 150.
    FENCE, UNDER = 15., 14.                # floor runners: thickness and height of the edge, support under the tub

    def __init__(self, frame: Frame, panels, settings, amount):
        self.f, self.panels, self.s, self.amount = frame, panels, settings, amount
        self.along = 0 if settings.pull in ('left', 'right') else 1
        self.size = (frame.W, frame.D)
        self._check_side()
        self._place()

    def _fail(self, text):
        raise ValueError(f'{self.f.title}: {text}')

    def _check_side(self):
        s, side = self.s, getattr(self.panels.sides, self.s.pull)
        if side.fill not in ('open', 'door', 'double_door'):
            self._fail(f'per estrarre la vaschetta {SIDE[s.pull]} quel lato deve essere aperto o avere un’anta a battente.')
        if side.band == 'below' or (s.pull == 'front' and self.panels.lip):
            self._fail(f'la vaschetta non esce {SIDE[s.pull]}: togli il frontalino o la fascia bassa.')
        self.door = side.fill != 'open'
        self.mouth = self.panels.openings(s.pull)[0].v

    def _place(self):
        f, s, a, b = self.f, self.s, self.along, 1 - self.along
        asked = (s.width, s.depth)
        reach = self.panels.reach(s.pull) if self.door else 0.
        inner = self.size[b] - 2 * f.p
        # a leaf opened at a right angle still fills its own thickness of the passage
        swing = reach + getattr(self.panels.sides, s.pull).gap if self.door else 0.
        most, easy = inner - 2 * s.play, inner - 2 * s.play - 2 * swing
        across = asked[b] or easy
        near = reach + 2 if self.door else 0.
        room = self.size[a] - f.p - near
        length = asked[a] or room
        if across > most + .01 or length > room + .01:
            limits = (room, most) if a == 0 else (most, room)
            self._fail(f'la vaschetta non entra: al massimo {limits[0]:.0f} × {limits[1]:.0f} mm, bordo compreso.')
        if self.door and across > easy + .01:
            self.panels.flat = s.pull
            f.out.note(f'{f.title}: per estrarre la vaschetta l’anta va aperta del tutto (180°).')
        self.z = (f.z_open[0] + s.lift, f.z_open[0] + s.lift + s.height)
        if self.z[1] > self.mouth[1] - 2:
            self._fail(f'vaschetta troppo alta per l’apertura: al massimo {self.mouth[1] - 2 - self.z[0]:.0f} mm.')
        if min(across, length) - 2 * s.rim < 60:
            self._fail('vaschetta troppo piccola.')
        # centred when it stands between the posts, else against the far ones
        lo = (self.size[a] - length) / 2
        if lo < f.p:
            lo = f.p if s.pull in ('right', 'back') else self.size[a] - f.p - length
        spans = [None, None]
        spans[a], spans[b] = (lo, lo + length), ((self.size[b] - across) / 2, (self.size[b] + across) / 2)
        self.outer = Box.of(*spans, self.z)
        self.across, self.length = across, length

    def build(self):
        f, s = self.f, self.s
        before = [p for p in f.out.pieces if p.role != 'post']
        guides = self._floor_guides() if s.guides == 'floor' else [g for side in (('left', 'right') if self.along else ('front', 'back')) for g in self._guides(side)]
        body = self.outer.grown(-s.rim, -s.rim, 0)
        tub = Piece('Vaschetta estraibile', 'tub', body, 'device', bought=True, color='#c9d3d8',
                    snap=(('+Z', 'Fondo vaschetta', s.rim + s.wall, s.height - s.wall),))
        tub.adds.append(BoxTool(Box(( *self.outer.lo[:2], self.z[1] - self.RIM), self.outer.hi)))
        tub.cuts.append(BoxTool(Box(tuple(v + s.wall for v in body.lo), (body.hi[0] - s.wall, body.hi[1] - s.wall, self.z[1] + 1))))
        for new in (self.outer, *(g.box for g in guides)):
            hit = next((p.name for p in before if p.box.hits(new, .05)), None)
            if hit:
                self._fail(f'la vaschetta o le sue guide toccano «{hit}»: cambia altezza o misure.')
        f.out.add(tub)
        if self.amount:
            tub.motion = self._motion()
        f.out.buy('Vaschetta in plastica {:g} × {:g} × {:g} mm (bordo compreso)'.format(*(round(v, 1) for v in self.outer.size)))
        f.out.note(f'{f.title}: misura la vaschetta vera, bordo e sporgenza, prima di tagliare le guide. Oltre metà corsa va sorretta.')

    def _motion(self):
        """The tub follows the door: it moves only when the leaf is out of the way."""
        k = max(0., (self.amount - .95) / .05) if self.door else self.amount
        shift = [0., 0., 0.]
        shift[self.along] = (1 if self.s.pull in ('right', 'back') else -1) * .7 * k * self.length
        return Motion(shift=tuple(shift))

    def _floor_guides(self):
        """Two runners on the floor, as high as the lower rail, each with an edge that keeps the tub straight; a stop behind it."""
        f, s, a, b = self.f, self.s, self.along, 1 - self.along
        pane = next((q for q in f.out.pieces if q.role == 'panel' and q.snap and q.snap[0][:2] == ('+Z', 'Fondo')), None)
        if not pane:
            self._fail('per le guide sul fondo serve un pannello sotto.')
        floor, z = pane.box.hi[2], self.z[0]
        body = (self.outer.lo[b] + s.rim, self.outer.hi[b] - s.rim)
        ends = (f.p, self.size[a] - f.p)
        out, edges = [], []
        for name, at, sign in (('davanti' if a == 0 else 'sinistra', body[0], -1), ('dietro' if a == 0 else 'destra', body[1], 1)):
            near, far = at + sign * s.play, at + sign * (s.play + self.FENCE)
            if not f.p - .01 <= min(near, far) or not max(near, far) <= self.size[b] - f.p + .01:
                self._fail('non c’è posto per le guide sul fondo accanto alla vaschetta: scegli le guide sotto il bordo.')
            edges.append(near)
            for label, across, high in (('Pattino', (at - sign * self.UNDER, far), (floor, z)), ('Sponda', (near, far), (z, z + self.FENCE))):
                spans = [None, None]
                spans[a], spans[b] = ends, tuple(sorted(across))
                out.append(f.out.add(Piece(f'{label} vaschetta {name}', 'batten', Box.of(*spans, high), 'fir' if f.material.slotted else f.s.material)))
        back = s.pull in ('right', 'back')                  # the far end is the low one
        end = self.outer.lo[a] + s.rim - 1 if back else self.outer.hi[a] - s.rim + 1
        stop = (end - self.FENCE, end) if back else (end, end + self.FENCE)
        if stop[0] >= ends[0] and stop[1] <= ends[1]:
            spans = [None, None]
            spans[a], spans[b] = stop, tuple(edges)
            out.append(f.out.add(Piece('Fermo vaschetta', 'batten', Box.of(*spans, (z, z + self.FENCE)), out[0].material)))
        f.out.buy('Vite Ø3,5 × 30 mm', 10)
        return out

    def _guides(self, side):
        """A batten between the posts and, inside it, the runner that reaches under the rim."""
        f, s = self.f, self.s
        face, z = Face(side, f.W, f.D), (self.z[1] - self.RIM - self.GUIDE, self.z[1] - self.RIM)
        start, p = f.inner_strip(side, self.panels.reach(side))
        edge = (self.size[1 - self.along] - self.across) / 2 + s.rim - s.play / 2
        if edge - p > self.REACH:
            self._fail(f'vaschetta troppo stretta per questo vano: le guide sporgerebbero di {edge - p:.0f} mm (massimo {self.REACH:.0f}). Scegli le guide appoggiate sul fondo.')
        u = (p, face.length - p)
        where = {'front': 'davanti', 'back': 'dietro', 'left': 'sinistra', 'right': 'destra'}[side]
        batten = f.batten(f'Listello guida vaschetta {where}', face.box(u, z, (start, p)))
        runner = f.out.add(Piece(f'Guida vaschetta {where}', 'batten', face.box(u, z, (p, edge)), batten.material))
        f.out.buy('Vite Ø3,5 × 30 mm', 4)
        return batten, runner
