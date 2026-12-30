"""Printed fitting that carries a tube through a wall: flanged sleeve from inside, locking ring outside."""
from .geometry import Piece


class PortFitter:
    WALL, FLANGE, RING, PLAY = 2.5, 3., 6., .4

    def __init__(self, frame, fitter):
        self.f, self.fitter = frame, fitter

    def build(self, i, item, name, dev, bore, sticks_out):
        """``bore``: free diameter; ``sticks_out``: sleeve left outside for the tube to slide on."""
        f = self.f
        sleeve = bore + 2 * self.WALL
        flange = bore + dev.rim
        s = self.fitter._surface(item, flange)
        u, v = sum(s.u) / 2 + item.x, sum(s.v) / 2 + item.y
        if abs(item.x) + flange / 2 > (s.u[1] - s.u[0]) / 2 or abs(item.y) + flange / 2 > (s.v[1] - s.v[0]) / 2:
            raise ValueError(f'{f.title}: «{name}» con flangia Ø{flange:g} mm esce dalla parete ({s.u[1] - s.u[0]:.0f} × {s.v[1] - s.v[0]:.0f} mm).')
        if sticks_out < self.RING + 6:
            raise ValueError(f'{f.title}: «{name}» deve sporgere almeno {self.RING + 6:g} mm, per l’anello e il tubo.')
        wall = s.support.box.size[s.normal]
        square = (u - flange / 2, u + flange / 2), (v - flange / 2, v + flange / 2)
        s.support.cut(s.drill(u, v, -wall - 1, 1, sleeve + self.PLAY))
        body = f.out.add(Piece(f'{name} {i}', 'port', s.box(*square, (0, self.FLANGE)), 'printed', round_axis=s.normal))
        body.adds.append(s.drill(u, v, -wall - sticks_out, 1, sleeve))
        body.cuts.append(s.drill(u, v, -wall - sticks_out - 1, self.FLANGE + 1, bore))
        ring = f.out.add(Piece(f'{name} {i} · anello', 'port', s.box(*square, (-wall - self.RING, -wall)), 'printed', round_axis=s.normal))
        ring.cuts.append(s.drill(u, v, -wall - self.RING - 1, -wall + 1, sleeve + self.PLAY))
        self.fitter.placed.append((body.name, body.box))
        f.out.buy('Guarnizione o silicone atossico per il raccordo')
        if s.support.material == 'glass':
            f.out.note('I fori nel vetro vanno chiesti al vetraio prima della tempra; con il plexiglas si fanno in casa.')
