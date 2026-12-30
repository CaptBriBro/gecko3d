"""Catalogue of real parts: every measure that shapes a printed seat, with its source.

``nominal`` lists the measures that no data sheet we read states: usual values of the trade,
to be checked with a caliper before printing. All of them can be replaced by the user.
"""
from dataclasses import dataclass, field

FIELDS = {
    'length': 'Lunghezza corpo', 'width': 'Larghezza corpo', 'ear_z': 'Dal fondo alle alette', 'ears': 'Larghezza totale con alette', 'ear_t': 'Spessore alette',
    'case': 'Altezza cassa', 'total': 'Altezza totale con squadretta', 'shaft_x': 'Asse dal bordo vicino', 'hole_x': 'Interasse fori, lungo', 'hole_y': 'Interasse fori, corto (0 = un foro per lato)',
    'pilot': 'Foro per la vite', 'horn_len': 'Lunghezza squadretta', 'horn_w': 'Larghezza squadretta', 'horn_t': 'Spessore squadretta', 'horn_screw': 'Fori della squadretta',
    'diameter': 'Diametro', 'height': 'Altezza', 'shaft_d': 'Diametro albero', 'shaft_flat': 'Spessore albero ai piani', 'shaft_len': 'Lunghezza albero', 'offset': 'Albero fuori centro',
    'pattern': 'Interasse fori', 'hole': 'Diametro fori', 'boss': 'Diametro centraggio', 'hole_a': 'Interasse fori, lungo', 'hole_b': 'Interasse fori, corto',
    'torque': 'Coppia di stallo (kg·cm)', 'weight': 'Peso (g)', 'propeller': 'Diametro elica usuale'}


@dataclass(frozen=True)
class Real:
    id: str
    kind: str                    # servo, stepper, brushless, coreless, board, battery, fc
    label: str
    measures: dict
    nominal: tuple = ()
    sources: tuple = ()
    hint: str = ''
    color: str = '#3a4350'


MG = 'https://people.ece.cornell.edu/land/courses/ece4760/FinalProjects/f2017/kmv48_rp625/kmv48_rp625/kmv48_rp625/MG996RTowerPro.pdf'
DS = 'https://hajim.rochester.edu/me/sites/kelley/me240/DS3235-270_datasheet.pdf'
ESPB = 'https://www.espboards.dev/esp32/'
_micro = dict(horn_len=32., horn_w=7., horn_t=2., horn_screw=1.8, pilot=1.7, hole_y=0.)
_std = dict(horn_len=38., horn_w=9., horn_t=2.5, horn_screw=2.2, pilot=3.2, hole_x=49.5, hole_y=10., shaft_x=10.)
_horn = ('horn_len', 'horn_w', 'horn_t', 'horn_screw', 'pilot', 'shaft_x', 'ear_t')

