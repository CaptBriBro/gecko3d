"""The four robots, assembled from joints. Each function fills a ``Robot`` with posed pieces."""
from math import ceil, cos, floor, hypot, pi, radians, sin, sqrt

from .joint import PLAY, Servo, link, shortest, horn_slot, tip
from .parts import boards, chosen
from .solid import Piece, Pose, move, turn

PRINTED, DARK, STEEL = '#4f9d8f', '#e08a3c', '#c9ced4'


class Robot:
    def __init__(self, c):
        self.c, self.pieces, self.notes, self.buy, self.checks, self.used = c, [], [], {}, [], []
        self.motors, self.gait = [], None                      # joints in wiring order; sizes the walking program needs

    def add(self, piece, pose=None, on=()):
        """``on``: the joints that carry the piece."""
        if pose is not None:
            piece.pose = pose
        piece.joints = list(on)
        self.pieces.append(piece)
        return piece

    def part(self, slot):
        g = chosen(self.c, slot)
        if g.label not in [u.label for u in self.used]:
            self.used.append(g)
        return g

    def need(self, what, n=1):
        if n:
            self.buy[what] = self.buy.get(what, 0) + n

    def joint(self, name, got, at, angle=0., on=(), centre=0.):
        """A motor turns what follows about Z of ``at``. ``angle``: as drawn; ``centre``: with the servo at half travel."""
        j = dict(id=name, angle=round(angle, 3), centre=centre)
        self.motors.append(dict(j, part=got.real.id, label=got.label, kind=got.kind))
        return (*on, (j, at))

    def servo(self, s, name, pose, angle=0., on=(), centre=0.):
        """Servo and horn; returns the joints that carry what is fixed to the horn."""
        self.add(s.bought(f'{s.got.label} · {name}', pose, horn=False), on=on)
        on = self.joint(name, s.got, pose, angle, on, centre)
        self.add(s.horn(Piece(f'{s.got.label} · {name} · squadretta', 'horn', '#e6e9ec', bought=True)), pose * turn('z', angle), on)
        self.need(s.got.label)
        self.need(f'Vite autofilettante per il corpo di {s.got.label} (foro {s.got.pilot:g} mm)', 4 if s.got.hole_y else 2)
        self.need(f'Vite piccola per la squadretta di {s.got.label}', 2)
        return on

    def lift(self, z):
        up = move(0, 0, z)
        for p in self.pieces:
            p.pose, p.joints = up * p.pose, [(j, up * at) for j, at in p.joints]

    def check(self, label, value, limit, unit, ok, hint=''):
        self.checks.append(dict(label=label, value=round(value, 2), limit=round(limit, 2), unit=unit, ok=bool(ok), hint=hint))

    def raised(self, what, asked, got):
        if got > asked + .05:
            self.notes.append(f'{what}: {asked:g} mm non bastano ai pezzi scelti, portato a {got:.0f} mm.')


def torque_check(r, label, servo, grams_mm, share=1 / 3):
    """Load against a share of the stall torque: a servo must not work near stall."""
    load = grams_mm / 1e4
    r.check(label, load, servo.torque * share, 'kg·cm', load <= servo.torque * share, f'{servo.label}: stallo {servo.torque:g} kg·cm, è bene usarne al massimo {"un terzo" if share < .5 else "metà"}. Accorcia o alleggerisci, oppure scegli un servo più forte')


def shaft(p, op, got, z0, z1, extra=0.):
    """Shaft with one flat (NEMA) or two (28BYJ-48), or its hole ``extra`` wider all around."""
    r = got.shaft_d / 2 + extra
    two = got.shaft_d - got.shaft_flat > 1
    hi = (got.shaft_flat / 2 if two else got.shaft_flat - got.shaft_d / 2) + extra
    lo = -hi if two else -r
    p.prism(op, [(r * cos(k * pi / 24), max(lo, min(hi, r * sin(k * pi / 24)))) for k in range(48)], z0, z1)


