"""Small exact bodies for benches, lamps and fountains."""
from __future__ import annotations

import math

import cadquery as cq

from .solids import circle, cut, fuse, ring_solid, single

LEAD = .4                          # chamfer that guides a peg into its socket, mm
END = .4                           # room left at the bottom of a socket, mm


def revolve(profile):
    """Solid of revolution around Z from a closed (radius, z) outline."""
    w = cq.Wire.makePolygon([cq.Vector(r, 0, z) for r, z in profile], close=True)
    return cq.Solid.revolve(cq.Face.makeFromWires(w), 360, cq.Vector(0, 0, 0), cq.Vector(0, 0, 1))


def turned(profile, sides=0):
    """Outline (radius, z) from the bottom to the top, round or with flat sides (radius = to the flats)."""
    if not sides:
        return revolve([(0, profile[0][1])] + list(profile) + [(0, profile[-1][1])])
    return ring_solid([flat_ring(r, z, sides) for r, z in profile])


def flat_ring(r, z, sides):
    """Regular polygon with its flats at ``r`` from the centre, one of them in front."""
    return circle(r, z, sides, phase=-math.pi / 2 + math.pi / sides, outside=True)


def peg_tube(r, z0, z1, bore=0.):
    """Straight post with guiding chamfers at both ends, optionally hollow."""
    c = min(LEAD, r * .3)
    out = [(r - c, z0), (r, z0 + c), (r, z1 - c), (r - c, z1)]
    if bore:
        return revolve([(bore / 2, z0)] + out + [(bore / 2, z1)])
    return revolve([(0, z0)] + out + [(0, z1)])


def block(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def beam(profile, x0, x1):
    """Prism along X from a (y, z) outline, counter-clockwise seen from +X."""
    return ring_solid([[(x, y, z) for y, z in profile] for x in (x0, x1)])


def beveled(x0, x1, y0, y1, z0, z1, b):
    """Block with its vertical and top edges bevelled."""
    b = min(b, .24 * min(x1 - x0, y1 - y0), .45 * (z1 - z0))
    def ring(d, z):
        a = b
        X0, X1, Y0, Y1 = x0 + d, x1 - d, y0 + d, y1 - d
        return [(X0 + a, Y0, z), (X1 - a, Y0, z), (X1, Y0 + a, z), (X1, Y1 - a, z), (X1 - a, Y1, z), (X0 + a, Y1, z), (X0, Y1 - a, z), (X0, Y0 + a, z)]
    return ring_solid([ring(0, z0), ring(0, z1 - b), ring(b, z1)])


def joined(body, adds=(), cuts=(), what='pezzo'):
    return single(cut(fuse(body, list(adds), what), list(cuts), what), what)