PARTS = {p.id: p for p in (
    Real('sg90', 'servo', 'SG90 · micro servo 9 g', dict(length=22.2, width=11.8, ear_z=16., ears=32.2, ear_t=2.5, case=22.7, total=31., shaft_x=5.9, hole_x=27.5, torque=1.8, weight=9., **_micro),
         _horn + ('case', 'hole_x', 'hole_y'), ('https://www.brain.rcast.u-tokyo.ac.jp/aad/wp-content/uploads/2024/12/SG90_a.pdf',), 'Ingranaggi in plastica: robot piccoli e leggeri.', '#2f6fd0'),
    Real('mg90s', 'servo', 'MG90S · micro servo in metallo', dict(length=22.5, width=12., ear_z=18.5, ears=32.5, ear_t=2.5, case=22.8, total=35.5, shaft_x=6., hole_x=27.5, torque=2.2, weight=13.4, **_micro),
         _horn + ('case', 'hole_x', 'hole_y', 'ear_z'), ('https://w3.braude.ac.il/wp-content/uploads/2021/03/MG90.pdf',), 'Come l’SG90 ma più robusto: adatto alle zampe.', '#7a4fc0'),
    Real('mg996r', 'servo', 'MG996R · servo standard', dict(length=40.7, width=20., ear_z=26.6, ears=53.6, ear_t=2.6, case=36.6, total=47.6, torque=9.4, weight=55., **_std),
         _horn + ('hole_x', 'hole_y'), (MG,), 'Per bracci e zampe medie.', '#2b2f36'),
    Real('ds3235', 'servo', 'DS3235 · servo da 35 kg', dict(length=40., width=20., ear_z=27.7, ears=54.5, ear_t=2.6, case=40.4, total=48.5, torque=29., weight=60., **_std),
         _horn + ('total',), (DS,), 'Molto forte: spalla dei bracci grandi.', '#1f86c8'),
    Real('28byj48', 'stepper', '28BYJ-48 · passo-passo piccolo', dict(diameter=28., height=19., shaft_d=5., shaft_flat=3., shaft_len=10., offset=8., pattern=35., hole=4.2, boss=9., torque=.35, weight=35.),
         ('boss', 'weight'), ('https://wiki.52pi.com/images/3/3a/Stepper-Motor-28BJY-48-Datasheet.pdf',), 'Lento e preciso, gira senza limiti.', '#c9ced4'),
    Real('nema17', 'stepper', 'NEMA 17 · passo-passo', dict(length=42.3, height=40., shaft_d=5., shaft_flat=4.5, shaft_len=24., offset=0., pattern=31., hole=3.2, boss=22., torque=4., weight=280.),
         ('length', 'height', 'shaft_flat', 'shaft_len', 'torque', 'weight'), ('https://www.reprap.org/wiki/NEMA_Motor',), 'Forte e preciso. L’altezza cambia da modello a modello.', '#2b2f36'),
    Real('m1404', 'brushless', 'Motore 1404 · per eliche da 3 pollici', dict(diameter=19.9, height=11., shaft_len=7.4, shaft_d=1.5, pattern=9., hole=2.2, boss=5., weight=9.1, propeller=76.),
         ('height', 'shaft_len', 'shaft_d', 'boss', 'propeller'), ('https://shop.iflight.com/xing2-1404-toothpick-ultralight-build-unibell-pro1482',), 'Droni leggeri.', '#d04848'),
    Real('m2207', 'brushless', 'Motore 2207 · per eliche da 5 pollici', dict(diameter=29., height=19.25, shaft_len=13.5, shaft_d=5., pattern=16., hole=3.2, boss=8., weight=30.5, propeller=129.),
         ('boss', 'propeller'), ('https://shop.iflight.com/XING2-2207-4S-6S-FPV-Motor-Unibell-Black-for-Nazgul-Evoque-F5-pro1610',), 'La misura più comune.', '#d04848'),
    Real('m2306', 'brushless', 'Motore 2306 · per eliche da 5 pollici', dict(diameter=30., height=18.7, shaft_len=13.5, shaft_d=5., pattern=16., hole=3.2, boss=8., weight=32.5, propeller=129.),
         ('boss', 'propeller'), ('https://shop.iflight.com/xing2-2306-4s-6s-fpv-motor-unibell-pro1465',), 'Simile al 2207.', '#d04848'),
    Real('m8520', 'coreless', 'Motore 8520 · motorino a spazzole', dict(diameter=8.5, height=20., shaft_len=5., shaft_d=1., weight=5., propeller=55.),
         ('diameter', 'height', 'shaft_len', 'shaft_d', 'weight', 'propeller'), (), 'Droni minuscoli, si infila a pressione.', '#c9ced4'),
    Real('esp32_c3', 'board', 'ESP32-C3 SuperMini', dict(length=22.52, width=18., height=5., weight=3.), ('height', 'weight'), (ESPB + 'esp32-c3-super-mini/',), '', '#22262c'),
    Real('esp32_devkit', 'board', 'ESP32 DevKit V1 (30 pin)', dict(length=51.45, width=28.33, height=8., weight=10.), ('height', 'weight'), (ESPB + 'esp32doit-devkit-v1/',), '', '#22262c'),
    Real('pca9685', 'board', 'PCA9685 · 16 servi', dict(length=62.23, width=25.4, height=12., hole_a=55.88, hole_b=19.05, hole=2.5, weight=9.), ('height',),
         ('https://www.adafruit.com/product/815', 'https://github.com/adafruit/Adafruit-16-Channel-PWM-Servo-Driver-PCB'), 'Comanda fino a 16 servi con due fili.', '#1d4f8a'),
    Real('fc30', 'fc', 'Scheda di volo 30,5 × 30,5', dict(length=37., width=37., height=8., pattern=30.5, hole=3.2, weight=10.), ('length', 'width', 'height', 'hole', 'weight'),
         ('https://racedayquads.com/products/neutronrc-at32f435-2-6s-20x20-30x30-flight-controller',), '', '#1c7a52'),
    Real('fc20', 'fc', 'Scheda di volo 20 × 20', dict(length=28., width=28., height=8., pattern=20., hole=2.2, weight=6.), ('length', 'width', 'height', 'weight'),
         ('https://www.getfpv.com/fettec-g4-35a-aio-flight-controller.html',), '', '#1c7a52'),
    Real('lipo_small', 'battery', 'Batteria LiPo 2S 450 mAh', dict(length=55., width=30., height=13., weight=28.), ('length', 'width', 'height', 'weight'), (), 'Misura la tua: cambiano molto.', '#e0a030'),
    Real('lipo_mid', 'battery', 'Batteria LiPo 2S 2200 mAh', dict(length=105., width=34., height=17., weight=120.), ('length', 'width', 'height', 'weight'), (), 'Misura la tua: cambiano molto.', '#e0a030'),
    Real('lipo_fpv', 'battery', 'Batteria LiPo 4S 1500 mAh', dict(length=75., width=36., height=33., weight=175.), ('length', 'width', 'height', 'weight'), (), 'Misura la tua: cambiano molto.', '#e0a030'),
)}