# ---------------------------------------------------------------- turntable
def turntable(r, slot, opts, angle, inner=0., carries=False):
    """Fixed base and disc on a race of steel balls. Returns the disc (origin on its lower face), its pose, thickness, radius and joints."""
    c, got, ball = r.c, r.part(slot), opts.ball
    gap = ball * .16
    base = Piece('Base', 'base', PRINTED)
    disc = Piece('Disco girevole', 'disc', DARK, lie=(0., 0., 0.) if carries else (180., 0., 0.))
    td = max(opts.thickness, ball * .42 + 2)
    if got.kind == 'servo':
        s = Servo(got, c)
        td = max(td, got.horn_t + 2.5)
        ri = max(hypot(s.far + s.side, got.width / 2), got.horn_len / 2) + 1.5
        top = 2 + got.ear_z + s.horn_top - got.horn_t - gap
        body = 0
    else:
        pl = 3. if got.offset else 4.
        spread = got.pattern / 2 if got.offset else got.pattern / sqrt(2)
        ri = hypot(got.offset, spread) + 4.5 if got.offset else spread + 4.5
        face = got.height + 2
        rec = max(3.2, got.shaft_len - pl - gap - td + 1.5)
        top = face + pl + rec
        body = hypot(got.offset + 17.5, 8) if got.offset else got.length / sqrt(2)
        body = max(body, hypot(got.offset, got.pattern / 2) + 4)
    race = max(ri, body - 2, inner - ball - 5) + ball / 2 + 2
    race = max(race, opts.diameter / 2 - ball / 2 - 3)
    r.raised('Diametro della base girevole', opts.diameter, 2 * race + ball + 6) if opts.diameter else None
    out = race + ball / 2 + 3
    keep = PLAY * 2                                            # around and above the disc under the ring
    base.cyl('add', (0, 0, 0), 2 * (out + (keep + 8 if carries else 0)), top)
    base.ring('cut', race, top + gap / 2, ball + .3)
    disc.cyl('add', (0, 0, 0), 2 * out, td)
    disc.ring('cut', race, -gap / 2, ball + .3)
    for k in range(4):
        a = radians(45 + 90 * k)
        base.cyl('cut', (race * cos(a), race * sin(a), -1), 2.6, min(11, top - ball / 2 - 2))
    turned = move(0, 0, top + gap) * turn('z', angle)
    if got.kind == 'servo':
        ears = top + gap + got.horn_t - s.horn_top
        at = move(0, 0, ears + s.mid)
        base.cyl('cut', (0, 0, ears), 2 * ri, top)
        s.holes(base, ears, at)
        base.box('cut', (-s.far - 5, s.near + 5), (-4, 4), (-1, ears - 9))
        base.box('cut', (-out - 20, 0), (-5, 5), (-1, 8))
        disc.box('cut', (-got.horn_len / 2 - c.clearance, got.horn_len / 2 + c.clearance), (-got.horn_w / 2 - c.clearance, got.horn_w / 2 + c.clearance), (-1, got.horn_t + PLAY))
        for sx in (-1, 1):
            horn_slot(disc, got, sx, -1, td + 1)
        if not carries:
            disc.cyl('cut', (0, 0, -1), 6, td + 2)
        on = r.servo(s, 'base', at, angle)
    else:
        hole = (lambda x, y, d, h, z: base.cyl('cut', (x, y, z), d, h))
        m = Piece(f'{got.label} · base', 'motor', got.color, Pose(), True, got.weight)
        cl = c.clearance
        if got.offset:
            o = -got.offset
            base.cyl('cut', (o, 0, -1), got.diameter + 2 * cl, face + 1)
            base.box('cut', (o - 3.5 - cl, o + 3.5 + cl), (-got.pattern / 2 - 3.5 - cl, got.pattern / 2 + 3.5 + cl), (-1, face))
            base.box('cut', (-out - 20, o), (-7.5 - cl, 7.5 + cl), (-1, face))
            spots = [(o, y) for y in (-got.pattern / 2, got.pattern / 2)]
            m.cyl('add', (o, 0, face - got.height), got.diameter, got.height)
            m.box('add', (o - 3.5, o + 3.5), (-got.pattern / 2 - 3.5, got.pattern / 2 + 3.5), (face - 1, face))
            m.box('add', (o - 17.5, o), (-7.25, 7.25), (face - got.height + 1, face - 1))
            r.need('Vite M4 × 10 con dado', 2)
        else:
            h = got.length / 2
            base.box('cut', (-h - cl, h + cl), (-h - cl, h + cl), (-1, face))
            base.box('cut', (-out - 20, 0), (-6, 6), (-1, 12))
            spots = [(sx * got.pattern / 2, sy * got.pattern / 2) for sx in (-1, 1) for sy in (-1, 1)]
            m.box('add', (-h, h), (-h, h), (face - got.height, face))
            r.need('Vite M3 × 8', 4)
        hole(0, 0, got.boss + 1, pl + 2, face - 1)
        for x, y in spots:
            hole(x, y, got.hole, pl + 2, face - 1)
            m.cyl('cut', (x, y, face - 5), got.hole - .4, 6)
        base.cyl('cut', (0, 0, face + pl), 2 * ri, top)
        m.cyl('add', (0, 0, face - .5), got.boss, 2)
        shaft(m, 'add', got, face, face + got.shaft_len)
        low, high = face + pl + .6 - top - gap, face + got.shaft_len + .5 - top - gap
        disc.cyl('add', (0, 0, low), got.shaft_d + 7, td - low)
        shaft(disc, 'cut', got, low - 1, min(high, td + 1), .1)
        base.lie = (180., 0., 0.)
        r.add(m)
        on = r.joint('base', got, Pose(), angle)
        r.need(got.label)
        if got.kind == 'stepper' and got.torque < 1:
            r.notes.append(f'{got.label}: gira piano e con poca forza. Va bene per oggetti leggeri ed equilibrati.')
    r.add(base)
    r.add(disc, turned, on)
    if carries:                                                # the arm would tip the disc off its balls
        ring, high = Piece('Anello di tenuta', 'ring', PRINTED, lie=(180., 0., 0.)), gap + td + keep
        ring.cyl('add', (0, 0, 0), 2 * (out + keep + 8), high + 3)
        ring.cyl('cut', (0, 0, -1), 2 * (out + keep), high + 1)
        ring.cyl('cut', (0, 0, 0), 2 * (out - 4), high + 5)
        for k in range(4):
            x, y = (out + keep + 4) * cos(pi / 4 + k * pi / 2), (out + keep + 4) * sin(pi / 4 + k * pi / 2)
            ring.cyl('cut', (x, y, -1), 3.4, high + 5)
            ring.cyl('cut', (x, y, high), 6.4, 4)
            base.cyl('cut', (x, y, top - 14), 2.6, 15)
        r.add(ring, move(0, 0, top))
        r.need(f'Vite M3 × {ceil((high + 10) / 2) * 2} per l’anello', 4)
    n = floor(2 * pi * race / (ball + .25))
    r.add(Piece(f'{n} sfere da {ball:g} mm', 'balls', STEEL, move(0, 0, top + gap / 2), True, n * pi * ball ** 3 / 6 * 7.8e-3).ring('add', race, 0, ball - .02))
    r.need(f'Sfera di acciaio da {ball:g} mm', n)
    return disc, turned, td, out, on


