"""Robots of the scene and their program: motors wired and tied to the joints, plus a sketch that moves them.

A servo at 90° puts its joint at ``centre`` (see cad/robot/models.py): the degrees of the sketch are those of the real servo.
"""
from __future__ import annotations

from ..cad.robot import joints
from ..domain.firmware import JointLink, SourceFile
from ..domain.models import Project
from . import commands
from .wiring import COLORS, WIRES, Wiring

SERVO = dict(sg90='servo_sg90', mg90s='servo_mg90s', mg996r='servo_mg996r', ds3235='servo_ds3235')
STEPPER = {'28byj48': 'stepper_28byj48', 'nema17': 'stepper_nema17'}
KV = dict(m1404=3800, m2207=1855, m2306=1700)
CELL = dict(m1404=(7.4, 8.), m2207=(14.8, 25.), m2306=(14.8, 25.))          # battery volts, A at full power (indicative)
AMPS = dict(sg90=.25, mg90s=.25, mg996r=.9, ds3235=.9)                         # A while moving


def connect(project: Project, group: str, sketch=True, controls=None):
    """The robot ``group`` with its motors in the circuit. An earlier connection of the same robot is replaced."""
    objects = [o for o in project.cad_objects if o.get('mechanical_group') == group and o.get('robot_rig')]
    if not objects:
        raise ValueError('Nella scena non trovo questo robot montato: aggiungilo con la disposizione «Montato».')
    recipe = objects[0].get('mechanical_recipe') or {}
    rig = joints({k: v for k, v in recipe.items() if k != 'replace_group'})
    if not rig['motors']:
        raise ValueError('Questo robot non ha motori da programmare.')
    w = Wiring(forget(project, group))
    before = {i.id for i in w.p.instances}
    if w.board is None:
        w.put('esp32c3_supermini')
    build = dict(arm=_arm, turntable=_turntable, walker=_walker, drone=_drone)[recipe.get('model', 'arm')]
    links, code = build(w, rig)
    for m, i in links:
        b = w.p.firmware.devices[i.id]
        b.drives = JointLink(group=group, joint=m['id'])
    if any(b.drives and b.drives.group != group for b in w.p.firmware.devices.values()):
        w.notes.append('Nel progetto ci sono più robot collegati alla stessa scheda: il programma di partenza muove solo quest’ultimo.')
    if sketch:
        w.p.firmware.files = [SourceFile(name='programma.ino', content=code), *(f for f in w.p.firmware.files if not f.name.endswith('.ino') and f.name != commands.HEADER)]
        if recipe.get('model') == 'walker':
            old = w.p.firmware.controls
            commands.write(w, controls or (old if old and old.group == group else commands.standard(group)))
        else:
            w.p.firmware.controls = None
    _bench(w, objects, before)
    return w.done(), w.notes


def forget(project: Project, group: str) -> Project:
    """Takes away the motors tied to the robot, and what only they were using."""
    p = project.model_copy(deep=True)
    if p.firmware is None:
        return p
    model = lambda i: (p.firmware.devices[i].model if i in p.firmware.devices else None)
    gone = {i for i, b in p.firmware.devices.items() if b.drives and b.drives.group == group}
    if not gone:
        return p
    touched = {e.instance_id for n in p.nets if any(e.instance_id in gone for e in n.endpoints) for e in n.endpoints} - gone

    def drop():
        for n in p.nets:
            n.endpoints = [e for e in n.endpoints if e.instance_id not in gone]
        p.nets = [n for n in p.nets if len(n.endpoints) > 1]
    drop()
    if any(model(i) == 'mosfet' for i in touched):               # its protection diode sits across the motor
        gone |= {i for i in touched if model(i) == 'diode' and not any(e.pin == '-' for n in p.nets if any(q.instance_id == i and q.pin == 'A' for q in n.endpoints) for e in n.endpoints)}
        drop()
    for i in touched:
        pins = {e.pin for n in p.nets for e in n.endpoints if e.instance_id == i}
        if (model(i) == 'pca9685' and not any(q.startswith('CH') for q in pins)) or (model(i) == 'mosfet' and 'D' not in pins):
            gone.add(i)
    drop()
    gone |= {i for i in touched if model(i) == 'power_supply' and '+' not in {e.pin for n in p.nets for e in n.endpoints if e.instance_id == i}}
    drop()
    p.instances = [i for i in p.instances if i.id not in gone]
    p.firmware.devices = {k: b for k, b in p.firmware.devices.items() if k not in gone}
    return p


