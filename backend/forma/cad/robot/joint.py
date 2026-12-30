"""The joint every robot is made of: a cradle that holds a servo and a fork that turns on it.

Frame of a joint: Z is the shaft, the origin is on the shaft halfway between the two cheeks
of the fork, +X is where the fork points when the angle is zero; the body of the servo lies
towards -X. Cradle and fork are C shapes extruded along Y: they print on their side.
The horn is screwed to the servo first, then the fork slides on from +X: its upper cheek has
a channel for the horn, its lower cheek takes the pivot screw opposite to the shaft.
"""
from math import hypot

from .solid import Piece, move, turn

GAP = .4                     # between cheeks and cradle
UNDER = 1.                   # under the servo
PLAY = .2                    # above the horn: it slides in, then its screws pull it home


def horn_slot(p, s, side, z0, z1):
    """Slot over the holes of one arm of the horn: their spacing changes from maker to maker."""
    a, b, d = side * s.horn_len / 2 * .45, side * s.horn_len / 2 * .88, s.horn_screw + .2
    p.box('cut', (a, b), (-d / 2, d / 2), (z0, z1))
    for x in (a, b):
        p.cyl('cut', (x, 0, z0), d, z1 - z0)


class Servo:
    def __init__(self, got, c):
        s, self.got, self.c, self.w = got, got, c.clearance, c.wall
        self.far, self.near = s.length - s.shaft_x, s.shaft_x
        self.side = (s.ears - s.length) / 2 + 1.5                         # plate beyond the body
        self.horn_top = s.total - s.ear_z
        self.back = -s.ear_z - UNDER                                      # upper face of the back plate, from the ears
        self.back_t = self.w + 1
        low = self.back - self.back_t - GAP - self.w
        self.mid = (self.horn_top + self.w + low) / 2
        self.half = (self.horn_top + self.w - low) / 2                    # half height of the fork
        self.hy = s.width / 2 + self.c + 2.5
        self.hc = max(s.horn_w / 2 + self.c + 2.2, 5.5)
        self.reach = hypot(self.near + self.c + self.side, self.hy) + 1.5  # inner face of the web
        self.tail = self.far + self.c + self.side                          # outer face of the bridge
        self.web = self.reach + self.w + 1

    def z(self, v):
        """From the plane under the ears to the frame of the joint."""
        return v - self.mid

    def holes(self, p, depth, at=None):
        """Seat of the servo through a plate whose upper face is under the ears."""
        s, z = self.got, self.z
        p.box('cut', (-self.far - self.c, self.near + self.c), (-s.width / 2 - self.c, s.width / 2 + self.c), (z(-depth - 1), z(1)), at)
        x = (self.near - self.far) / 2
        # the cable leaves from one end of the body: a notch at both lets it through with the servo
        notch = 2.5 if s.hole_y > 6 else max(0., (s.hole_x - s.length) / 2 - self.c - s.pilot / 2 - .5)
        if notch > .2:
            p.box('cut', (-self.far - self.c - notch, self.near + self.c + notch), (-2.2, 2.2), (z(-depth - 1), z(1)), at)
        for sx in (-1, 1):
            for y in ((-s.hole_y / 2, s.hole_y / 2) if s.hole_y else (0,)):
                p.cyl('cut', (x + sx * s.hole_x / 2, y, z(-9)), s.pilot, 10, at=at)

    def cradle(self, p, at=None):
        z = self.z
        x = (-self.tail, self.near + self.c + self.side)
        p.box('add', x, (-self.hy, self.hy), (z(-self.w), z(0)), at)
        p.box('add', (-self.tail, self.near), (-self.hy, self.hy), (z(self.back - self.back_t), z(self.back)), at)
        p.box('add', (-self.tail, -self.far - self.c), (-self.hy, self.hy), (z(self.back - self.back_t), z(0)), at)
        self.holes(p, self.w, at)
        # groove behind the body: the cable turns and leaves from either open side
        p.box('cut', (-self.far - self.c - 2, -self.far - self.c + .1), (-self.hy - 1, self.hy + 1), (z(self.back), z(self.back + 9)), at)
        p.cyl('cut', (0, 0, z(self.back - self.back_t - 1)), 2.6, self.back_t + 2, at=at)
        return p

    def bridge(self):
        """Y and Z ranges of the outer face of the cradle."""
        return (-self.hy, self.hy), (self.z(self.back - self.back_t), self.z(0))

    def fork(self, p):
        s, z, hc = self.got, self.z, self.hc
        top = (z(self.horn_top - s.horn_t + 1.5 * PLAY), z(self.horn_top + self.w))
        low = (-self.half, -self.half + self.w)
        for a, b in (top, low):
            p.cyl('add', (0, 0, a), 2 * hc, b - a)
            p.box('add', (0, self.web), (-hc, hc), (a, b))
        p.box('add', (self.reach, self.web), (-hc, hc), (-self.half, self.half))
        p.box('cut', (-hc - 1, s.horn_len / 2 + .5), (-s.horn_w / 2 - self.c, s.horn_w / 2 + self.c), (top[0] - 1, z(self.horn_top) + PLAY))
        p.cyl('cut', (0, 0, top[0]), min(6., 2 * hc - 4), 2 * self.half)
        horn_slot(p, s, 1, top[0], top[0] + 2 * self.half)
        p.cyl('cut', (0, 0, -self.half - 1), 3.4, self.w + 2)
        return p

    def horn(self, p, at=None):
        s, z = self.got, self.z
        return p.box('add', (-s.horn_len / 2, s.horn_len / 2), (-s.horn_w / 2, s.horn_w / 2), (z(self.horn_top - s.horn_t), z(self.horn_top)), at)

    def bought(self, name, pose, angle=0., horn=True):
        """The servo, with its horn turned by ``angle``."""
        s, z = self.got, self.z
        p = Piece(name, 'servo', s.color, pose, True, s.weight)
        p.box('add', (-self.far, self.near), (-s.width / 2, s.width / 2), (z(-s.ear_z), z(s.case - s.ear_z)))
        x = (self.near - self.far) / 2
        p.box('add', (x - s.ears / 2, x + s.ears / 2), (-s.width / 2, s.width / 2), (z(0), z(s.ear_t)))
        p.cyl('add', (0, 0, z(s.case - s.ear_z - 1)), min(s.width, 2 * s.shaft_x) * .5, self.horn_top - s.horn_t - (s.case - s.ear_z) + 1)
        if horn:
            self.horn(p, turn('z', angle))
        for sx in (-1, 1):
            for y in ((-s.hole_y / 2, s.hole_y / 2) if s.hole_y else (0,)):
                p.cyl('cut', (x + sx * s.hole_x / 2, y, z(-1)), s.pilot, s.ear_t + 2)
        return p