def table_kit(r):
    o = r.c.turntable
    disc, _, td, out, _ = turntable(r, 'motor', o, o.angle)
    ring = (out - o.ball - 6) * .8
    for k in range(o.holes):
        a = 2 * pi * (k + .5) / o.holes
        disc.cyl('cut', (ring * cos(a), ring * sin(a), -20), 3.4, 60)


# ---------------------------------------------------------------- arm
def arm_kit(r):
    from ...domain.robot import TurntableOptions
    c, o = r.c, r.c.arm
    s = [Servo(r.part(k), c) for k in ('shoulder', 'elbow', 'wrist', 'grip')]
    a = o.pose
    base = r.part('base')
    disc, turned, td, out, on = turntable(r, 'base', TurntableOptions(), a[0], inner=hypot(s[0].half, s[0].hy) + 5, carries=True)
    if base.kind == 'servo' and base.horn_len / 2 * .88 < s[0].hy + 1.5:
        r.notes.append('⚠ Le viti della squadretta della base restano sotto la spalla: scegli un servo più grande per la base o uno più piccolo per la spalla.')
    seat = move(0, 0, td + s[0].tail) * turn('z', -90) * turn('y', -90)
    s[0].cradle(disc, seat)
    disc.name = 'Disco con spalla'
    j = turned * seat
    on = r.servo(s[0], 'spalla', j, a[1], on)
    chain, reach = [], [0.]                                    # (piece, joint it hangs from)
    for i, (name, asked) in enumerate((('Braccio', o.upper), ('Avambraccio', o.forearm), ('Mano', o.hand))):
        p, at = link(name, s[i], s[i + 1], asked, 90 if i == 2 else 0, 'link')
        length = max(asked, shortest(s[i], s[i + 1]))
        r.raised(name, asked, length)
        p.color = DARK if i == 1 else PRINTED
        if i == 2:
            g, tf = s[3], c.wall + 1
            off = max(g.hy, g.hc) + 1.5
            (_, _), z = g.bridge()
            p.box('add', (-g.tail, o.finger), (-off - tf, -off), z, at)
            p.box('add', (-g.tail, -g.far - g.c), (-off - .5, -g.hy + .5), z, at)
        r.add(p, j * turn('z', a[i + 1]), on)
        j = p.pose * at
        reach.append(reach[-1] + length)
        on = r.servo(s[i + 1], ('gomito', 'polso', 'pinza')[i], j, a[i + 2], on)
        chain.append((p.grams, reach[-2] + length / 2))
        chain.append((s[i + 1].got.weight, reach[-1]))
    f, length = tip('Dito mobile', s[3], o.finger, role='finger')
    r.raised('Dita', o.finger, length)
    f.color = DARK
    r.add(f, j * turn('z', a[4]), on)
    chain.append((f.grams + o.payload, reach[-1] + length * .8))
    for i, name in enumerate(('Spalla', 'Gomito', 'Polso')):
        torque_check(r, f'{name}: braccio teso in orizzontale', s[i].got, sum(g * (x - reach[i]) for g, x in chain if x > reach[i]))
    r.need('Vite M3 × 8 per i perni', 4)
    r.notes.append(f'Sbraccio massimo dalla spalla alla punta: {reach[-1] + length:.0f} mm. Fissa la base al tavolo: da sola può ribaltarsi.')
    if a[4] < 0:
        r.notes.append('⚠ Con la pinza sotto zero il dito mobile entra in quello fisso.')


