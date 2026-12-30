"""Lights, sensors and boards: nominal envelopes fixed to a surface of the module.

``CATALOG`` is the registry: a new device is one ``Device`` line. Envelopes are
reference parts (never exported); clips for tubes are printable.
"""
from dataclasses import dataclass

from .geometry import Box, BoxTool, Drill, Piece
from .ports import PortFitter

BAR = (30., 12.)           # width x thickness of the bar that carries ceiling devices


@dataclass(frozen=True)
class Device:
    id: str
    label: str
    group: str
    size: tuple                    # length, width, height from the surface
    color: str
    mounts: tuple
    hint: str = ''
    tube: bool = False             # cylinder along its length, held by clips
    spot: bool = False             # cylinder pointing away from the surface
    cable: float = 6.              # cable hole, 0 = none
    port: bool = False             # printed fitting that goes through the wall
    rim: float = 0.                # room taken around the diameter
    blocks: tuple = ()             # look of a board: (x0, x1, y0, y1, height) as fractions of the size


ANY = ('ceiling', 'floor', 'back', 'left', 'right', 'shelf')
WALLS = ('back', 'left', 'right')
FLAT = ('floor', 'shelf', *WALLS)
CATALOG = {d.id: d for d in (
    Device('neon_t5', 'Neon / tubo LED T5', 'Luci', (300, 16, 16), '#f4f7e8', ('ceiling', *WALLS), 'Tubo Ø16 con clip a scatto da stampare', tube=True),
    Device('neon_t8', 'Neon / tubo LED T8', 'Luci', (450, 26, 26), '#f4f7e8', ('ceiling', *WALLS), 'Tubo Ø26 con clip a scatto da stampare', tube=True),
    Device('uvb_t5', 'Tubo UVB T5', 'Luci', (300, 16, 16), '#c9b8f2', ('ceiling',), 'Per rettili: non metterlo dietro vetro o plexiglas', tube=True),
    Device('led_strip', 'Striscia LED', 'Luci', (400, 10, 3), '#fff2b0', ANY, 'Adesiva, lunghezza a scelta'),
    Device('led_bar', 'Barra LED in alluminio', 'Luci', (400, 18, 12), '#dfe7ec', ('ceiling', *WALLS), 'Profilo con strisce LED'),
    Device('spot', 'Faretto LED', 'Luci', (50, 50, 35), '#e8e2cf', ('ceiling', *WALLS), 'Faretto a superficie Ø50', spot=True),
    Device('temp_humidity', 'Sensore temperatura e umidità', 'Sensori', (28, 14, 10), '#f2f2f2', ANY, 'Modulo tipo DHT22 / SHT31', cable=5),
    Device('temp_probe', 'Sonda di temperatura', 'Sensori', (50, 6, 6), '#9aa4ad', FLAT, 'Sonda impermeabile tipo DS18B20', tube=True, cable=5),
    Device('soil_moisture', 'Sensore umidità del terreno', 'Sensori', (98, 23, 8), '#2f2f35', ('floor', 'back', 'left', 'right'), 'Sonda capacitiva', cable=5),
    Device('light_sensor', 'Sensore di luce', 'Sensori', (20, 16, 5), '#5a4a9c', ANY, 'Modulo tipo BH1750', cable=5),
    Device('camera', 'Telecamera', 'Sensori', (40, 27, 14), '#22262b', ANY, 'Modulo tipo ESP32-CAM'),
    Device('controller', 'Scheda di controllo (ESP32)', 'Elettronica', (55, 28, 13), '#1f5f4a', FLAT, 'Microcontrollore con Wi-Fi',
           blocks=((.02, .45, .12, .88, 1.), (.88, 1., .35, .65, .7), (.05, .95, 0., .07, .8), (.05, .95, .93, 1., .8))),
    Device('relay', 'Modulo relè 2 canali', 'Elettronica', (51, 39, 18), '#27557f', FLAT, 'Accende luci e pompe',
           blocks=((.3, .75, .06, .46, 1.), (.3, .75, .54, .94, 1.), (.82, 1., .05, .95, .6))),
    Device('power_supply', 'Alimentatore', 'Elettronica', (110, 50, 32), '#3a3f45', FLAT, 'Chiuso, con uscita a bassa tensione', cable=10),
    Device('display', 'Display', 'Elettronica', (38, 28, 6), '#15181c', FLAT, 'Piccolo schermo OLED'),
    Device('heat_mat', 'Tappetino riscaldante', 'Clima', (280, 150, 2), '#c4553d', FLAT, 'Da comandare con un termostato'),
    Device('pump', 'Pompa per nebulizzazione', 'Clima', (90, 45, 45), '#4c5a63', FLAT, 'Pompa a membrana'),
    Device('mist_nozzle', 'Ugello nebulizzatore', 'Clima', (18, 18, 30), '#b5bdc4', ('ceiling', *WALLS), 'Con tubo Ø6', spot=True, cable=7),
    Device('water_tank', 'Tanica per l’acqua', 'Acqua e passaggi', (220, 140, 200), '#7fb2cf', ('floor', 'shelf'), 'Da riempire: circa 5 litri', cable=0),
    Device('filter', 'Filtro esterno', 'Acqua e passaggi', (160, 160, 210), '#39434a', ('floor', 'shelf'), 'Filtro a bicchiere con i suoi tubi', spot=True, cable=0),
    Device('tube_port', 'Raccordo per tubo da roditori', 'Acqua e passaggi', (32, 32, 25), '#7fa8a0', WALLS,
           'Passaparete da stampare con anello di fermo: la misura è il diametro interno', spot=True, cable=0, port=True, rim=19.),
    Device('thermostat', 'Termostato', 'Clima', (90, 60, 35), '#e4e7e9', FLAT, 'Comanda un tappetino o una lampada', cable=8),
    Device('thermostat_4', 'Termostato a 4 canali', 'Clima', (180, 110, 50), '#e4e7e9', FLAT, 'Una temperatura diversa per ogni vano', cable=10),
    Device('ceramic_lamp', 'Lampada in ceramica', 'Clima', (75, 75, 110), '#f0ece2', ('ceiling',), 'Scotta: serve la griglia di protezione', spot=True, cable=8),
    Device('radiant_panel', 'Pannello radiante', 'Clima', (300, 200, 25), '#eceff0', ('ceiling',), 'Scalda dall’alto senza luce', cable=8),
    Device('thermo_hygrometer', 'Termoigrometro', 'Sensori', (60, 40, 15), '#20262b', FLAT, 'Mostra temperatura e umidità', cable=0),
    Device('insulation', 'Pannello isolante', 'Clima', (400, 200, 20), '#e9c98f', ('floor', *WALLS), 'Trattiene il calore: sughero o schiuma', cable=0),
)}


