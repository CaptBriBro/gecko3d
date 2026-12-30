"""Stacks modules: positions, support beams under smaller modules, alignment pins."""
from .geometry import Box, Drill
from .feet import Feet
from .modules import MODULES

PIN = ('Foro per lo spinotto, dopo l’incollaggio',)
ALIGN = {'left': 0., 'front': 0., 'center': .5, 'right': 1., 'back': 1.}


class Placed:
    """A module with its place in the terrarium."""

    def __init__(self, module, frame):
        self.m, self.frame = module, frame
        self.x = self.y = self.z = 0.
        self.assembly = None

    @property
    def title(self):
        return self.m.label or MODULES[self.m.kind].label

    @property
    def box(self):
        return Box.of((self.x, self.x + self.m.width), (self.y, self.y + self.m.depth), (self.z, self.z + self.m.height))

    @property
    def top(self):
        return self.z + self.m.height


class Stack:
    def __init__(self, settings):
        self.s = settings
        self.notes, self.pins = [], 0
        self.placed = [Placed(m, m.frame or settings.frame) for m in settings.modules]
        self.by_id = {p.m.id: p for p in self.placed}
        self._positions()
        self._check()

    # -- positions -------------------------------------------------------
    def _positions(self):
        cursor = 0.
        towers = []
        for p in self.placed:
            if p.m.on is None:
                towers.append([p])
                p.x, p.y, p.z = p.m.offset_x, p.m.offset_y, Feet.height(p.m)
            else:
                base = self.by_id[p.m.on]
                p.x = base.x + (base.m.width - p.m.width) * ALIGN[p.m.align_x] + p.m.offset_x
                p.y = base.y + (base.m.depth - p.m.depth) * ALIGN[p.m.align_y] + p.m.offset_y
                p.z = base.top
                next(t for t in towers if base in t).append(p)
        for tower in towers:           # towers on the floor stand side by side
            lo = min(p.x for p in tower) - tower[0].m.offset_x
            for p in tower:
                p.x += cursor - lo
            cursor = max(p.x + p.m.width for p in tower)

    def below(self, p):
        return [q for q in self.placed if abs(q.top - p.z) < .01 and p.m.on is not None
                and q.x < p.box.hi[0] - .01 and p.x < q.box.hi[0] - .01 and q.y < p.box.hi[1] - .01 and p.y < q.box.hi[1] - .01]

    def _check(self):
        for i, a in enumerate(self.placed):
            for b in self.placed[:i]:
                if a.box.hits(b.box, .01):
                    raise ValueError(f'«{a.title}» e «{b.title}» occupano lo stesso spazio: cambia allineamento, misure o spostamento.')
        for p in self.placed:
            if p.m.on is None:
                continue
            area = 0.
            for q in self.below(p):
                area += (min(p.box.hi[0], q.box.hi[0]) - max(p.x, q.x)) * (min(p.box.hi[1], q.box.hi[1]) - max(p.y, q.y))
            share = area / (p.m.width * p.m.depth)
            if share < .7:
                raise ValueError(f'«{p.title}» appoggia solo per il {share * 100:.0f}% della base: non è stabile. Riducilo o spostalo.')
            if share < .999:
                self.notes.append(f'⚠ «{p.title}» sporge dal modulo sotto ({share * 100:.0f}% appoggiato): fissa i moduli con viti.')

    # -- load paths ------------------------------------------------------
    def beams(self, base):
        """Extra cross members of ``base`` under the sides of the modules it carries (local X ranges)."""
        p, W = base.frame.post, base.m.width
        taken, extra = [(0., p), (W - p, W)], []
        for q in self.placed:
            if base not in self.below(q):
                continue
            qp = q.frame.post
            for x0 in (q.x - base.x, q.x - base.x + q.m.width - qp):
                x1 = x0 + qp
                if x1 <= 0 or x0 >= W:
                    continue           # carried by the neighbour
                if sum(max(0., min(x1, b) - max(x0, a)) for a, b in taken) >= .4 * min(qp, x1, W - x0):
                    continue
                for a, b in taken:     # keep clear of the members already there
                    if x0 < b + 1 and a < x1 + 1:
                        x0 = b + 1 if (a + b) < (x0 + x1) else a - 1 - qp
                        x1 = x0 + qp
                if any(x0 < b and a < x1 for a, b in taken):
                    self.notes.append(f'⚠ Sotto «{q.title}» non c’è spazio per una traversa di sostegno: allinealo a un montante.')
                    continue
                taken.append((x0, x1))
                extra.append((x0, x1))
        return sorted(extra)

    # -- build -----------------------------------------------------------
    def build(self):
        for p in self.placed:
            beams = self.beams(p)
            named = p.m if p.m.label else p.m.model_copy(update=dict(label=MODULES[p.m.kind].label))
            p.assembly = MODULES[p.m.kind](named, p.frame, self.s.opening).build(beams)
            if p.m.on is None and p.m.feet != 'none':
                Feet(p).build()
            for piece in p.assembly.pieces:
                piece.module = p.m.id
            if beams:
                self.notes.append(f'«{p.title}»: aggiunte {len(beams)} traverse di sostegno sotto i moduli più piccoli.' if len(beams) > 1
                                  else f'«{p.title}»: aggiunta una traversa di sostegno sotto il modulo più piccolo.')
        if self.s.stack.pins:
            self._pins()
        return self

    def _pins(self):
        """Blind holes for loose pins where a post stands on solid wood."""
        s = self.s.stack
        d, depth = s.diameter + s.clearance, s.length / 2 + 1
        for q in self.placed:
            for post in (x for x in q.assembly.pieces if x.role == 'post'):
                cx, cy = post.box.center[0] + q.x, post.box.center[1] + q.y
                if d + 6 > q.frame.post:
                    raise ValueError(f'Spinotti Ø{s.diameter:g} troppo grandi per montanti da {q.frame.post:g} mm.')
                for base in self.below(q):
                    foot = Box.of((cx - d / 2 - 2, cx + d / 2 + 2), (cy - d / 2 - 2, cy + d / 2 + 2), (base.top - depth, base.top)).moved((-base.x, -base.y, -base.z))
                    hosts = [x for x in base.assembly.pieces if x.role in ('post', 'rail', 'beam')
                             and all(a <= b + .01 for a, b in zip(x.box.lo, foot.lo)) and all(a >= b - .01 for a, b in zip(x.box.hi, foot.hi))]
                    if not hosts:
                        continue
                    local = (cx - base.x, cy - base.y, base.m.height - depth)
                    self._drill(base, Drill(2, local, depth + 1, d, PIN))
                    self._drill(q, Drill(2, (cx - q.x, cy - q.y, -1), depth + 1, d, PIN))
                    self.pins += 1

    @staticmethod
    def _drill(p, tool):
        for piece in p.assembly.pieces:       # drilled after gluing: tenons inside the post included
            if piece.role in ('post', 'rail', 'beam', 'batten', 'lip'):
                piece.cut(tool)