def shortest(a, b):
    """Least distance between two joints on one link."""
    return a.web + b.tail


def link(name, a, b, length, twist=0, role='link'):
    """Fork on servo ``a``, cradle for servo ``b``, ``length`` apart; ``twist`` 90 turns the second axis."""
    p = Piece(name, role, lie=(90., 0., 0.))
    length = max(length, shortest(a, b))
    a.fork(p)
    at = move(length) * turn('x', twist)
    b.cradle(p, at)
    y, z = b.bridge()
    if twist:
        y, z = (-z[1], -z[0]), y
    y, z = (max(-a.hc, y[0]), min(a.hc, y[1])), (max(-a.half, z[0]), min(a.half, z[1]))
    p.box('add', (a.web - 1, length - b.tail + 1), y, z)
    return p, at


def tip(name, a, length, end=9., role='leg'):
    """Fork that narrows to a round foot or finger tip, flat on the print bed."""
    p = Piece(name, role, lie=(90., 0., 0.))
    a.fork(p)
    length = max(length, a.web + end)
    on_side = turn('x', 90)                                    # profile in x, z
    p.prism('add', [(a.web - .5, -a.half * .75), (length, -end / 2), (length, end / 2), (a.web - .5, a.half * .75)], -a.hc, a.hc, on_side)
    p.cyl('add', (length, 0, -a.hc), end, 2 * a.hc, at=on_side)
    return p, length
