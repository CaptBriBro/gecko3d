"""Workshop drawing of each piece: faces with every joint, groove and hole, in numbers (no CAD).

The piece is laid down with its length to the right: end A at 0, end B at the other side.
Faces 1-4 follow each other while it rolls about its length, so the lower edge of
a face is always the edge shared with the previous one. All positions are read
from end A and from that lower edge, the way they are marked on the wood.
"""
from dataclasses import dataclass, replace
from itertools import permutations, product

from .geometry import Drill, PrismX

TOL = .02
PLAY = .6                          # shallower cuts are only the play around a part that touches: nothing to mark
FACES = {'1': (2, 1), '2': (1, 1), '3': (2, -1), '4': (1, -1), 'A': (0, -1), 'B': (0, 1)}      # local axis, side
FACE_AT = {v: k for k, v in FACES.items()}
# what is right and up when a face is seen from outside: (axis, sign)
AXES_OF = {'1': ((0, 1), (1, 1)), '2': ((0, 1), (2, -1)), '3': ((0, 1), (1, -1)), '4': ((0, 1), (2, 1)),
           'A': ((2, 1), (1, 1)), 'B': ((2, -1), (1, 1))}
ENDS = (('sinistra', 'destra'), ('davanti', 'dietro'), ('sotto', 'sopra'))


def num(v):
    return f'{round(v, 1) + 0.:g}'.replace('.', ',')


@dataclass(frozen=True)
class Work:
    """One machining, clipped to the real material."""
    what: str
    mate: str                      # the piece that goes there
    add: bool                      # it sticks out (tenon) instead of being cut away
    shape: str                     # box, hole, prism
    lo: tuple
    hi: tuple
    axis: int = 0                  # hole or prism axis
    diameter: float = 0.
    points: tuple = ()             # prism outline, as points of its middle plane
    open: frozenset = frozenset()  # (axis, side) of the faces it comes out of

    @property
    def size(self):
        return tuple(b - a for a, b in zip(self.lo, self.hi))


@dataclass(frozen=True)
class Turn:
    """Axis-aligned change of frame: new axis i = ± old axis ``axes[i]``, within a block of ``size``."""
    axes: tuple
    signs: tuple
    size: tuple                    # of the block, in the old axes

    @property
    def det(self):
        swaps = sum(self.axes[i] > self.axes[j] for i in range(3) for j in range(i + 1, 3))
        return (-1) ** swaps * self.signs[0] * self.signs[1] * self.signs[2]

    def point(self, p):
        return tuple(p[a] if s > 0 else self.size[a] - p[a] for a, s in zip(self.axes, self.signs))

    def work(self, w):
        a, b = self.point(w.lo), self.point(w.hi)
        at = {old: (new, s) for new, (old, s) in enumerate(zip(self.axes, self.signs))}
        return replace(w, lo=tuple(map(min, a, b)), hi=tuple(map(max, a, b)), axis=at[w.axis][0], points=tuple(self.point(p) for p in w.points),
                       open=frozenset((at[x][0], side * at[x][1]) for x, side in w.open))


def _clip(points, axis, limit, keep):
    """Part of a polygon on one side of a plane (``keep`` +1: above ``limit``)."""
    out = []
    for p, q in zip(points, points[1:] + points[:1]):
        inside = [(v[axis] - limit) * keep >= -1e-9 for v in (p, q)]
        if inside[0]:
            out.append(p)
        if inside[0] != inside[1]:
            t = (limit - p[axis]) / (q[axis] - p[axis])
            out.append(tuple(a + t * (b - a) for a, b in zip(p, q)))
    return out


def _guess(w):
    """Name of an unmarked machining, from the faces it opens."""
    if w.add:
        return 'Sporgenza'
    if w.shape == 'hole':
        return 'Foro'
    both = [a for a in range(3) if (a, 1) in w.open and (a, -1) in w.open]
    single = [a for a in range(3) if ((a, 1) in w.open) != ((a, -1) in w.open)]
    if not both:
        return 'Tasca' if len(single) < 2 else 'Battuta'
    if len(single) >= 2:
        return 'Scasso d’angolo'
    if not single:
        return 'Apertura passante'
    return 'Scanalatura' if 0 in both else 'Scasso'