# ---------------------------------------------------------------- boards
def lay_boards(r, plate, items, z):
    """Seats for boards side by side on a plate whose upper face is at ``z``; returns the size taken."""
    if not items:
        return []
    out, y = [], -(sum(b.width for b in items) + 7 * (len(items) - 1)) / 2
    for b in items:
        cy, up = y + b.width / 2, 4.
        y += b.width + 7
        real = Piece(b.label, 'board', b.color, move(0, cy, z + up), True, b.weight)
        real.box('add', (-b.length / 2, b.length / 2), (-b.width / 2, b.width / 2), (0, 1.6))
        real.box('add', (-b.length * .3, b.length * .3), (-b.width * .3, b.width * .3), (1, max(b.height, 2)))
        if 'hole_a' in b.m:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    x, yy = sx * b.hole_a / 2, sy * b.hole_b / 2
                    plate.cyl('add', (x, cy + yy, z - .5), b.hole + 3, up + .5)
                    plate.cyl('cut', (x, cy + yy, z - 1), b.hole * .8, up + 2)
                    real.cyl('cut', (x, yy, -1), b.hole, 4)
            r.need(f'Vite M{b.hole:g} × 6 per {b.label}', 4)
        else:                                                 # no holes: a ledge, a rim and a cable tie
            for sx in (-1, 1):
                x = sx * b.length / 2
                plate.box('add', (x - sx * 2.5, x + sx * (r.c.clearance + 1.8)), (cy - b.width / 2, cy + b.width / 2), (z - .5, z + up))
                plate.box('add', (x + sx * r.c.clearance, x + sx * (r.c.clearance + 1.8)), (cy - b.width / 2, cy + b.width / 2), (z - .5, z + up + 2))
            for sy in (-1, 1):
                plate.box('cut', (-2, 2), (cy + sy * (b.width / 2 + 1.7) - .9, cy + sy * (b.width / 2 + 1.7) + .9), (z - 20, z + 1))
            r.need('Fascetta da 2,5 mm', 1)
        out.append(real)
        r.need(b.label)
    return out


def half_diagonal(items):
    return hypot(max((b.length for b in items), default=0) / 2 + 3, (sum(b.width for b in items) + 7 * max(len(items) - 1, 0)) / 2 + 3) if items else 0


# ---------------------------------------------------------------- walker
KNEE = -90.                                                   # the last servo sits at half travel with the foot straight down


