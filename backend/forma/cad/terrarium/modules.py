"""The components that can be stacked. ``MODULES`` is the registry: a new one is one class.

``defaults`` is what the UI starts from when the component is added.
"""
from .equipment import EquipmentFitter
from .frame import Frame
from .geometry import Assembly, Box, Piece
from .interior import Drawers, ElectronicsBay, Shelves
from .panels import SidePanels
from .tub import TubFitter


class ModuleBuilder:
    id = ''
    label = ''
    hint = ''
    rails: tuple = ('bottom', 'top')
    features: tuple = ()           # editor sections: sides, lip, shelves, drawers, electronics, equipment
    defaults: dict = {}

    def __init__(self, module, frame_settings, opening=0.):
        self.m, self.opening = module, opening
        self.out = Assembly()
        self.frame = Frame(module, frame_settings, self.out, self.rails)

    def build(self, beams=()):
        self.frame.build(beams)
        self.fill()
        return self.out

    def fill(self):
        SidePanels(self.frame, self.m.sides, self.opening).build()


class HabitatModule(ModuleBuilder):
    id, label, hint = 'habitat', 'Vano terrario', 'Il piano abitato: finestre, frontalino, piani interni, luci e sensori'
    features = ('sides', 'bands', 'lip', 'tub', 'shelves', 'equipment')
    defaults = dict(width=800, depth=450, height=450, lip_height=60, sides=dict(
        front=dict(fill='sliding'), back=dict(fill='wood'), left=dict(fill='glass'), right=dict(fill='glass'),
        bottom=dict(fill='wood'), top=dict(fill='open')))

    def fill(self):
        m, f = self.m, self.frame
        lip = self._lip(m.lip_height) if m.lip_height else 0.
        panels = SidePanels(f, m.sides, self.opening, lip, bands=True)
        tub = TubFitter(f, panels, m.tub, self.opening) if m.tub else None
        panels.build()
        shelves = Shelves(f, panels).build(m.shelves)
        if tub:
            tub.build()
        EquipmentFitter(f, panels, shelves).build(m.equipment)

    def _lip(self, height):
        """Board above the front bottom rail that holds the substrate back."""
        f, m = self.frame, self.m
        z0, z1 = f.z_open
        if height < 20 or height > (z1 - z0) - 80:
            raise ValueError(f'{f.title}: frontalino da {height:g} mm non valido (da 20 a {max(20, z1 - z0 - 80):.0f} mm, oppure 0 per toglierlo).')
        board = f.out.add(Piece('Frontalino', 'lip', Box.of((f.p, f.W - f.p), (0, f.p), (z0, z0 + height)),
                                'fir' if f.material.slotted else f.s.material))
        if f.material.slotted:
            f.out.buy('Angolare metallico con viti', 2)
        else:
            f.join(board, (z0 + 2, z0 + height - f.groove - 1))
        if m.lip_vents:
            from .geometry import Drill
            n = max(2, min(20, int((f.W - 2 * f.p) / 40)))
            pitch = (f.W - 2 * f.p) / n
            z = z0 + height - f.groove - 11
            if z - 5 < z0 + 2:
                raise ValueError(f'{f.title}: frontalino troppo basso per i fori di aerazione (servono almeno {f.groove + 18:.0f} mm).')
            for i in range(n):
                board.cut(Drill(1, (f.p + pitch * (i + .5), -1, z), f.p + 2, 10, ('Foro di aerazione',)))
            f.out.buy('Retina a maglia fine per i fori di aerazione')
        return height


class DrawersModule(ModuleBuilder):
    id, label, hint = 'drawers', 'Base con cassettiera', 'Base portante con cassetti estraibili su guide di legno'
    features = ('sides', 'drawers')
    defaults = dict(width=800, depth=450, height=300, sides=dict(
        back=dict(fill='wood'), left=dict(fill='wood'), right=dict(fill='wood'), bottom=dict(fill='wood'), top=dict(fill='wood')),
        drawers=dict(rows=1, columns=2))

    def fill(self):
        panels = SidePanels(self.frame, self.m.sides, self.opening)
        panels.build(skip=('front',))
        Drawers(self.frame, panels, self.m.drawers, self.opening).build()


class ElectronicsModule(ModuleBuilder):
    id, label, hint = 'electronics', 'Vano elettronica', 'Vano asciutto per schede, alimentatori e cavi, con ventole e aerazione'
    features = ('sides', 'electronics', 'equipment')
    defaults = dict(width=800, depth=450, height=200, sides=dict(
        front=dict(fill='double_door', pane='acrylic'), back=dict(fill='wood'), left=dict(fill='wood'), right=dict(fill='wood'),
        bottom=dict(fill='wood'), top=dict(fill='wood')),
        equipment=[dict(type='controller', mount='floor', x=-120), dict(type='relay', mount='floor', x=0),
                   dict(type='power_supply', mount='floor', x=160)])

    def fill(self):
        f = self.frame
        panels = SidePanels(f, self.m.sides, self.opening)
        panels.build()
        plate = ElectronicsBay(f, self.m.electronics).build()
        EquipmentFitter(f, panels, plate=plate).build(self.m.equipment)


class LidModule(ModuleBuilder):
    id, label, hint = 'lid', 'Coperchio', 'Telaio basso che chiude la pila: rete, vetro o legno, con fori per lampade'
    rails = ('ring',)
    features = ('sides',)
    defaults = dict(width=800, depth=450, height=40, sides=dict(top=dict(fill='mesh')))

    def fill(self):
        SidePanels(self.frame, self.m.sides).horizontal('top')


class LegsModule(ModuleBuilder):
    id, label, hint = 'legs', 'Supporto con gambe', 'Telaio aperto con gambe, per alzare il terrario da terra'
    rails = ('top',)
    features = ('sides', 'low_shelf', 'equipment')
    defaults = dict(width=800, depth=450, height=400, sides=dict(top=dict(fill='wood')))

    def fill(self):
        f, m = self.frame, self.m
        panels = SidePanels(f, m.sides)
        panels.horizontal('top')
        shelf = f.low_shelf(m.low_shelf) if m.low_shelf else None
        if m.equipment:
            EquipmentFitter(f, panels, plate=shelf).build(m.equipment)


MODULES = {m.id: m for m in (DrawersModule, HabitatModule, ElectronicsModule, LidModule, LegsModule)}
