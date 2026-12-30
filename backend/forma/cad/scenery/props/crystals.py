"""Glowing crystals: a translucent bunch on a plug, in a nest of rocks with room for a LED."""
from __future__ import annotations

import math

import numpy as np

from ..furniture import LED_BODY
from ..shapes import cq, revolve
from ..solids import circle, cut, fuse, ring_solid, single
from .common import TINT, tint
from .registry import count, deg, light, mm, pct, pick, piece
from .rock import blob, pile

COLORS = [('blue', 'Blu'), ('violet', 'Viola'), ('ice', 'Ghiaccio'), ('green', 'Verde'), ('red', 'Rosso')]
GLOW = dict(blue='#4a7dff', violet='#a45cf0', ice='#a9e2ff', green='#4fe0a0', red='#ff5a3c')


def crystal(r, h, lean, turn, g, z0=0.):
    """Hexagonal prism that widens a little, with a sharp uneven tip, leaning by ``lean`` degrees."""
    ph, n = g.random(), 6
    w = [1 + .22 * (g.random() - .5) for _ in range(n)]
    ring = lambda f, z, c=(0., 0.): [(c[0] + f * r * w[i] * math.cos(ph + 2 * math.pi * i / n), c[1] + f * r * w[i] * math.sin(ph + 2 * math.pi * i / n), z) for i in range(n)]
    neck, off = h * (.72 + .1 * g.random()), (.2 * r * (g.random() - .5), .2 * r * (g.random() - .5))
    s = ring_solid([ring(.82, 0), ring(1, neck), ring(.09, h, off)])
    return s.rotate((0, 0, 0), (-math.sin(turn), math.cos(turn), 0), lean).translate(cq.Vector(0, 0, z0))


def bunch(n, h, r, spread, g, foot):
    """The tallest in the middle, the others around it, lower and leaning outwards; ``foot`` = radius they start from."""
    out = [crystal(r, h, 3 * g.random(), 6.28 * g.random(), g)]
    a0 = g.random() * 6.28
    for i in range(n - 1):
        near = 1 - (i // 5) * .28
        a = a0 + 2.399963 * i + .3 * (g.random() - .5)
        q = r * near * (.55 + .35 * g.random())
        out.append(crystal(q, h * near * (.42 + .32 * g.random()), min(44., spread * (.55 + .6 * g.random())), a, g).translate(cq.Vector((foot - q) * .75 * math.cos(a), (foot - q) * .75 * math.sin(a), 0)))
    return out


@piece('crystals', 'Cristalli', 'crystal', 'Gruppo trasparente che si infila nella roccia, con il posto per il LED',
       [count('count', 'Quanti cristalli', 9, 1, 24), mm('height', 'Altezza del più alto', 48, 10, 220), mm('thick', 'Spessore del più alto', 0, 0, 50, .5, zero='naturale'), deg('spread', 'Quanto si aprono', 30, 0, 42),
        pick('color', 'Colore', 'blue', COLORS), pick('nest', 'Base', 'rock', [('rock', 'Roccia intorno'), ('disc', 'Solo un disco')]), mm('nest_height', 'Altezza della roccia', 12, 7, 80, when={'nest': 'rock'}), light('5'), tint(when={'nest': 'rock'})],
       steps=lambda v, k: (['Spingi il LED da sotto nel foro della roccia: i fili escono dalla scanalatura.'] if v.led != '0' else []) + ['Infila il gruppo di cristalli nella roccia: il piede rotondo entra nel foro.'],
       notes=lambda v, k: ['Stampa i cristalli in materiale trasparente, con pochissimo riempimento: la luce arriva fino in punta.', 'I cristalli inclinati restano sopra i 45°: niente supporti.'])
def crystals(v, k):
    g = k.rng('crystals')
    r = v.thick / 2 or max(1.8, .115 * v.height)
    foot = r * (1.25 if v.count == 1 else 1.9 if v.count < 8 else 2.4)
    led = int(v.led)
    seat = LED_BODY[led] if led else (0., 0., 0.)
    plug = foot + .6
    deep = 4.                                                  # of the plug in the rock
    floor = 2.6 + (seat[1] if led else 0.)                    # under the plug: rim and body of the LED stay below it
    high = max(v.nest_height, floor + deep + .8) if v.nest == 'rock' else floor + deep
    c = .4
    base = revolve([(0, 0), (plug - c, 0), (plug, c), (plug, deep + .8), (plug - .8, deep + 1.6), (0, deep + 1.6)])
    top = [q.translate(cq.Vector(0, 0, deep + .4)) for q in bunch(v.count, v.height, r, v.spread, g, foot)]
    glass = single(fuse(base, top, 'cristalli'), 'Cristalli')
    if led:                                                    # hollow over the LED
        glass = single(cut(glass, [ring_solid([circle(seat[0] / 2 + .5, -1, 12), circle(seat[0] / 2 + .5, deep - .6, 12), circle(.4, deep + seat[0] / 2, 12)])], 'posto del LED'), 'Cristalli')
    R, e = plug + k.gap, k.gap
    zf = high - deep if v.nest == 'disc' else max(floor, min(high - deep - .8, high * .62))
    tools = [ring_solid([circle(R, zf, 32, outside=True), circle(R, zf + deep, 32, outside=True), circle(R + 3 * high, zf + deep + 3 * high * 1.2, 32, outside=True)])]
    if led:
        d, long, rim = seat
        tools += [cq.Solid.makeCylinder(d / 2 + e, zf + 2, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(rim / 2 + e, max(1.5, zf - 1.6), cq.Vector(0, 0, -.5)),
                  cq.Solid.makeBox(3, 400, 2.4, cq.Vector(-1.5, 0, -.5))]                     # wires come out at the back
    if v.nest == 'rock':
        W = R + 5 + .35 * high
        area = blob(W, W * .92, g, .35)
        h = lambda x, y: high * min(1.25, max(.25, 1.35 - .75 * (math.hypot(x, y) / W) ** 1.6 + .3 * (g.random() - .5)))
        rock = pile(area, h, max(5., .34 * W), g, 'Roccia dei cristalli')
        rock = fuse(rock, [ring_solid([circle(R + 1.8, 0, 16), circle(R + 1.8, zf + deep, 16)])])
    else:
        rock = ring_solid([circle(R + 2.4, 0, 32), circle(R + 2.4, zf + deep - .6, 32), circle(R + 1.8, zf + deep, 32)])
    rock = single(cut(rock, tools, 'roccia dei cristalli'), 'Roccia dei cristalli')
    side = R + 1.8 + 3.2
    return [k.part('Cristalli · roccia', rock, TINT[v.stone] if v.nest == 'rock' else '#46434b', pins=[(0, -side)] if v.nest == 'rock' and high > 9 and W > side + 5 else ()),
            k.part('Cristalli · vetro', glass, GLOW[v.color], 'scenery_glass', at=(0, 0, zf))]