def walker_kit(r):
    c, o = r.c, r.c.walker
    got, battery = r.part('servo'), r.part('battery')
    s, n, items = Servo(got, c), o.legs, boards(c)
    r.used += [b for b in items if b.label not in [u.label for u in r.used]]
    sector, inside = pi / n, UNDER_GAP(s)
    swing = min(o.swing, 180 / n + 5)
    if swing < o.swing:
        r.notes.append(f'Con {n} zampe l’oscillazione è limitata a ±{swing:g}°.')
    first = shortest(s, s)                                    # first and second joint as close as possible

    def corners(rad):
        """Where the first link of a leg sweeps, seen from the middle of the body."""
        for k in range(9):
            t = turn('z', -swing + swing * k / 4)
            for x, y in ((s.reach, s.hc), (s.web, s.hc), (first - s.tail, s.half), (first + s.near + s.side, s.half)):
                for sy in (-1, 1):
                    px, py, _ = t((x, sy * y, 0))
                    yield rad + px, py

    under = inside < battery.height + 1
    need_battery = hypot(battery.length, battery.width) / 2 + 2
    rad = s.tail + 12
    while True:
        plate = min(min(hypot(x, y) for x, y in corners(rad)) - 1.5, rad + s.near)
        post = plate - 5
        ok = all(abs(y) < x * sin(sector) / cos(sector) - .5 for x, y in corners(rad))                      # legs never touch
        ok &= 2 * (rad - s.tail) * sin(sector) > 2 * s.hy + 3                                                # servos side by side
        ok &= post * sin(sector) > s.hy + 5 and (post < rad - got.horn_len / 2 - 5 or post * sin(sector) > got.horn_len / 2 + 5)
        ok &= (rad - s.tail if not under else rad - s.hc - 4) > need_battery
        ok &= plate - 9 > half_diagonal(items)
        if ok or rad > 400:
            break
        rad += 1
    top_z, low = 0., s.back - s.back_t
    upper, lower = Piece('Piastra superiore', 'body', PRINTED), Piece('Piastra inferiore', 'body', PRINTED, lie=(180., 0., 0.))
    deck = Piece('Ponte per le schede', 'body', DARK)
    ears = -s.mid                                             # height of the ears in the frame of the first joints
    upper.cyl('add', (0, 0, ears - c.wall), 2 * plate, c.wall)
    lower.cyl('add', (0, 0, ears + low), 2 * plate, s.back_t)
    deck_z = s.half + 2
    deck.cyl('add', (0, 0, deck_z), 2 * plate, c.wall)
    for k in range(n):
        at = turn('z', 360 / n * (k + .5)) * move(rad)
        upper.box('add', (-rad * .6, s.near + s.c + s.side), (-s.hy, s.hy), (ears - c.wall, ears), at)
        lower.box('add', (-rad * .6, s.near), (-s.hy, s.hy), (ears + low, ears + s.back), at)
        s.holes(upper, c.wall, at)
        lower.cyl('cut', (0, 0, ears + low - 1), 2.6, s.back_t + 2, at=at)
    upper.cyl('cut', (0, 0, ears - 10), 16, 20)                # cables
    deck.cyl('cut', (0, 0, deck_z - 1), 2, c.wall + 2)
    every = 1 if n < 8 else 2
    for k in range(n):
        t = turn('z', 360 / n * k)
        x, y, _ = t((post, 0, 0))
        a, b = ears + s.back, ears - c.wall
        for p, z, h in ((upper, ears - c.wall, c.wall), (lower, ears + low, s.back_t)):
            p.cyl('cut', (x, y, z - 1), 3.4, h + 2)
        r.add(Piece(f'Colonnina {k + 1}', 'spacer', DARK).cyl('add', (0, 0, 0), 8, b - a).cyl('cut', (0, 0, -1), 3.4, b - a + 2), move(x, y, a))
        if k % every == 0:
            deck.cyl('cut', (x, y, deck_z - 1), 3.4, c.wall + 2)
            r.add(Piece(f'Colonnina alta {k + 1}', 'spacer', DARK).cyl('add', (0, 0, 0), 8, deck_z - ears).cyl('cut', (0, 0, -1), 3.4, deck_z - ears + 2), move(x, y, ears))
    r.need('Barretta filettata o vite M3 lunga ' + f'{ceil(deck_z + c.wall - ears - low + 6)} mm con 2 dadi', n)
    for p in lay_boards(r, deck, items, deck_z + c.wall):
        r.add(p)
    bz = ears + low - battery.height if under else ears + s.back
    r.add(Piece(battery.label, 'battery', battery.color, Pose(), True, battery.weight).box('add', (-battery.length / 2, battery.length / 2), (-battery.width / 2, battery.width / 2), (bz, bz + battery.height)))
    r.need(battery.label)
    r.need('Fascia a strappo per la batteria', 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            y = sy * (battery.width / 2 + 2)
            lower.box('cut', (sx * battery.length * .25 - 7, sx * battery.length * .25 + 7), (y - 1.2, y + 1.2), (ears + low - 1, ears + s.back + 1))
    for p in (upper, lower, deck):
        r.add(p)
    lower.touch = tuple((plate * cos(k * pi / 4), plate * sin(k * pi / 4), ears + low, 0) for k in range(8))      # when the legs fold, the belly lands
    if under:
        r.pieces[-4].touch = tuple((sx * battery.length / 2, sy * battery.width / 2, bz, 0) for sx in (-1, 1) for sy in (-1, 1))
    feet, hang = [], first
    for k in range(n):
        base = turn('z', 360 / n * (k + .5)) * move(rad)
        on = r.servo(s, f'zampa {k + 1} anca', base, o.pose[0])
        p, at = link(f'Zampa {k + 1} · anca', s, s, first, 90)
        r.add(p, base * turn('z', o.pose[0]), on)
        j = p.pose * at
        angle = o.pose[1]
        if o.joints == 3:
            on = r.servo(s, f'zampa {k + 1} femore', j, angle, on)
            p, at = link(f'Zampa {k + 1} · femore', s, s, o.femur)
            r.add(p, j * turn('z', angle), on)
            j, angle = p.pose * at, o.pose[2]
            on = r.servo(s, f'zampa {k + 1} ginocchio', j, angle, on, KNEE)
        else:
            angle = o.pose[1] - 90 if o.pose[1] > 0 else -60
            on = r.servo(s, f'zampa {k + 1} femore', j, angle, on, KNEE)
        p, length = tip(f'Zampa {k + 1} · piede', s, o.tibia)
        p.color, p.touch = DARK, ((length, 0, 0, 4.5),)
        r.add(p, j * turn('z', angle), on)
        feet.append(p.pose((length, 0, 0)))
    r.gait = dict(legs=n, joints=o.joints, rad=rad, hip=first, femur=max(o.femur, first) if o.joints == 3 else 0, tibia=length, swing=swing)
    if o.joints == 3:
        r.raised('Femore', o.femur, max(o.femur, shortest(s, s)))
    r.raised('Tibia', o.tibia, max(o.tibia, s.web + 9))
    ground = min(f[2] for f in feet) - 4.5
    belly = ears + low - (battery.height if under else 0)
    r.lift(-ground)
    r.check('Luce sotto il corpo', belly - ground, 10, 'mm', belly - ground >= 10, 'Abbassa la tibia o accorcia il femore se tocca terra')
    total = sum(p.grams for p in r.pieces)
    share = {4: 3, 6: 3, 8: 4}[n]                             # legs on the ground while walking
    torque_check(r, f'Peso su {share} zampe durante il passo', got, total / share * (hypot(feet[0][0], feet[0][1]) - rad - hang), .5)
    r.need('Vite M3 × 8 per i perni', n * o.joints)
    count = n * o.joints
    r.notes.append(f'{count} servi: alimentali a parte con un regolatore adatto, mai dal pin 5V della scheda.')
    if any(b.real.id == 'pca9685' for b in items) and count > 16:
        r.notes.append(f'⚠ Una PCA9685 comanda 16 servi, qui sono {count}: aggiungine una seconda oppure usa i pin della ESP32 per gli altri.')


def UNDER_GAP(s):
    """Free height between the two plates of a walker."""
    return -s.back - s.w


# ---------------------------------------------------------------- drone
def drone_kit(r):
    c, o = r.c, r.c.drone
    m, fc, battery = r.part('motor'), r.part('fc'), r.part('battery')
    n, prop = o.motors, o.propeller or m.propeller
    ta = o.arm_thickness or max(3., round(prop / 25, 1))
    side = fc.width / 2 + 6                                    # posts of the upper plate, on the axes
    hd = fc.pattern / sqrt(2)
    first, second = max(hd + 8, side + 4), max(hd + 8, side + 4) + 12
    cup = m.kind == 'coreless'
    pad = m.diameter / 2 + (1.8 if cup else 1.5)
    beam = min(2 * pad, max(8., m.diameter * .55))
    step = 2 * pi / n
    angles = [step * (k + .5) for k in range(n)]
    arm = max((prop + 6) / 2 / sin(pi / n), prop / 2 + hypot(side, 0) + 8)
    while min(hypot(arm * cos(a) - max(-battery.length / 2, min(battery.length / 2, arm * cos(a))), arm * sin(a) - max(-battery.width / 2, min(battery.width / 2, arm * sin(a)))) for a in angles) < prop / 2 + 3:
        arm += 1
    span = 2 * (arm + pad)
    split = o.split_arms == 'yes' or (o.split_arms == 'auto' and span * cos(pi / 4 if n == 4 else 0) > c.bed - 4)
    hub = second + 6 if split else side + 6
    if split:
        arm = max(arm, second + pad + 8)
    w = c.wall

    def limb(p, start):
        p.box('add', (start, arm), (-beam / 2, beam / 2), (0, ta))
        p.cyl('add', (arm, 0, 0), 2 * pad, ta)
        if cup:
            p.cyl('add', (arm, 0, 0), 2 * pad, max(ta, m.height * .6))
            p.cyl('cut', (arm, 0, -1), m.diameter + .1, m.height + 5)
        else:
            p.cyl('cut', (arm, 0, -1), m.boss, ta + 2)
            for k in range(4):
                a = radians(45 + 90 * k)
                p.cyl('cut', (arm + m.pattern / 2 * cos(a), m.pattern / 2 * sin(a), -1), m.hole, ta + 2)
        if o.legs:
            x = arm - pad - 6
            p.cyl('add', (x, 0, -o.legs), 7, o.legs + 1)

    lie = (180., 0., 0.) if not cup else (0., 0., 0.)
    if split:
        low = Piece('Piastra inferiore', 'body', PRINTED).cyl('add', (0, 0, -w), 2 * hub, w)
        deck = Piece('Piastra centrale', 'body', PRINTED).cyl('add', (0, 0, ta), 2 * hub, w)
        start = beam / 2 / sin(pi / n) * 1.0 + 1
        if start > first - 5:
            first, second = start + 5, start + 17
        for k, a in enumerate(angles):
            p = Piece(f'Braccio {k + 1}', 'arm', DARK, turn('z', a * 180 / pi), lie=lie)
            limb(p, start)
            for x in (first, second):
                for q, at in ((p, None), (low, p.pose), (deck, p.pose)):
                    q.cyl('cut', (x, 0, -w - 1), 3.4, ta + 2 * w + 2, at=at)
            r.add(p)
        r.add(low)
        top = ta + w
        r.need(f'Vite M3 × {ceil(ta + 2 * w + 3)} con dado autobloccante', 2 * n)
    else:
        deck = Piece('Telaio', 'body', PRINTED, lie=lie).cyl('add', (0, 0, 0), 2 * hub, ta)
        for a in angles:
            q = Piece('', '')
            limb(q, 0)
            deck.merge(q, turn('z', a * 180 / pi))
        top = ta
    for sx in (-1, 1):
        for sy in (-1, 1):
            deck.cyl('cut', (sx * fc.pattern / 2, sy * fc.pattern / 2, -5), fc.hole, top + 10)
    roof = Piece('Piastra per la batteria', 'body', PRINTED)
    rz = top + o.stack_height
    roof.cyl('add', (0, 0, rz), 2 * (side + 6), w)
    roof.box('add', (-battery.length / 2, battery.length / 2), (-battery.width / 2, battery.width / 2), (rz, rz + w))
    for sx in (-1, 1):
        roof.box('cut', (sx * battery.length * .2 - 8, sx * battery.length * .2 + 8), (-battery.width / 2 + 2, -battery.width / 2 + 4.5), (rz - 1, rz + w + 1))
        roof.box('cut', (sx * battery.length * .2 - 8, sx * battery.length * .2 + 8), (battery.width / 2 - 4.5, battery.width / 2 - 2), (rz - 1, rz + w + 1))
    for k in range(4):
        x, y = round(side * cos(k * pi / 2), 6), round(side * sin(k * pi / 2), 6)
        for q in (deck, roof):
            q.cyl('cut', (x, y, -w - 1), 3.4, rz + 2 * w + 2)
        r.add(Piece(f'Colonnina {k + 1}', 'spacer', DARK).cyl('add', (0, 0, 0), 7, o.stack_height).cyl('cut', (0, 0, -1), 3.4, o.stack_height + 2), move(x, y, top))
    r.add(deck)
    r.add(roof)
    r.need(f'Vite M3 × {ceil(o.stack_height + top + w + 4)} con dado', 4)
    board = Piece(fc.label, 'board', fc.color, move(0, 0, top + 5), True, fc.weight).box('add', (-fc.length / 2, fc.length / 2), (-fc.width / 2, fc.width / 2), (0, 1.6)).box('add', (-fc.length * .25, fc.length * .25), (-fc.width * .25, fc.width * .25), (1, fc.height))
    for sx in (-1, 1):
        for sy in (-1, 1):
            board.cyl('cut', (sx * fc.pattern / 2, sy * fc.pattern / 2, -1), fc.hole, 4)
    r.add(board)
    r.need(fc.label)
    r.need(f'Distanziale morbido M{fc.hole:.0f} × 5 per la scheda di volo', 4)
    r.add(Piece(battery.label, 'battery', battery.color, move(0, 0, rz + w), True, battery.weight).box('add', (-battery.length / 2, battery.length / 2), (-battery.width / 2, battery.width / 2), (0, battery.height)))
    r.need(battery.label)
    r.need('Fascia a strappo per la batteria', 1)
    lift = 0 if cup else ta
    for k, a in enumerate(angles):
        at = turn('z', a * 180 / pi) * move(arm, 0, lift)
        p = Piece(f'{m.label} · {k + 1}', 'motor', m.color, at, True, m.weight)
        p.cyl('add', (0, 0, 0), m.diameter, m.height).cyl('add', (0, 0, m.height - 1), m.shaft_d, m.shaft_len + 1)
        r.add(p)
        z = m.height + .5
        on = r.joint(f'elica {k + 1}', m, at)
        r.add(Piece(f'Elica {k + 1}', 'propeller', '#8fb7d8', at, True, 2, clear=.7).cyl('add', (0, 0, z), max(6., prop * .1), 3).box('add', (-prop / 2 + 1, prop / 2 - 1), (-prop * .045, prop * .045), (z + .5, z + 2.5)).ring('add', prop / 2 - .75, z + 1.5, 1.5).cyl('cut', (0, 0, z - 1), m.shaft_d + .2, 5), on=on)
    r.need(m.label, n)
    r.need(f'Elica da {prop:.0f} mm ({prop / 25.4:.1f} pollici)', n)
    if not cup:
        r.need(f'Vite M{m.hole:.0f} × {ceil(ta + 3)} per i motori', 4 * n)
        r.notes.append('Le viti dei motori non devono toccare gli avvolgimenti: controlla la lunghezza prima di stringere.')
    r.lift(o.legs or (w if split else 0))
    total = sum(p.grams for p in r.pieces)
    r.notes.append(f'Peso stimato {total:.0f} g senza cavi, ESC e ricevente. Per volare bene ogni motore deve spingere almeno {2 * total * 1.15 / n:.0f} g: verificalo nella tabella di spinta del motore.')
    r.notes.append(f'Distanza tra motori opposti: {2 * arm:.0f} mm.')
    r.notes.append('Prova i motori sempre senza eliche. Il telaio stampato è meno rigido di uno in carbonio. Prima di volare controlla le regole ENAC/EASA.')


# ---------------------------------------------------------------- test print
def coupon(r):
    """Small pieces that try every seat of the chosen parts before the long print."""
    c, out, seen = r.c, [], set()
    for g in r.used:
        key = (g.label, repr(sorted(g.m.items())))
        if key in seen or g.kind in ('board', 'battery', 'fc'):
            continue
        seen.add(key)
        if g.kind == 'servo':
            s = Servo(g, c)
            out.append(s.cradle(Piece(f'Provino culla {g.label}', 'coupon', PRINTED, lie=(90., 0., 0.))))
            out.append(s.fork(Piece(f'Provino forcella {g.label}', 'coupon', DARK, lie=(90., 0., 0.))))
        elif g.kind == 'stepper':
            p = Piece(f'Provino albero {g.label}', 'coupon', PRINTED).cyl('add', (0, 0, 0), g.shaft_d + 7, 8)
            shaft(p, 'cut', g, -1, 9, .1)
            out.append(p)
        else:
            p = Piece(f'Provino motore {g.label}', 'coupon', PRINTED).cyl('add', (0, 0, 0), g.diameter + 3.5, 3 if g.kind == 'brushless' else 8)
            if g.kind == 'brushless':
                p.cyl('cut', (0, 0, -1), g.boss, 9)
                for k in range(4):
                    p.cyl('cut', (g.pattern / 2 * cos(pi / 4 + k * pi / 2), g.pattern / 2 * sin(pi / 4 + k * pi / 2), -1), g.hole, 9)
            else:
                p.cyl('cut', (0, 0, -1), g.diameter + .1, 10)
            out.append(p)
    return out


JOINT = ('Metti ogni servo a metà corsa (90°) prima di montare le squadrette: con la ESP32 bastano due righe di codice.',
         'Infila il servo nella culla dal lato del foro grande, passando prima il cavo, e avvitalo dalle alette con le sue viti.',
         'Tieni il servo a 90° e metti la squadretta sull’albero in modo che il pezzo dopo stia dritto, in fila con quello prima. Solo l’ultimo pezzo delle zampe va montato rivolto in giù. Poi stringi la vite centrale. Così i gradi del programma simulato valgono anche sul robot vero.',
         'Fai scorrere la forcella di lato: la squadretta entra nella scanalatura. Fermala da fuori con due vitine nell’asola, in due fori della squadretta.',
         'Dal lato opposto avvita una M3 × 8 nel foro del perno: stringi finché non c’è gioco, poi allenta di un ottavo di giro, così lo snodo gira libero.')
STEPS = {
    'arm': ('Stampa il provino e controlla che servo, squadretta e viti entrino.', JOINT[0],
            'Avvita il servo della base nel suo vano (o il passo-passo da sotto), con la squadretta o l’albero verso l’alto.',
            'Metti le sfere nella gola con un velo di grasso, appoggia il disco e fissalo alla squadretta con due vitine dall’alto.',
            'Infila l’anello di tenuta sopra la spalla e avvitalo alla base con 4 viti M3: il disco deve girare senza sfregare.', *JOINT[1:],
            'Ripeti per gomito, polso e pinza. Blocca la base al tavolo dai 4 fori sotto.'),
    'turntable': ('Fissa il motore alla base: il servo dalle alette, il passo-passo con le sue viti.', 'Metti le sfere nella gola con un velo di grasso.',
                  'Appoggia il disco: con il servo avvitalo alla squadretta dall’alto, con il passo-passo spingi il mozzo sull’albero con i piani allineati (una goccia di colla se scivola).',
                  'Il disco è tenuto giù solo dal motore: non sollevare la base prendendola dal disco.'),
    'walker': ('Stampa il provino e controlla che servo, squadretta e viti entrino.', JOINT[0], 'Avvita i servi delle anche alla piastra superiore, dall’alto.',
               'Unisci piastra inferiore, colonnine, piastra superiore, colonnine alte e ponte con le barrette M3 e i dadi. Non stringere ancora.', *JOINT[1:],
               'Ripeti per tutte le zampe, poi stringi i dadi del corpo.', 'Avvita la PCA9685 ai suoi rialzi e ferma la ESP32 con una fascetta. La batteria va fissata con la fascia a strappo.'),
    'drone': ('Avvita i motori ai bracci con le loro viti e un po’ di frenafiletti: non devono toccare gli avvolgimenti.', 'Se i bracci sono staccati, chiudili tra le due piastre con due viti M3 passanti ciascuno e dadi autobloccanti.',
              'Monta la scheda di volo sui distanziali morbidi, con la freccia in avanti.', 'Chiudi la piastra della batteria sulle 4 colonnine con viti M3 lunghe.', 'Ferma la batteria con la fascia. Le eliche si montano per ultime, dopo aver provato i motori.')}
KITS = {'arm': arm_kit, 'turntable': table_kit, 'walker': walker_kit, 'drone': drone_kit}
