"""Inside of a module: shelves on battens, drawers on wooden runners, electronics plate."""
from .frame import Face, Frame
from .geometry import Box, BoxTool, Drill, Motion, Piece
from .joints import DRAWER_JOINTS

FAN_PITCH = {40: 32., 60: 50., 80: 71.5, 92: 82.5, 120: 105.}     # screw spacing, nominal


class Shelves:
    BATTEN = 18.

    def __init__(self, frame: Frame, panels):
        self.frame, self.panels = frame, panels

    def build(self, shelves):
        placed = []
        for i, s in enumerate(shelves, 1):
            placed.append(self._shelf(i, s))
        for i, a in enumerate(placed):
            if any(a.box.hits(b.box) for b in placed[:i]):
                raise ValueError(f'{self.frame.title}: due piani interni si toccano, distanziali in altezza.')
        return placed

    def _shelf(self, i, s):
        f, p = self.frame, self.frame.p
        z0, z1 = f.z_open
        if s.height - s.thickness - self.BATTEN < z0 or s.height > z1 - 10:
            raise ValueError(f'{f.title}: piano {i} a {s.height:g} mm fuori dallo spazio interno '
                             f'({z0 + s.thickness + self.BATTEN:g}–{z1 - 10:g} mm).')
        inner_w, inner_d = f.W - 2 * p, f.D - 2 * p
        width, depth = min(s.width or inner_w, inner_w), min(s.depth or inner_d - 5, inner_d - 5)
        if min(width, depth) < 30:
            raise ValueError(f'{f.title}: piano {i} troppo piccolo.')
        full, left = width > inner_w - 1, s.side == 'left'
        under = (s.height - s.thickness - self.BATTEN, s.height - s.thickness)
        strips = {}
        for side in ('back', 'left', 'right'):
            if side != 'back' and not full and (side == 'left') != left:
                continue
            if not f.has_strip(self.panels.reach(side)):
                continue                       # no room beside a sliding track: the other sides carry the shelf
            if side in f.transoms and f.transoms[side][0] < s.height and under[0] < f.transoms[side][1]:
                continue                       # the rail of a divided side is in the way
            face = Face(side, f.W, f.D)
            n = f.inner_strip(side, self.panels.reach(side))
            strips[side] = f.batten(f'Listello piano {i} {side_name(side)}', face.box((p, face.length - p), under, n))
        if len(strips) < 2:
            raise ValueError(f'{f.title}: il piano {i} ha meno di due lati a cui appoggiarsi. '
                             'Usa montanti più grandi oppure un pannello fisso o un’anta al posto della finestra scorrevole.'
                             + (' Se il lato è diviso, sposta il piano sopra o sotto la fascia.' if f.transoms else ''))
        x0 = strips['left'].box.lo[0] if 'left' in strips else f.W - p - width
        x1 = strips['right'].box.hi[0] if 'right' in strips else p + width
        y1 = strips['back'].box.hi[1] if 'back' in strips else f.D - p
        shelf = f.out.add(Piece(f'Piano interno {i}', 'shelf', Box.of((x0, x1), (f.D - p - depth, y1), (s.height - s.thickness, s.height)), 'wood',
                                snap=(('+Z', f'Piano {i}', p - (x0 if 'left' in strips else p) + 1),)))
        for post in f.posts.values():
            shelf.cut(BoxTool(post.box.grown(1, 1, 0), ('Scasso d’angolo', post.name)))
        return shelf


def side_name(side):
    return {'back': 'dietro', 'left': 'sinistra', 'right': 'destra'}[side]


