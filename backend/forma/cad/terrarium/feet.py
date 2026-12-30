"""Feet under the posts of a module that stands on the floor: bought, shown at their real height."""
from .geometry import Box, BoxTool, Drill, Piece

FEET = {'levelling': (30., 'Piedino regolabile M8 con piastra'), 'rubber': (10., 'Piedino in gomma con vite'), 'caster': (60., 'Ruota piroettante con piastra')}


class Feet:
    def __init__(self, placed):
        self.p, self.h = placed, self.height(placed.m)

    @staticmethod
    def height(module):
        return 0. if module.feet == 'none' or module.on is not None else module.feet_height or FEET[module.feet][0]

    def build(self):
        kind, out, size = self.p.m.feet, self.p.assembly, self.p.frame.post
        if self.h < (15 if kind != 'rubber' else 3):
            raise ValueError(f'«{self.p.title}»: piedini alti {self.h:g} mm troppo bassi.')
        posts = [x for x in out.pieces if x.role == 'post']
        for i, post in enumerate(posts, 1):
            cx, cy, _ = post.box.center
            getattr(self, f'_{kind}')(out, i, cx, cy, size)
        out.buy(FEET[kind][1], len(posts))

    def _foot(self, out, i, cx, cy, d, z, axis=2):
        return out.add(Piece(f'Piedino {i}', 'foot', Box.of((cx - d / 2, cx + d / 2), (cy - d / 2, cy + d / 2), z), 'device', bought=True,
                             round_axis=axis, color='#2f3438'))

    def _drill(self, out, cx, cy, depth, d):
        for piece in out.pieces:                   # after gluing: tenons inside the post included
            if piece.role in ('post', 'rail'):
                piece.cut(Drill(2, (cx, cy, -1), depth + 1, d, ('Foro per il piedino, dopo l’incollaggio',)))

    def _rubber(self, out, i, cx, cy, size):
        self._drill(out, cx, cy, 15, 2.5)
        self._foot(out, i, cx, cy, min(size - 2, 30), (-self.h, 0))

    def _levelling(self, out, i, cx, cy, size):
        # screwed plate: a threaded insert would cut the tenons inside the post in two
        foot, half = self._foot(out, i, cx, cy, min(size + 10, 40), (-self.h, -self.h + 8)), size / 2 - 1
        foot.adds += [Drill(2, (cx, cy, -self.h + 1), self.h - 2, 8), BoxTool(Box.of((cx - half, cx + half), (cy - half, cy + half), (-3, 0)))]

    def _caster(self, out, i, cx, cy, size):
        h, plate = self.h, 3.
        wheel = out.add(Piece(f'Piedino {i}', 'foot', Box.of((cx - 9, cx + 9), (cy - .4 * h, cy + .4 * h), (-h, -.2 * h)), 'device', bought=True,
                              round_axis=0, color='#2f3438'))
        half = size / 2 - 1
        wheel.adds += [BoxTool(Box.of((cx - half, cx + half), (cy - half, cy + half), (-plate, 0))),
                       BoxTool(Box.of((cx - 7, cx + 7), (cy - 7, cy + 7), (-.6 * h, -1)))]