def _sticks_out(box, b):
    """Planes that keep only the part of a tool beyond the main block: (axis, limit, direction)."""
    out = []
    for a in range(3):
        if all(b.lo[i] >= box.lo[i] - TOL and b.hi[i] <= box.hi[i] + TOL for i in range(3) if i != a):
            if b.lo[a] < box.lo[a] - TOL and b.hi[a] < box.hi[a] - TOL:
                out.append((a, box.lo[a], -1))
            elif b.hi[a] > box.hi[a] + TOL and b.lo[a] > box.lo[a] + TOL:
                out.append((a, box.hi[a], 1))
    return out


def _work(piece, tool, add):
    """A tool as it shows on the piece, in module coordinates; None when nothing is left to mark."""
    if tool.mark[:1] == ('profile',):
        return None                                                  # an extrusion is bought with its slots
    b = tool.bounds
    if not add and isinstance(tool, Drill) and not piece.box.hits(b):
        return None                                                  # through a tenon already glued in its post: drilled with the post
    body = piece.box if add or piece.box.hits(b) else piece.blank
    # a hole is only shortened: cut on its side too, its centre would no longer be the one to drill
    limits = _sticks_out(body, b) if add else [x for a in range(3) for x in ((a, body.lo[a], 1), (a, body.hi[a], -1)) if not isinstance(tool, Drill) or a == tool.axis]
    lo, hi = list(b.lo), list(b.hi)
    for a, v, keep in limits:
        if keep > 0:
            lo[a] = max(lo[a], v)
        else:
            hi[a] = min(hi[a], v)
    shape, axis, diameter, points = 'box', 0, 0., []
    if isinstance(tool, Drill):
        shape, axis, diameter = 'hole', tool.axis, tool.diameter
    elif isinstance(tool, PrismX):
        shape = 'prism'
        points = [((lo[0] + hi[0]) / 2, *p) for p in tool.points]
        for a, v, keep in limits:
            if a:
                points = _clip(points, a, v, keep)
        if points:
            lo[1:], hi[1:] = [min(p[i] for p in points) for i in (1, 2)], [max(p[i] for p in points) for i in (1, 2)]
    if any(q - p < TOL for p, q in zip(lo, hi)):
        return None
    if add:
        sides = {(a, keep) for a, _, keep in limits}
    else:
        sides = {(a, s) for a in range(3) for s, gap in ((-1, lo[a] - body.lo[a]), (1, body.hi[a] - hi[a])) if gap < TOL and (shape != 'hole' or a == axis)}
    what, mate = (*tool.mark, '', '')[:2]
    return Work(what, mate, add, shape, tuple(lo), tuple(hi), axis, diameter, tuple(points), frozenset(sides))


