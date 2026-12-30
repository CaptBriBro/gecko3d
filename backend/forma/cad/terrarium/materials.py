"""Materials of frames and panels: look, density and allowed joints."""
from dataclasses import dataclass

WOOD_JOINTS = ('mortise_tenon', 'dowel', 'half_lap', 'screw', 'bracket')


@dataclass(frozen=True)
class Material:
    id: str
    label: str
    color: str
    density: float                 # kg/m³, nominal
    joints: tuple = ()             # frame joints it can be worked with (frame materials only)
    hint: str = ''
    slotted: bool = False          # extrusion with native slots
    solid: float = 1.              # share of the section that is material


FRAME_MATERIALS = {m.id: m for m in (
    Material('fir', 'Abete', '#dcb984', 450, WOOD_JOINTS, 'Leggero ed economico; va verniciato contro l’umidità.'),
    Material('pine', 'Pino', '#d9a868', 520, WOOD_JOINTS, 'Facile da lavorare, venatura marcata.'),
    Material('beech', 'Faggio', '#cf9f72', 720, WOOD_JOINTS, 'Duro e regolare: ottimo per tenoni e spine.'),
    Material('oak', 'Rovere', '#a97b4a', 720, WOOD_JOINTS, 'Robusto e resistente, più pesante.'),
    Material('plywood', 'Multistrato di betulla', '#e2c79b', 680, WOOD_JOINTS, 'Stabile con l’umidità, bordi a vista.'),
    Material('aluminium', 'Profilo di alluminio con cave', '#b9c2ca', 2700, ('bracket',),
             'Profilo quadro: i pannelli entrano nelle cave, montaggio con angolari.', slotted=True),
    Material('printed', 'Stampa 3D', '#7fa8a0', 1240, WOOD_JOINTS, 'Pezzi da stampare: quelli più grandi della stampante vengono divisi e uniti con spine.'),
)}

PANEL_MATERIALS = {m.id: m for m in (
    Material('glass', 'Vetro', '#a9d9e6', 2500),
    Material('acrylic', 'Plexiglas', '#c4e4f2', 1190),
    Material('wood', 'Pannello di legno', '#c89b62', 680),
    Material('mesh', 'Rete metallica', '#6d7780', 7850, solid=.35),
)}
PANEL_THICKNESS = {'glass': 4., 'acrylic': 4., 'wood': 6., 'mesh': 2.}
BOUGHT = ('glass', 'mesh')              # never made here
SEE_THROUGH = {'glass': .28, 'acrylic': .32, 'mesh': .75}


def material(mid):
    return FRAME_MATERIALS.get(mid) or PANEL_MATERIALS[mid]
