"""Cut list, shopping list, weight and instant drawing of a planned terrarium (no CAD)."""
from .drawing import variants
from .geometry import Box
from .materials import PANEL_MATERIALS, SEE_THROUGH, material
from .modules import MODULES

STOCK = {'frame': 'Telaio', 'sheet': 'Pannelli e cassetti', 'pane': 'Vetri, plexiglas e reti', 'printed': 'Da stampare'}
DEVICE_COLOR = '#d5dbe0'


def color(piece):
    return piece.color or (DEVICE_COLOR if piece.material == 'device' else material(piece.material).color)


def _stock(piece):
    if piece.material == 'printed':
        return 'printed'
    if piece.material in ('glass', 'acrylic', 'mesh'):
        return 'pane'
    return 'sheet' if piece.material in PANEL_MATERIALS else 'frame'


def _kind(name):
    """Name without the position, so that equal parts are one line of the list."""
    drop = {'anteriore', 'posteriore', 'sinistro', 'destro', 'sinistra', 'destra', 'superiore', 'inferiore', 'alto', 'basso', 'sx', 'dx', 'dietro', 'esterna', 'interna', '·'}
    return ' '.join(w for w in name.split() if w not in drop and not w.replace('.', '').isdigit())


class Report:
    def __init__(self, settings, stack):
        self.s, self.stack = settings, stack
        self.pieces = [(p, x) for p in stack.placed for x in p.assembly.pieces]

    def size(self):
        b = None
        for p in self.stack.placed:
            b = p.box if b is None else b.union(p.box)
        return dict(zip(('width', 'depth', 'height'), (round(v, 1) for v in (*b.size[:2], b.hi[2]))))      # feet included

    def _lines(self):
        """Lines of the cut list, each with its pieces: same stock, material and starting size."""
        rows = {}
        for p, x in self.pieces:
            if x.material == 'device':
                continue
            dims = tuple(round(v, 1) for v in sorted(x.blank.size, reverse=True))
            rows.setdefault((_stock(x), x.material, dims), []).append((p, x))
        out = []
        for (stock, mat, dims), group in rows.items():
            names = sorted({_kind(x.name) for _, x in group})
            out.append((dict(stock=stock, stock_label=STOCK[stock], material=material(mat).label, name=', '.join(names[:3]) + ('…' if len(names) > 3 else ''),
                             length=dims[0], width=dims[1], thickness=dims[2], count=len(group)), group))
        order = list(STOCK)
        return sorted(out, key=lambda t: (order.index(t[0]['stock']), t[0]['material'], -t[0]['length'], -t[0]['width']))

    def cut_list(self):
        return [row for row, _ in self._lines()]

    def workshop(self):
        """What is needed at the bench: the cut list with the drawing of every different piece."""
        return dict(size=self.size(), weight=self.weight(), hardware=self.hardware(), notes=self.notes(),
                    cut_list=[dict(row, variants=variants([(p.m.id, f'{p.title} · {x.name}', x) for p, x in group])) for row, group in self._lines()])

    def hardware(self):
        total = {}
        for p in self.stack.placed:
            for k, n in p.assembly.hardware.items():
                total[k] = total.get(k, 0) + n
        if self.stack.pins:
            st = self.s.stack
            total[f'Spinotto di centraggio Ø{st.diameter:g} × {st.length:g} mm'] = self.stack.pins
        return [dict(name=k, count=n) for k, n in sorted(total.items())]

    def weight(self):
        """Nominal kg: full blanks, so on the safe side; devices excluded."""
        kg = 0.
        for _, x in self.pieces:
            if x.material == 'device':
                continue
            m = material(x.material)
            w, d, h = x.blank.size
            kg += w * d * h * 1e-9 * m.density * m.solid * (.4 if m.slotted else 1)
        return round(kg, 1)

    def notes(self):
        out = list(self.stack.notes)
        for p in self.stack.placed:
            out += [n for n in p.assembly.notes if n not in out]
        return out

    def elevation(self):
        """Front view as rectangles, far to near: drawn at once, before the 3D is ready."""
        rows = []
        for p, x in self.pieces:
            b = Box(x.blank.lo, x.blank.hi).moved((p.x, p.y, p.z))
            rows.append((b.lo[1], dict(module=p.m.id, role=x.role, x=round(b.lo[0], 1), z=round(b.lo[2], 1), w=round(b.size[0], 1),
                                       h=round(b.size[2], 1), color=color(x), opacity=SEE_THROUGH.get(x.material, 1.))))
        return [r for _, r in sorted(rows, key=lambda t: -t[0])]

    def as_dict(self):
        return dict(size=self.size(), weight=self.weight(), part_count=len(self.pieces),
                    modules=[dict(id=p.m.id, kind=p.m.kind, label=p.title, kind_label=MODULES[p.m.kind].label, x=p.x, y=p.y, z=p.z,
                                  width=p.m.width, depth=p.m.depth, height=p.m.height) for p in self.stack.placed],
                    cut_list=self.cut_list(), hardware=self.hardware(), elevation=self.elevation(), notes=self.notes())