class Drawing:
    """A piece in its own frame, comparable with the others whatever its place in the terrarium."""

    def __init__(self, piece):
        blank = piece.blank
        order = sorted(range(3), key=lambda a: (-round(blank.size[a], 2), a))
        if piece.round_axis is not None:                             # turned parts: the axis is the length
            order = [piece.round_axis, *(a for a in range(3) if a != piece.round_axis)]
        turn = Turn(tuple(order), (1, 1, 1), blank.size)
        if turn.det < 0:
            turn = replace(turn, signs=(1, 1, -1))

        def local(p):
            return tuple(v - o for v, o in zip(p, blank.lo))

        def laid(w):
            return turn.work(replace(w, lo=local(w.lo), hi=local(w.hi), points=tuple(map(local, w.points))))
        self.size = tuple(blank.size[a] for a in order)
        self.round = piece.round_axis is not None
        self.ends = ENDS[order[0]]
        self.body = laid(Work('', '', True, 'box', piece.box.lo, piece.box.hi))
        works = [_work(piece, t, add) for add, tools in ((True, piece.adds), (False, piece.cuts)) for t in tools]
        works = [laid(w) for w in works if w]
        self.works = [replace(w, what=w.what or _guess(w)) for w in works if w.add or w.size[FACES[self._entry(w)][0]] > PLAY]

    # -- comparison ------------------------------------------------------
    def _seen(self, turn):
        def r(p):
            return tuple(round(v, 2) + 0. for v in p)
        body = turn.work(self.body)
        return r(body.lo), r(body.hi), tuple(sorted((w.what, w.add, w.shape, r(w.lo), r(w.hi), 0 if w.shape == 'box' else w.axis, round(w.diameter, 2),
                                                     tuple(sorted(map(r, w.points)))) for w in map(turn.work, self.works)))

    def signatures(self):
        """(of the piece, of its mirror image), equal for pieces that only differ by how they are turned."""
        best = {1: None, -1: None}
        for axes in permutations(range(3)):
            if any(abs(self.size[a] - self.size[i]) > .005 for i, a in enumerate(axes)):
                continue
            for signs in product((1, -1), repeat=3):
                turn = Turn(axes, signs, self.size)
                key = self._seen(turn)
                if best[turn.det] is None or key < best[turn.det]:
                    best[turn.det] = key
        return best[1], best[-1]

    # -- words -----------------------------------------------------------
    @staticmethod
    def _entry(w):
        """Face a machining is marked and measured on."""
        single = [(a, s) for a, s in w.open if (a, -s) not in w.open]
        if single:
            return FACE_AT[min(single, key=lambda x: (x[0] == 0, w.size[x[0]]))]
        return FACE_AT[min(w.open, key=lambda x: (w.size[x[0]], -x[1]))] if w.open else FACE_AT[w.axis, 1] if w.shape == 'hole' else '1'

    @staticmethod
    def _measure(w, face):
        depth = FACES[face][0]
        through = (depth, 1) in w.open and (depth, -1) in w.open
        deep = 'passante' if through else ('lunghezza ' if w.add else 'profondità ') + f'{num(w.size[depth])} mm'
        if w.shape == 'hole':
            return f'Ø{num(w.diameter)} mm, {deep}'
        if w.shape == 'prism':                                       # dovetail: narrow at the root, wide at the tip
            across = next(i for i in range(3) if i not in (w.axis, depth))
            widths = []
            for end in (w.lo[depth], w.hi[depth]):
                at = [p[across] for p in w.points if abs(p[depth] - end) < TOL]
                widths.append(max(at) - min(at))
            return f'larghezza da {num(min(widths))} a {num(max(widths))} mm, spessore {num(w.size[w.axis])} mm, {deep}'
        a, b = sorted((w.size[i] for i in range(3) if i != depth), reverse=True)
        return f'{num(a)} × {num(b)} mm, {deep}'

    def _on(self, face, p):
        """Point of the piece on the drawing of a face."""
        return tuple(p[a] if s > 0 else self.size[a] - p[a] for a, s in AXES_OF[face])

    def _rect(self, face, w):
        """(x, y, width, height) on the drawing of a face."""
        p, q = self._on(face, w.lo), self._on(face, w.hi)
        return min(p[0], q[0]), min(p[1], q[1]), abs(p[0] - q[0]), abs(p[1] - q[1])

    def _place(self, w, face):
        """Where to mark it on its face: (sentence, distance or None) along and across."""
        x, y, wide, high = self._rect(face, w)
        _, _, body_w, body_h = self._rect(face, self.body)
        end = face in 'AB'
        out = []
        for at, span, whole, edge, full in ((x, wide, body_w, 'dal bordo sinistro' if end else 'dal capo A', 'per tutta la larghezza' if end else 'per tutta la lunghezza'),
                                            (y, high, body_h, 'dal bordo in basso', 'per tutta l’altezza')):
            if w.shape == 'hole':
                out.append((f'{edge} al centro', at + span / 2))
            else:
                out.append((full, None) if span >= whole - TOL else (edge, at))
        return tuple(out)

    # -- result ----------------------------------------------------------
    def _table(self):
        """Lines of the table and the letter of each machining: equal ones in a row share a line."""
        kinds = {}
        for i, w in enumerate(self.works):
            face = self._entry(w)
            place = self._place(w, face)
            kinds.setdefault((w.what, face, self._measure(w, face), place[0][0], place[1][0]), []).append((i, w, place))

        def lines(group, fixed):
            out = {}
            for d in group:
                v = d[2][fixed][1]
                out.setdefault(None if v is None else round(v, 1), []).append(d)
            return list(out.values())
        table, letters = [], {}
        for (what, face, measure, *_), group in kinds.items():
            for same in min(lines(group, 1), lines(group, 0), key=len):
                n = len(table)
                letter = chr(97 + n % 26) + (str(n // 26) if n >= 26 else '')
                where = []
                for k in (0, 1):
                    at = sorted({round(d[2][k][1], 1) for d in same if d[2][k][1] is not None})
                    where.append(' / '.join(map(num, at)) + f' mm {same[0][2][k][0]}' if at else same[0][2][k][0])
                letters |= {d[0]: letter for d in same}
                table.append(dict(letter=letter, count=len(same), what=what, add=same[0][1].add, face=face, measure=measure, place=', '.join(where),
                                  mates=list(dict.fromkeys(d[1].mate for d in same if d[1].mate))))
        return table, letters

    def _view(self, face, letters):
        side = FACES[face]
        items, marks = [], (set(), set())
        body = self._rect(face, self.body)
        frame = [self.size[a] for a, _ in AXES_OF[face]]
        for k in (0, 1):
            marks[k].update((0., frame[k], body[k], body[k] + body[k + 2]))
        for i, w in enumerate(self.works):
            shown = side in w.open or (w.add and face not in 'AB')
            if face in 'AB' and not shown:
                continue
            r = self._rect(face, w)
            item = dict(letter=letters[i], add=w.add, hidden=not shown, **dict(zip('xywh', (round(v, 2) for v in r))))
            if w.shape == 'hole' and w.axis == side[0]:
                item['circle'] = True
            elif w.shape == 'prism' and w.axis == side[0]:
                item['points'] = [[round(v, 2) for v in self._on(face, p)] for p in w.points]
            items.append(item)
            if shown:
                for k in (0, 1):
                    marks[k].update((r[k] + r[k + 2] / 2,) if item.get('circle') else (r[k], r[k] + r[k + 2]))
        return dict(face=face, width=round(frame[0], 2), height=round(frame[1], 2), body=[round(v, 2) for v in body], round=self.round and face in 'AB',
                    items=items, marks=[sorted({round(v, 1) + 0. for v in m}) for m in marks])

    def as_dict(self):
        table, letters = self._table()
        # a face is drawn when something is marked on it; the first one always, for the shape
        faces = [f for f, side in FACES.items() if f == '1' or any(side in w.open for w in self.works)]
        return dict(size=[round(v, 1) for v in self.size], round=self.round, ends=list(self.ends), works=table, views=[self._view(f, letters) for f in faces])


def variants(pieces):
    """Pieces of one line of the cut list, split by what has to be worked on them.

    ``pieces`` are (module id, full name, piece); mirror images are different pieces and are said so."""
    found = {}
    for module, name, piece in pieces:
        d = Drawing(piece)
        key, mirror = d.signatures()
        found.setdefault(key, dict(drawing=d, mirror=mirror, parts=[]))['parts'].append(dict(module=module, name=name))
    keys = list(found)
    return [dict(count=len(e['parts']), parts=e['parts'], mirror_of=next((j for j in range(i) if keys[j] == e['mirror']), None), **e['drawing'].as_dict())
            for i, e in enumerate(found.values())]