@dataclass
class Surface:
    """Plane devices are fixed to: ``u``/``v`` ranges, plane position and inward direction."""
    normal: int
    plane: float
    sign: int
    u_axis: int
    v_axis: int
    u: tuple
    v: tuple
    room: float                    # free depth in front of the plane
    support: Piece | None = None

    def box(self, u, v, n):
        spans = [None] * 3
        spans[self.u_axis], spans[self.v_axis] = u, v
        spans[self.normal] = (self.plane + self.sign * n[0], self.plane + self.sign * n[1])
        return Box.of(*spans)

    def drill(self, u, v, n0, n1, d, *mark):
        start = [0.] * 3
        start[self.u_axis], start[self.v_axis] = u, v
        a, b = self.plane + self.sign * n0, self.plane + self.sign * n1
        start[self.normal] = min(a, b)
        return Drill(self.normal, tuple(start), abs(b - a), d, mark)


class EquipmentFitter:
    def __init__(self, frame, panels, shelves=(), plate=None):
        self.f, self.panels, self.shelves, self.plate = frame, panels, list(shelves), plate
        self.placed, self.bars = [], {}

    def build(self, items):
        before = list(self.f.out.pieces)
        for i, item in enumerate(items, 1):
            self._item(i, item)
        for i, (name, box) in enumerate(self.placed):
            hit = next((o.name for o in before if o.box.hits(box, .05)), None) or next((n for n, b in self.placed[:i] if b.hits(box, .05)), None)
            if hit:
                self.f.out.note(f'⚠ {self.f.title}: «{name}» tocca «{hit}»: spostalo.')

    def _item(self, i, item):
        f, dev = self.f, CATALOG.get(item.type)
        if dev is None:
            raise ValueError(f'Accessorio «{item.type}» non presente nel catalogo')
        name = item.label or dev.label
        if item.mount not in dev.mounts:
            raise ValueError(f'{f.title}: «{name}» non si può montare in questa posizione.')
        length, width, height = item.length or dev.size[0], item.width or dev.size[1], item.height or dev.size[2]
        if dev.tube or dev.spot:
            width = item.width or item.height or dev.size[1]
            height = width if dev.tube else height
            length = length if dev.tube else width
        if dev.port:
            return PortFitter(f, self).build(i, item, name, dev, width, height)
        a, b = (width, length) if item.turned else (length, width)
        s = self._surface(item, b)
        u, v = sum(s.u) / 2 + item.x, sum(s.v) / 2 + item.y
        base = 4. if dev.tube else 0.
        if u - a / 2 < s.u[0] - .01 or u + a / 2 > s.u[1] + .01 or v - b / 2 < s.v[0] - .01 or v + b / 2 > s.v[1] + .01 or base + height > s.room:
            raise ValueError(f'{f.title}: «{name}» ({length:g} × {width:g} × {height:g} mm) esce dallo spazio disponibile '
                             f'({s.u[1] - s.u[0]:.0f} × {s.v[1] - s.v[0]:.0f} × {s.room:.0f} mm). Accorcialo o spostalo.')
        box = s.box((u - a / 2, u + a / 2), (v - b / 2, v + b / 2), (base, base + height))
        body = f.out.add(Piece(f'{name} {i}', 'device', box, 'device', bought=True, color=dev.color))
        self.placed.append((body.name, box))
        along = s.v_axis if item.turned else s.u_axis
        if dev.tube:
            body.round_axis = along
            self._clips(i, s, u, v, length, width, item.turned)
        elif dev.spot:
            body.round_axis = s.normal
        elif dev.blocks:
            self._board(body, s, (u - a / 2, v - b / 2), (a, b, height), dev.blocks, item.turned)
        f.out.buy(f'{dev.label} {length:g} × {width:g} mm' if not dev.spot else f'{dev.label} Ø{width:g} mm')
        if dev.id == 'mist_nozzle':
            f.out.buy('Tubo Ø6 mm per nebulizzazione, 2 m (lunghezza indicativa)')
        if item.cable_hole and dev.cable:
            self._cable(name, s, u, v, dev.cable)

    # -- surfaces --------------------------------------------------------
    def _surface(self, item, across):
        f, p = self.f, self.f.p
        z0, z1 = f.z_open
        inside_x, inside_y = (p, f.W - p), (p, f.D - p)
        if item.mount == 'ceiling':
            pane = next((q for q in f.out.pieces if q.role == 'panel' and q.material == 'wood' and q.snap[0][0] == '-Z'), None)
            if pane is not None and not f.beams:
                return Surface(2, pane.box.lo[2], -1, 0, 1, inside_x, inside_y, pane.box.lo[2] - z0, pane)
            bar = self._bar((sum(inside_y) / 2 + item.y), max(across, BAR[0]))
            return Surface(2, bar.box.lo[2], -1, 0, 1, inside_x, inside_y, bar.box.lo[2] - z0)
        if item.mount == 'shelf':
            if item.shelf > len(self.shelves):
                raise ValueError(f'{f.title}: il piano interno {item.shelf} non esiste.')
            b = self.shelves[item.shelf - 1].box
            xs = (max(b.lo[0], p), min(b.hi[0], f.W - p))
            return Surface(2, b.hi[2], 1, 0, 1, xs, (b.lo[1], min(b.hi[1], f.D - p)), z1 - b.hi[2], self.shelves[item.shelf - 1])
        if item.mount == 'floor':
            pane = self.plate or next((q for q in f.out.pieces if q.role == 'panel' and q.snap[0][:2] == ('+Z', 'Fondo')), None)
            if pane is None:
                raise ValueError(f'{f.title}: per appoggiare accessori sul fondo serve ' + ('un pannello sotto.' if f.bottom_rails else 'il ripiano basso.'))
            xs, ys = ((max(pane.box.lo[i], r[0]), min(pane.box.hi[i], r[1])) for i, r in ((0, inside_x), (1, inside_y)))
            return Surface(2, pane.box.hi[2], 1, 0, 1, xs, ys, z1 - pane.box.hi[2], pane)
        inward = {'back': '-Y', 'left': '+X', 'right': '-X'}[item.mount]
        panes = [q for q in f.out.pieces if q.role == 'panel' and q.snap[0][0] == inward]
        pane = max(panes, key=lambda q: q.box.size[2], default=None)          # the taller one of a divided side
        if pane is None:
            raise ValueError(f'{f.title}: per montare accessori su questa parete serve un pannello fisso (legno, vetro, plexiglas o rete).')
        axis = 1 if item.mount == 'back' else 0
        sign = 1 if inward[0] == '+' else -1
        plane = (pane.box.hi if sign > 0 else pane.box.lo)[axis]
        room = (f.D if axis else f.W) - 2 * p
        g = pane.snap[0][2]
        return Surface(axis, plane, sign, 1 - axis, 2, inside_x if axis else inside_y, (pane.box.lo[2] + g, pane.box.hi[2] - g), room, pane)

    def _bar(self, y, width):
        """Bar screwed under the side rails; devices at the same depth share it."""
        f, key = self.f, round(y)
        if key not in self.bars:
            x0 = f.inner_strip('left', self.panels.reach('left'))[0]
            x1 = f.W - f.inner_strip('right', self.panels.reach('right'))[0]
            width = min(width, 2 * min(y - f.p, f.D - f.p - y))
            if width < 12:
                raise ValueError(f'{f.title}: accessorio a soffitto troppo vicino al bordo.')
            z = f.z_open[1]
            self.bars[key] = f.out.add(Piece(f'Barra porta accessori {len(self.bars) + 1}', 'bar',
                                             Box.of((x0, x1), (y - width / 2, y + width / 2), (z - BAR[1], z)), 'wood'))
            f.out.buy('Vite Ø3 × 25 mm', 4)
        return self.bars[key]

    # -- details ---------------------------------------------------------
    def _clips(self, i, s, u, v, length, d, turned):
        """Printed C-clips: the opening is 80 % of the tube, so it snaps in and holds."""
        for k, t in enumerate((-.32, .32), 1):
            cu, cv = (u, v + t * length) if turned else (u + t * length, v)
            half_a, half_b = 6., d / 2 + 2.4
            ru, rv = (half_b, half_a) if turned else (half_a, half_b)
            top = 4 + .78 * d
            clip = self.f.out.add(Piece(f'Clip tubo {i}.{k}', 'clip', s.box((cu - ru, cu + ru), (cv - rv, cv + rv), (0, top)), 'printed'))
            axis = s.v_axis if turned else s.u_axis
            start = [0.] * 3
            start[s.u_axis], start[s.v_axis] = cu, cv
            start[s.normal] = s.plane + s.sign * (4 + d / 2)
            start[axis] -= half_a + 1
            clip.cuts.append(Drill(axis, tuple(start), 2 * half_a + 2, d + .4))
            clip.cuts.append(s.drill(cu, cv, -1, 6, 3.2))

    def _board(self, body, s, corner, size, blocks, turned):
        """Printed circuit with its main components, all inside the declared envelope."""
        a, b, h = size
        body.box = s.box((corner[0], corner[0] + a), (corner[1], corner[1] + b), (0, 1.6))
        for x0, x1, y0, y1, k in blocks:
            if turned:
                x0, x1, y0, y1 = y0, y1, x0, x1
            body.adds.append(BoxTool(s.box((corner[0] + a * x0, corner[0] + a * x1), (corner[1] + b * y0, corner[1] + b * y1), (.8, h * k))))

    def _cable(self, name, s, u, v, d):
        if s.support is None:
            return
        if s.support.material == 'wood':
            s.support.cut(s.drill(u, v, -s.support.box.size[s.normal] - 1, .5, d, 'Foro per il cavo'))
        elif s.support.material in ('glass', 'acrylic'):
            self.f.out.note(f'{self.f.title}: il cavo di «{name}» va fatto passare di lato, il pannello trasparente non viene forato.')
