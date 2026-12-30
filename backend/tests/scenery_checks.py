"""Shared checks of the scenery tests: closed solids, no overlaps, and the real gap of a joint."""
import math

import cadquery as cq

from forma.cad import scenery as S

PRESETS = {p['id']: p for p in S.catalog()['presets']}


def cmd(element, **kw):
    return dict(kind='scenery', element=element, **kw)


def world(p, shift=(0., 0., 0.)):
    s = p['_shape']
    for axis, a in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), p['rotation']):
        if a:
            s = s.rotate((0, 0, 0), axis, math.degrees(a))
    return s.translate(tuple(a + b for a, b in zip(p['position'], shift)))


def shared(a, b):
    """Volume in common of two placed solids."""
    p, q = a.BoundingBox(), b.BoundingBox()
    if not all(getattr(p, k + 'min') < getattr(q, k + 'max') and getattr(q, k + 'min') < getattr(p, k + 'max') for k in 'xyz'):
        return 0.
    return a.intersect(b).Volume()


def build(command, floor=True):
    """Parts of a command: single closed solids, on the table, that never share material."""
    parts, notes = S.run_command(command)
    shapes = [world(p) for p in parts]
    for p, s in zip(parts, shapes):
        assert s.isValid() and len(s.Solids()) == 1 and s.Volume() > 0, p['name']
        assert all(k.wrapped.Closed() or k.isValid() for k in s.Shells()), p['name']
    for i, a in enumerate(shapes):
        for j in range(i):
            assert shared(a, shapes[j]) < .02, (parts[i]['name'], parts[j]['name'])
    if floor:
        assert abs(min(s.BoundingBox().zmin for s in shapes)) < 1e-3
    return parts, notes


def gap(male, female, c, dirs=((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)), slack=.05):
    """The space around ``male`` is the chosen clearance: it can move by it, and by no more."""
    f = world(female)
    for d in dirs:
        near = world(male, tuple(v * (c - .015) for v in d))
        far = world(male, tuple(v * (c + slack) for v in d))
        assert shared(near, f) < 2e-3, (male['name'], female['name'], d, 'tocca prima del gioco scelto')
        assert shared(far, f) > 1e-5, (male['name'], female['name'], d, 'più largo del gioco scelto')


def named(parts, *words):
    return [p for p in parts if all(w in p['name'] for w in words)]


def flat_below(p, least):
    """Area of the faces on the lowest plane of a part, when printed as advised."""
    s = p['_shape']
    for axis, a in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), p.get('print_frame') or ()):
        s = s.rotate((0, 0, 0), axis, a)
    z = s.BoundingBox().zmin
    got = sum(f.Area() for f in s.Faces() if f.BoundingBox().zmax < z + .02)
    assert got > least, (p['name'], round(got, 2))


def probe(size, at):
    return cq.Solid.makeBox(*size, cq.Vector(at[0] - size[0] / 2, at[1] - size[1] / 2, at[2]))