def _bench(w, objects, before):
    """The new circuit goes behind the robot, which walks towards +X. Its motors are already drawn in the robot."""
    xs, ys = ([o['position'][k] for o in objects] for k in (0, 1))
    sizes = {c.id: c for c in w.p.components}
    new = [i for i in w.p.instances if i.id not in before]
    motor = lambda i: bool(w.p.firmware.devices[i.id].drives)
    x = min(xs) - 60
    for column in ([i for i in new if not motor(i)], [i for i in new if motor(i)]):
        if column:
            wide, y = max(sizes[i.component_id].width for i in column), min(ys)
            for i in column:
                c = sizes[i.component_id]
                i.x, i.y = round(x - wide / 2, 1), round(y + c.length / 2, 1)
                y += c.length + 12
            x -= wide + 40


# ---------------------------------------------------------------- wiring
def _supply(w, volts, amps, name):
    s = w.put('power_supply', dict(volts=volts, max_a=amps), name)
    w.rail('gnd', (s, '-'))
    w.notes.append(f'{name}: {f"{volts:g}".replace(".", ",")} V, almeno {amps:g} A, con il − in comune con la scheda.')
    return s


def _start(m):
    return dict(start=min(180., max(0., 90 + m['angle'] - m['centre'])))


def _servos(w, motors):
    """All servos on PCA9685 boards with their own 5 V supply: servo n is channel n % 16 of board n // 16."""
    need = sum(AMPS[m['part']] for m in motors)
    used = {w.p.firmware.devices[i.id].params.get('address', '0x40') for i in w.p.instances if w.model(i) == 'pca9685'}
    free = [a for a in (f'0x{k:02x}' for k in range(0x40, 0x48)) if a not in used]
    if len(motors) > 16 * len(free):
        raise ValueError('Ci sono già troppe schede PCA9685 in questo progetto: togli i robot che non usi dal circuito.')
    plus, out, card = _supply(w, 5., float(max(2, round(1.5 * need + .5))), 'Alimentatore servi'), [], None
    for n, m in enumerate(motors):
        if n % 16 == 0:
            card = w.put('pca9685', dict(address=free[n // 16]))
            w.rail('v33', (card, 'VCC'))
            w.rail('gnd', (card, 'GND'))
            for role in ('sda', 'scl'):
                w.to_gpio(w._bus(role), (card, role.upper()), name=role.upper())
            w.join('5 V servi', COLORS['vx'], (plus, '+'), (card, 'V+'))
        i = w.put(SERVO[m['part']], _start(m))
        i.label = f'Servo {m["id"]}'
        w.join('5 V servi', COLORS['vx'], (plus, '+'), (i, 'VCC'))
        w.rail('gnd', (i, 'GND'))
        w.join(f'Canale {n % 16} · {m["id"]}', WIRES[n % len(WIRES)], (card, f'CH{n % 16}'), (i, 'PWM'))
        out.append((m, i))
    mine = free[:(len(motors) + 15) // 16]
    names = ' e '.join(a.upper().replace('X', 'x') for a in mine)
    w.notes.append(f'{len(motors)} servi su {"una scheda PCA9685" if len(mine) == 1 else f"{len(mine)} schede PCA9685"}, indirizzo {names}.' + (' Per gli indirizzi oltre 0x40 salda i ponticelli A0, A1, A2 sulla scheda.' if mine != ['0x40'] else ''))
    return out, mine


def _wire(w):
    """Wire.begin() with the pins really used."""
    pins = [next(e.pin for n in w.p.nets if any(q.instance_id == c.id and q.pin == r for q in n.endpoints) for e in n.endpoints if e.instance_id == w.board.id).replace('GPIO', '')
            for c in [next(i for i in w.p.instances if w.model(i) == 'pca9685')] for r in ('SDA', 'SCL')]
    return f'Wire.begin({pins[0]}, {pins[1]});   // SDA, SCL'


def _base(w, m):
    """One motor under a rotating base -> (link, declarations, setup lines, blocking function ``giraBase``)."""
    if m['kind'] == 'servo':
        i, g = w.put(SERVO[m['part']], _start(m)), {'PWM': w.gpio(None, out=True)}
        i.label = f'Servo {m["id"]}'
        w.to_gpio(g['PWM'], (i, 'PWM'), name='Servo')
        w.rail('gnd', (i, 'GND'))
        if AMPS[m['part']] > .5:                                 # more than a USB port gives
            w.join('5 V servi', COLORS['vx'], (_supply(w, 5., 3., 'Alimentatore servi'), '+'), (i, 'VCC'))
        else:
            w.rail('v5', (i, 'VCC'))
        return (m, i), f'''#include <ESP32Servo.h>
Servo base;
float gradiBase = {_start(m)["start"]:g};
''', f'base.setPeriodHertz(50);\n  base.attach({g["PWM"]}, 500, 2400);   // impulsi a 0 e a 180 gradi\n  base.write(gradiBase);', '''// porta la base ai gradi chiesti (0-180), alla velocita' voluta in gradi al secondo
void giraBase(float gradi, float velocita) {
  while (fabs(gradi - gradiBase) > 0.5) {
    float passo = velocita * 0.02;
    gradiBase += constrain(gradi - gradiBase, -passo, passo);
    base.write((int)round(gradiBase));
    delay(20);
  }
}
'''
    i, g = w.add(STEPPER[m['part']])
    i.label = f'Motore {m["id"]}'
    if m['part'] == '28byj48':
        lib, n = f'''#include <AccelStepper.h>
// quattro fili verso la schedina ULN2003, scritti nell'ordine IN1, IN3, IN2, IN4
AccelStepper motore(AccelStepper::HALF4WIRE, {g["IN1"]}, {g["IN3"]}, {g["IN2"]}, {g["IN4"]});
const float PASSI_GIRO = 4096;       // mezzi passi per un giro dell'albero
''', 900
    else:
        lib, n = f'''#include <AccelStepper.h>
AccelStepper motore(AccelStepper::DRIVER, {g["STEP"]}, {g["DIR"]});   // STEP, DIR
const float PASSI_GIRO = 200;        // passi interi per un giro
''', 300
    return (m, i), lib, f'motore.setMaxSpeed({n});       // passi al secondo\n  motore.setAcceleration({n});   // piu\' basso = parte piu\' dolce', '''// porta la base ai gradi chiesti: puo' fare anche piu' giri
void giraBase(float gradi) {
  motore.moveTo(lround(gradi / 360 * PASSI_GIRO));
  motore.runToPosition();
}
'''


# ---------------------------------------------------------------- programs
HEAD = '''#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
'''
WRITE = '''const int US_0 = 500, US_180 = 2400;   // impulsi a 0 e a 180 gradi: se il tuo servo non fa tutta la corsa, cambiali
'''


def _arm(w, rig):
    base, rest = rig['motors'][0], rig['motors'][1:]
    if base['kind'] == 'servo':
        (links, cards), decl, setup, turn, names = _servos(w, rig['motors']), '', '', '', 'BASE, SPALLA, GOMITO, POLSO, PINZA'
    else:
        one, decl, setup, turn = _base(w, base)
        some, cards = _servos(w, rest)
        links, names = [one, *some], 'SPALLA, GOMITO, POLSO, PINZA'
        turn, setup = '\n' + turn, '\n  ' + setup
    motors = rig['motors'] if base['kind'] == 'servo' else rest
    n, servo = len(motors), base['kind'] == 'servo'
    pose = lambda b, *a: f'vai({", ".join(str(v) for v in ((90 + b, *a) if servo else a))}'
    go = lambda b, *a: (f'{pose(b, *a[:-1])}, {a[-1]});' if servo else f'giraBase({b}); {pose(b, *a[:-1])}, {a[-1]});')
    args = ('float base, ' if servo else '') + 'float spalla, float gomito, float polso, float pinza'
    code = f'''// Braccio robotico: prende un oggetto da una parte e lo posa dall'altra.
// Ogni snodo va da 0 a 180 gradi, a 90 e' dritto. La pinza e' chiusa a 90 e si apre andando verso 180.
{HEAD}{decl}
Adafruit_PWMServoDriver servi({cards[0]});
enum {{ {names}, QUANTI }};             // il numero e' anche il canale sulla PCA9685
{WRITE}float ora[QUANTI] = {{ {", ".join(f'{_start(m)["start"]:g}' for m in motors)} }};   // dove si trova ogni snodo

void scrivi(int servo, float gradi) {{
  gradi = constrain(gradi, 0, 180);
  ora[servo] = gradi;
  servi.writeMicroseconds(servo, US_0 + (US_180 - US_0) * gradi / 180);
}}

// muove tutti gli snodi insieme, in modo dolce, e arriva dopo "ms" millisecondi
void vai({args}, int ms) {{
  float arrivo[QUANTI] = {{ {'base, ' if servo else ''}spalla, gomito, polso, pinza }}, partenza[QUANTI];
  memcpy(partenza, ora, sizeof(ora));
  for (int t = 20; t <= ms; t += 20) {{
    float k = (1 - cos(PI * t / ms)) / 2;           // parte e si ferma piano
    for (int s = 0; s < QUANTI; s++) scrivi(s, partenza[s] + (arrivo[s] - partenza[s]) * k);
    delay(20);
  }}
}}
{turn}
void setup() {{
  Serial.begin(115200);
  {_wire(w)}
  servi.begin();
  servi.setPWMFreq(50);                             // i servi vogliono 50 impulsi al secondo{setup}
  Serial.println("Braccio pronto");
}}

void loop() {{
  Serial.println("Vado a prendere");
  {go(-50, 90, 60, 60, 130, 1200)}      // sopra l'oggetto, pinza aperta
  {go(-50, 55, 45, 70, 130, 900)}      // scende
  {go(-50, 55, 45, 70, 95, 500)}       // chiude la pinza
  {go(-50, 95, 60, 60, 95, 900)}       // solleva
  Serial.println("Vado a posare");
  {go(50, 95, 60, 60, 95, 1500)}       // gira
  {go(50, 55, 45, 70, 95, 900)}        // scende
  {go(50, 55, 45, 70, 130, 500)}       // apre
  {go(50, 95, 60, 60, 130, 900)}       // risale
}}
'''
    return links, code


def _turntable(w, rig):
    m = rig['motors'][0]
    one, decl, setup, turn = _base(w, m)
    body = '''  giraBase(20, 60);        // gradi, gradi al secondo
  delay(500);
  giraBase(160, 60);
  delay(500);''' if m['kind'] == 'servo' else '''  giraBase(360);           // un giro intero
  delay(1000);
  giraBase(90);            // torna indietro fino a un quarto di giro
  delay(1000);'''
    return [one], f'''// Base rotante
{decl}
{turn}
void setup() {{
  Serial.begin(115200);
  {setup}
}}

void loop() {{
  Serial.println("Giro");
{body}
}}
'''


def _walker(w, rig):
    g, (links, cards) = rig['gait'], _servos(w, rig['motors'])
    n, two = g['legs'], g['joints'] == 2
    crawl = n == 4 and not two                                # one leg at a time, with the weight moved to the other three
    groups, group = (4, '{ 3, 2, 0, 1 }') if crawl else (2, '{ ' + ', '.join('01' * (n // 2)) + ' }')
    start = ', '.join(f'{_start(m)["start"]:g}' for m in rig['motors'])
    knee = '''
  // la zampa ha due servi: l'anca oscilla e il ginocchio alza il piede
  scrivi(zampa * 2, 90 + degrees(anca));
  float seno = constrain(-z / TIBIA, -1, 1);
  scrivi(zampa * 2 + 1, 180 - degrees(asin(seno)));''' if two else '''
  // triangolo fra femore e tibia: teorema del coseno
  float r = sqrt(x * x + y * y) - ANCA;
  float lato = constrain(sqrt(r * r + z * z), fabs(TIBIA - FEMORE) + 1, FEMORE + TIBIA - 1);
  float femore = atan2(z, r) + acos((FEMORE * FEMORE + lato * lato - TIBIA * TIBIA) / (2 * FEMORE * lato));
  float ginocchio = acos((FEMORE * FEMORE + TIBIA * TIBIA - lato * lato) / (2 * FEMORE * TIBIA)) - PI;
  scrivi(zampa * 3, 90 + degrees(anca));
  scrivi(zampa * 3 + 1, 90 + degrees(femore));
  scrivi(zampa * 3 + 2, 180 + degrees(ginocchio));'''
    reach = g['hip'] + (g['tibia'] * .35 if two else g['femur'] * .95)
    high = round((g['tibia'] ** 2 - (g['tibia'] * .35) ** 2) ** .5 if two else g['tibia'] * .9)
    # the step stays inside what the hip may swing and the legs may reach
    from math import radians, tan
    step = round(min(.75 * reach * tan(radians(g['swing'])), 40.) * (.7 if crawl else 1))
    lean_call = '\n  float pesoX = 0, pesoY = 0;\n  if (!fermo) peso(pesoX, pesoY);' if crawl else ''
    lean = '''
const float SBILANCIO = 20;       // di quanto il corpo si sposta dalla parte opposta alla zampa che si alza
const float ARIA = 0.6;           // parte del turno in cui la zampa e' in aria: prima si sposta il peso''' if crawl else '''
const float ARIA = 1;             // parte del turno in cui le zampe sono in aria'''
    weight = '''
// con quattro zampe, prima di alzarne una bisogna portare il peso sulle altre tre
void peso(float &x, float &y) {
  int turno = (int)(fase * GRUPPI) % GRUPPI, prima = (turno + GRUPPI - 1) % GRUPPI;
  float t = fase * GRUPPI - turno;
  float k = t < 1 - ARIA ? (1 - cos(PI * t / (1 - ARIA))) / 2 : 1;
  x = y = 0;
  for (int z = 0; z < ZAMPE; z++) {
    float quanto = GRUPPO[z] == turno ? k : GRUPPO[z] == prima ? 1 - k : 0, angolo = TWO_PI * (z + 0.5) / ZAMPE;
    x -= SBILANCIO * quanto * cos(angolo);
    y -= SBILANCIO * quanto * sin(angolo);
  }
}
''' if crawl else ''
    actions = '\n'.join(f'void comando_{k}() {{ {v[3]} }}' for k, v in commands.WALK.items())
    code = f'''// Camminata per un robot a {n} zampe con {g['joints']} servi per zampa.
// Si muove quando riceve un comando: dal terminale, da un pulsante o dal Wi-Fi (vedi comandi.h).
{HEAD}#include "comandi.h"

// misure del robot disegnato, in millimetri
const int ZAMPE = {n}, SERVI = {len(rig['motors'])};
const float RAGGIO = {g['rad']:.1f};        // dal centro del corpo all'asse dell'anca
const float ANCA = {g['hip']:.1f};{'' if two else f"""
const float FEMORE = {g['femur']:.1f};"""}
const float TIBIA = {g['tibia']:.1f};

// come cammina: prova a cambiare questi numeri
const float ALTEZZA = {high};         // del corpo sopra i piedi
const float APERTURA = {reach:.0f};       // dall'anca al piede, in orizzontale
const float PASSO = {step};           // quanto avanza il piede
const float ALZATA = {12 if two else 18};          // quanto si alza il piede
const float DURATA = {'3200' if crawl else '700' if two else '1200'};        // millisecondi per un ciclo completo
const int GRUPPI = {groups};              // quanti gruppi di zampe si alzano a turno
const int GRUPPO[ZAMPE] = {group};{lean}

{chr(10).join(f"Adafruit_PWMServoDriver scheda{k}({a});" for k, a in enumerate(cards))}
Adafruit_PWMServoDriver *schede[] = {{ {", ".join(f"&scheda{k}" for k in range(len(cards)))} }};
{WRITE}float ora[SERVI] = {{ {start} }};

float avanti = 0, giro = 0;       // comando attuale, da -1 a 1
float andatura = 1;               // da 0.5 (piano) a 1.5 (svelto)
float fase = 0;                   // punto del ciclo, da 0 a 1

// il servo numero n sta sul canale n % 16 della scheda n / 16
void scrivi(int n, float gradi) {{
  gradi = constrain(gradi, 0, 180);
  ora[n] = gradi;
  schede[n / 16]->writeMicroseconds(n % 16, US_0 + (US_180 - US_0) * gradi / 180);
}}

// porta il piede nel punto x, y, z visto dall'anca (x verso l'esterno, z verso l'alto)
void piede(int zampa, float x, float y, float z) {{
  float anca = atan2(y, x);{knee}
}}

{weight}// posizione di ogni zampa in questo punto del ciclo
void passo() {{
  bool fermo = avanti == 0 && giro == 0;{lean_call}
  for (int k = 0; k < ZAMPE; k++) {{
    float angolo = TWO_PI * (k + 0.5) / ZAMPE;          // direzione della zampa: 0 = davanti
    float f = fase - (float)GRUPPO[k] / GRUPPI;
    f -= floor(f);
    float quota = 1.0 / GRUPPI, volo = quota * ARIA, corsa, alza = 0;
    float t = (f - quota + volo) / volo;                  // da 0 a 1 mentre e' in aria
    if (fermo) corsa = 0;
    else if (t >= 0 && t < 1) {{                          // in aria: torna avanti
      corsa = -cos(PI * t) / 2;
      alza = ALZATA * sin(PI * t);
    }} else {{                                            // a terra: spinge indietro
      float s = f - quota;
      corsa = 0.5 - (s - floor(s)) / (1 - volo);
    }}
    // spostamento del piede: tutto il corpo avanza e gira
    float r = RAGGIO + APERTURA;
    float dx = PASSO * corsa * (avanti - giro * sin(angolo));
    float dy = PASSO * corsa * giro * cos(angolo);
    float px = r * cos(angolo) + dx{', py' if not crawl else ' - pesoX, py'} = r * sin(angolo) + dy{' - pesoY' if crawl else ''};
    // dal corpo all'anca
    float x = px * cos(angolo) + py * sin(angolo) - RAGGIO;
    float y = -px * sin(angolo) + py * cos(angolo);
    piede(k, x, y, -ALTEZZA + alza);
  }}
}}

void setup() {{
  Serial.begin(115200);
  {_wire(w)}
  for (auto scheda : schede) {{
    scheda->begin();
    scheda->setPWMFreq(50);                         // i servi vogliono 50 impulsi al secondo
  }}
  passo();                                          // si mette in piedi
  delay(800);
  iniziaComandi();
  Serial.println("Pronto: aspetto un comando");
}}

// che cosa fa ogni comando: cambiale come vuoi
{actions}

void loop() {{
  leggiComandi();
  static unsigned long prima = millis();
  unsigned long adesso = millis();
  fase += andatura * (adesso - prima) / DURATA;
  fase -= floor(fase);
  prima = adesso;
  passo();
  delay(20);
}}
'''
    return links, code


def _drone(w, rig):
    motors, out = rig['motors'], []
    names = [f'{m["id"].split()[-1]}' for m in motors]
    if motors[0]['kind'] == 'coreless':
        _supply(w, 3.7, float(round(2.2 * len(motors))), 'Batteria 1S')
        pins = []
        for m in motors:
            i, g = w.add('motor_coreless', dict(volts=3.7))
            i.label = f'Motore {m["id"]}'
            out.append((m, i))
            pins.append(g['signal'])
        lines = f'''const int MOTORI[] = {{ {", ".join(map(str, pins))} }};      // un transistor per motore

void gas(int motore, float percento) {{
  analogWrite(MOTORI[motore], constrain(percento, 0, 100) * 255 / 100);
}}
'''
        setup, inc = '  for (int p : MOTORI) pinMode(p, OUTPUT);', ''
    else:
        v, a = CELL[motors[0]['part']]
        plus, pins = _supply(w, v, float(round(a * len(motors) * 1.2)), 'Batteria'), []
        for m in motors:
            i = w.put('esc_brushless', dict(kv=KV[m['part']], max_a=a))
            i.label = f'Motore {m["id"]}'
            g = w.gpio(None, out=True)
            w.join('Batteria +', COLORS['vx'], (plus, '+'), (i, '+'))
            w.rail('gnd', (i, '-'))
            w.to_gpio(g, (i, 'S'), name='Segnale ESC')
            out.append((m, i))
            pins.append(g)
        inc = '#include <ESP32Servo.h>\n'
        lines = f'''const int PIN[] = {{ {", ".join(map(str, pins))} }};         // segnale di ogni ESC
Servo esc[{len(pins)}];

void gas(int motore, float percento) {{
  esc[motore].writeMicroseconds(1000 + constrain(percento, 0, 100) * 10);
}}
'''
        setup = '''  for (int m = 0; m < QUANTI; m++) {
    esc[m].setPeriodHertz(50);
    esc[m].attach(PIN[m], 1000, 2000);
    gas(m, 0);                      // gli ESC partono solo se vedono il gas a zero
  }
  delay(2500);'''
    w.notes.append('Il programma prova i motori uno alla volta. Per volare serve una scheda di volo con il suo firmware: qui si simulano i motori, non il volo.')
    return out, f'''// Prova dei motori di un drone. SUL DRONE VERO TOGLI LE ELICHE prima di provare.
{inc}
const int QUANTI = {len(names)};
{lines}
void setup() {{
  Serial.begin(115200);
{setup}
  Serial.println("Motori pronti");
}}

void loop() {{
  for (int m = 0; m < QUANTI; m++) {{    // uno alla volta
    Serial.printf("Motore %d\\n", m + 1);
    gas(m, 15);
    delay(1500);
    gas(m, 0);
    delay(500);
  }}
  for (int p = 0; p <= 30; p++) {{        // tutti insieme, piano piano
    for (int m = 0; m < QUANTI; m++) gas(m, p);
    delay(60);
  }}
  delay(1500);
  for (int m = 0; m < QUANTI; m++) gas(m, 0);
  delay(2000);
}}
'''