class Drawers:
    RUNNER_H, RUNNER_OUT = 14., 8.
    DIVIDER = 12.

    def __init__(self, frame: Frame, panels, settings, amount):
        self.frame, self.panels, self.s, self.amount = frame, panels, settings, amount
        self.joint = DRAWER_JOINTS[settings.joint](settings)

    def build(self):
        f, s = self.frame, self.s
        z0, z1 = f.z_open
        width = (f.W - 2 * f.p - (s.columns - 1) * self.DIVIDER) / s.columns
        height = (z1 - z0) / s.rows
        if width < 90 or height < 45:
            raise ValueError(f'{f.title}: cassetti troppo piccoli ({width:.0f} × {height:.0f} mm, minimo 90 × 45). '
                             'Riduci righe o colonne, oppure ingrandisci il modulo.')
        dividers = [self._divider(i, f.p + (i + 1) * width + i * self.DIVIDER) for i in range(s.columns - 1)]
        for c in range(s.columns):
            x0 = f.p + c * (width + self.DIVIDER)
            for r in range(s.rows):
                cell = (x0, x0 + width), (z0 + r * height, z0 + (r + 1) * height)
                name = f'{r * s.columns + c + 1}'
                self._runners(name, c, cell, dividers)
                self._drawer(name, *cell)

    def _divider(self, i, x):
        f = self.frame
        z0, z1 = f.z_open
        back = f.D - self.panels.reach('back') - 1
        g = f.groove - f.s.panel_clearance
        d = f.out.add(Piece(f'Divisorio cassetti {i + 1}', 'divider', Box.of((x, x + self.DIVIDER), (0, back), (z0 - g, z1)), 'wood'))
        f.groove_for(d, 0)
        return d

    def _runners(self, name, column, cell, dividers):
        f, (x0, x1), z = self.frame, cell[0], sum(cell[1]) / 2
        h = (z - self.RUNNER_H / 2, z + self.RUNNER_H / 2)
        for side, x in (('left', x0), ('right', x1)):
            label = f'Guida cassetto {name} {"sx" if side == "left" else "dx"}'
            out = self.RUNNER_OUT if side == 'left' else -self.RUNNER_OUT
            y = (f.p, f.D - f.p)
            if (side, column) in (('left', 0), ('right', self.s.columns - 1)):
                start, _ = f.inner_strip(side, self.panels.reach(side))
                f.batten(label, Box.of((start if side == 'left' else f.W - start, x + out), y, h))
            else:
                f.out.add(Piece(label, 'batten', Box.of((x, x + out), y, h), 'fir' if f.material.slotted else f.s.material))
                f.out.buy('Vite Ø3 × 16 mm', 3)

    def _drawer(self, name, xs, zs):
        f, s = self.frame, self.s
        first = len(f.out.pieces)
        x0, x1 = xs[0] + s.side_gap, xs[1] - s.side_gap
        z = (zs[0] + 1.5, zs[1] - 1.5)
        y0, y1 = 0., f.D - f.p - 5
        tf, ts, tb = s.front_thickness, s.side_thickness, s.side_thickness
        if tf > f.p:
            raise ValueError(f'{f.title}: frontali dei cassetti da {tf:g} mm più spessi dei montanti ({f.p:g} mm): riducili.')
        if self.RUNNER_OUT - s.side_gap + .5 > ts - 3:
            raise ValueError(f'{f.title}: fianchi dei cassetti da {ts:g} mm troppo sottili per la scanalatura della guida.')

        def board(label, x, y, zz=z, role='drawer'):
            return f.out.add(Piece(f'Cassetto {name} · {label}', role, Box.of(x, y, zz), 'wood'))

        front, back = board('frontale', (x0, x1), (y0, y0 + tf), role='drawer_front'), board('retro', (x0, x1), (y1 - tb, y1))
        sides = [board(f'fianco {n}', x, (y0 + tf, y1 - tb)) for n, x in (('sx', (x0, x0 + ts)), ('dx', (x1 - ts, x1)))]
        for side in sides:
            self.joint.make(side, front, -1)
            self.joint.make(side, back, 1)
        g = 5.
        bottom = board('fondo', (x0 + ts - g, x1 - ts + g), (y0 + tf - g, y1 - tb + g), (z[0] + 8, z[0] + 8 + s.bottom_thickness))
        for b in (front, back, *sides):
            b.cut(BoxTool(bottom.box.grown(.5, .5, .2), ('Scanalatura per il fondo', bottom.name)))
        mid, half = sum(zs) / 2, self.RUNNER_H / 2 + .5
        depth = self.RUNNER_OUT - s.side_gap + .5
        for x in ((x0 - 1, x0 + depth), (x1 - depth, x1 + 1)):
            channel = BoxTool(Box.of(x, (y0 + tf, y1 + 1), (mid - half, mid + half)), ('Scanalatura per la guida',))
            for b in (back, *sides):
                b.cut(channel)
        self._handle(front, (x0 + x1) / 2, z)
        if self.amount:
            for piece in f.out.pieces[first:]:
                piece.motion = Motion(shift=(0., -.6 * self.amount * (y1 - y0), 0.))

    def _handle(self, front, x, z):
        y, length = front.box.lo[1] - 1, front.box.size[1] + 2
        if self.s.handle == 'cutout':
            d = min(50., .7 * (z[1] - z[0]), .4 * front.box.size[0])
            front.cut(Drill(1, (x, y, z[1]), length, d, ('Maniglia a mezzaluna',)))
        elif self.s.handle == 'knob':
            front.cut(Drill(1, (x, y, sum(z) / 2), length, 5, ('Foro per il pomello',)))
            self.frame.out.buy('Pomello Ø5 con vite')


