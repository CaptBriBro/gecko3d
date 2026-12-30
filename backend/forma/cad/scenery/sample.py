"""Small test piece: tells which clearance suits this printer before printing the real thing."""
from __future__ import annotations

import cadquery as cq

from .paving import KEY, KEY_COLOR, ROOM, key_ring, key_shape
from .shapes import LEAD, block, joined, peg_tube, revolve
from .solids import part, ring_solid

STEPS = (-.1, -.05, 0., .05, .1)
R, PITCH, HIGH = 2., 9., 6.


def gaps(c):
    """The chosen clearance in the middle, two tighter and two looser holes."""
    return [round(max(.02, c + d), 3) for d in STEPS]


def build(c):
    n = len(STEPS)
    w, d = n * PITCH + 2 * KEY['half'] + 8, 14.
    x0 = -w / 2
    cuts = []
    for i, g in enumerate(gaps(c)):
        x, r = x0 + PITCH * (i + .5) + 1, R + g
        cuts.append(revolve([(0, 1.2), (r, 1.2), (r, HIGH - LEAD), (r + LEAD, HIGH), (r + LEAD, HIGH + 1), (0, HIGH + 1)]).translate(cq.Vector(x, 1.5, 0)))
        cuts += [block(x - i * .7 + k * 1.4 - .4, x - i * .7 + k * 1.4 + .4, -d / 2 - 1, -d / 2 + 1, -1, HIGH + 1) for k in range(i + 1)]     # one notch, two notches…
    kx = w / 2 - KEY['half'] - 2.5
    z = HIGH - KEY['high'] - ROOM
    cuts.append(ring_solid([key_ring(c, z), key_ring(c, HIGH + 1)]).translate(cq.Vector(kx, 0, 0)))
    body = joined(block(x0, w / 2, -d / 2, d / 2, 0, HIGH), (), cuts, 'provino')
    pin = peg_tube(R, 0, 10)
    return [part('Provino · blocco', body, '#b5aa97', 'scenery_sample'), part('Provino · spina', pin, KEY_COLOR, 'scenery_pin', (x0 + 4, d / 2 + 6, 0)),
            part('Provino · chiave', key_shape(), KEY_COLOR, 'scenery_key', (x0 + 20, d / 2 + 6, 0))]