SERVO = ('servo',)
SLOTS = {   # slot: (label, kinds, default)
    'arm': {'base': ('Rotazione della base', ('servo', 'stepper'), 'mg996r'), 'shoulder': ('Spalla', SERVO, 'mg996r'), 'elbow': ('Gomito', SERVO, 'mg996r'), 'wrist': ('Polso', SERVO, 'mg90s'), 'grip': ('Pinza', SERVO, 'mg90s')},
    'turntable': {'motor': ('Motore', ('servo', 'stepper'), '28byj48')},
    'walker': {'servo': ('Servi delle zampe', SERVO, 'mg90s'), 'battery': ('Batteria', ('battery',), 'lipo_small')},
    'drone': {'motor': ('Motori', ('brushless', 'coreless'), 'm2207'), 'fc': ('Scheda di volo', ('fc',), 'fc30'), 'battery': ('Batteria', ('battery',), 'lipo_fpv')},
}
BOARDS = {'arm': [], 'turntable': [], 'walker': ['esp32_c3', 'pca9685'], 'drone': []}


class Got:
    """A chosen part: measures as attributes, the user's first."""
    def __init__(self, choice):
        self.real = PARTS[choice.model]
        self.m = {**self.real.measures, **choice.measures}
        self.kind, self.label, self.color = self.real.kind, self.real.label.split(' · ')[0], self.real.color
        self.unsure = [k for k in self.real.nominal if k not in choice.measures and k not in ('torque', 'weight', 'propeller', 'height') and self.m[k]]

    def __getattr__(self, k):
        try:
            return self.__dict__['m'][k]
        except KeyError:
            raise AttributeError(k)


def chosen(c, slot):
    from ...domain.robot import RealPart
    return Got(c.parts.get(slot) or RealPart(model=SLOTS[c.model][slot][2]))


def boards(c):
    from ...domain.robot import RealPart
    return [Got(b) for b in (c.boards if c.boards is not None else [RealPart(model=b) for b in BOARDS[c.model]])]


def check(c):
    slots = SLOTS[c.model]
    for slot, p in [*c.parts.items(), *(('scheda', b) for b in c.boards or [])]:
        if slot != 'scheda' and slot not in slots:
            continue                                          # kept while the user switches between models
        real, kinds = PARTS.get(p.model), ('board',) if slot == 'scheda' else slots[slot][1]
        if real is None or real.kind not in kinds:
            raise ValueError(f'«{p.model}» non è adatto a «{slot if slot == "scheda" else slots[slot][0]}»')
        for k, v in p.measures.items():
            if k not in real.measures:
                raise ValueError(f'{real.label}: misura «{k}» sconosciuta')
            if v <= 0 and k not in ('hole_y', 'offset'):
                raise ValueError(f'{real.label}: «{FIELDS[k]}» deve essere maggiore di zero')
        m = {**real.measures, **p.measures}
        if real.kind == 'servo' and not (m['ears'] > m['length'] and m['total'] > m['ear_z'] + m['ear_t'] + m['horn_t'] and m['shaft_x'] < m['length'] / 1.5 and m['length'] < m['hole_x'] < m['ears'] and m['hole_y'] < m['width'] and m['case'] > m['ear_z']):
            raise ValueError(f'{real.label}: le misure non tornano tra loro. Ricontrolla alette, fori e altezze')