class ElectronicsBay:
    """Mounting plate, fans, vents and cable holes cut in the wooden panels."""

    def __init__(self, frame: Frame, settings):
        self.frame, self.s = frame, settings

    def build(self):
        self._back()
        if self.s.vents:
            self._vents()
        return self._plate() if self.s.plate else None

    def _panel(self, side):
        inward = {'back': '-Y', 'left': '+X', 'right': '-X'}[side]
        return next((p for p in self.frame.out.pieces if p.role == 'panel' and p.material == 'wood'
                     and p.snap and p.snap[0][0] == inward), None)

    def _back(self):
        f, s, panel = self.frame, self.s, self._panel('back')
        if not (s.fans or s.cable_holes):
            return
        if panel is None:
            f.out.note(f'{f.title}: ventole e fori per i cavi richiedono un pannello di legno dietro.')
            return
        z0, z1 = f.z_open
        width, y, length = f.W - 2 * f.p, f.D - f.p - 1, f.p + 2
        if s.fans:
            pitch = width / s.fans
            if pitch < s.fan_size + 10 or z1 - z0 < s.fan_size + 6:
                raise ValueError(f'{f.title}: {s.fans} ventole da {s.fan_size} mm non entrano nel pannello posteriore ({width:.0f} × {z1 - z0:.0f} mm).')
            cz = z1 - s.fan_size / 2 - 3
            for i in range(s.fans):
                cx, e = f.p + pitch * (i + .5), FAN_PITCH[s.fan_size] / 2
                panel.cut(Drill(1, (cx, y, cz), length, s.fan_size - 3, ('Foro per la ventola',)))
                for dx, dz in ((-e, -e), (e, -e), (-e, e), (e, e)):
                    panel.cut(Drill(1, (cx + dx, y, cz + dz), length, 4.3, ('Foro per le viti della ventola',)))
            f.out.buy(f'Ventola {s.fan_size} mm con viti', s.fans)
        if s.cable_holes:
            pitch, d = width / s.cable_holes, s.cable_diameter
            free = z1 - z0 - (s.fan_size + 6 if s.fans else 0)
            if pitch < d + 6 or free < d + 4:
                raise ValueError(f'{f.title}: i fori per i cavi Ø{d:g} non entrano nel pannello posteriore: riducili o alza il modulo.')
            for i in range(s.cable_holes):
                panel.cut(Drill(1, (f.p + pitch * (i + .5), y, z0 + d / 2 + 2), length, d, ('Foro per i cavi',)))
            f.out.buy(f'Passacavo in gomma Ø{d:g}', s.cable_holes)

    def _vents(self):
        f = self.frame
        z0, z1 = f.z_open
        n = max(3, min(14, int((f.D - 2 * f.p - 40) / 14)))
        half = min(60., (z1 - z0) / 2 - 8)
        for side in ('left', 'right'):
            panel = self._panel(side)
            if panel is None or half < 8:
                continue
            cx, cz = panel.box.center[0], (z0 + z1) / 2
            for i in range(n):
                y = f.D / 2 + (i - (n - 1) / 2) * 14
                panel.cut(BoxTool(Box.of((cx - f.p, cx + f.p), (y - 3, y + 3), (cz - half, cz + half)), ('Fessura di aerazione',)))

    def _plate(self):
        f, s = self.frame, self.s
        z = f.z_open[0] + s.standoff
        plate = f.out.add(Piece('Piastra elettronica', 'plate', Box.of((f.p + 3, f.W - f.p - 3), (f.p + 3, f.D - f.p - 3), (z, z + s.plate_thickness)),
                                'wood', snap=(('+Z', 'Piastra elettronica', 3),)))
        w, d = plate.box.size[0], plate.box.size[1]
        nx, ny = max(2, min(10, int(w / 40))), max(2, min(6, int(d / 40)))
        for i in range(nx):
            for j in range(ny):
                plate.cut(Drill(2, (plate.box.lo[0] + w * (i + .5) / nx, plate.box.lo[1] + d * (j + .5) / ny, z - 1), s.plate_thickness + 2, 3.4, ('Foro di fissaggio',)))
        f.out.buy(f'Distanziale M3 × {s.standoff:g} mm per la piastra', 4)
        return plate
