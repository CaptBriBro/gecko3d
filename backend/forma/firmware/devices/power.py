"""Batteries, DC/DC converters and the lithium charger: what powers a circuit away from the USB.

The circuit solver knows resistors, sources, diodes and switches only. A converter is therefore a regulated
source on its output and, on its input, the resistance that draws the same power divided by the efficiency;
both are updated from the last operating point (quasi-static: they settle within a few slices)."""
from __future__ import annotations

import math

from .base import Device, Param, PinSpec, num, sheet

CATEGORY = 'Alimentazione e batterie'


def _steps(r):
    """Resistance rounded to ~6 % steps, so the solver cache sees few different circuits."""
    return round(10 ** (round(math.log10(max(r, 1e-3)) * 40) / 40), 4)


class Cell(Device):
    """One lithium cell (Li-ion or Li-polymer, 1S). Charge in %, rest voltage from a typical curve."""
    category, visual, size_known = CATEGORY, 'battery', False
    part = ''
    # rest voltage against charge of a typical lithium cell: model choice, not a datasheet curve
    CURVE = ((0., 3.0), (.05, 3.3), (.1, 3.45), (.2, 3.6), (.4, 3.72), (.6, 3.84), (.8, 3.98), (.9, 4.07), (1., 4.2))
    pins = (PinSpec('+', '+ batteria', 'power_out', 'free', 3.7), PinSpec('-', '− batteria', 'ground', 'free', 0.))

    def __init__(self, *a):
        super().__init__(*a)
        self.soc = self.p['charge'] / 100
        self.level = self._rest()

    def _rest(self):
        c = self.CURVE
        for (a, va), (b, vb) in zip(c, c[1:]):
            if self.soc <= b:
                return round(va + (vb - va) * (self.soc - a) / (b - a), 2)
        return c[-1][1]

    def max_a(self):
        return self.p['max_a']

    def charge_a(self):
        return self.p['capacity'] / 1000

    def elements(self):
        return {(self.id, 'cell'): ('V', self.net('+'), self.net('-'), self.level, self.p['r_int'])}

    def flags(self):
        return (self.level,)

    def integrate(self, dt, ops):
        self.t += dt
        i = sum(w * self.amp(s, 'cell') for w, s in ops)        # > 0 while it powers, < 0 while it charges
        self.amps += dt * i
        self.soc = min(1., max(0., self.soc - i * dt / (3.6 * self.p['capacity'])))
        v = self.level - i * self.p['r_int']
        cut = sheet(self.part, 'v_cutoff')
        if i > self.max_a():
            self.sim.notes.add('amp' + self.id, f'{self.label}: eroga {num(i, 2)} A, oltre i {num(self.max_a())} A che regge: si scalda e si rovina.', 'error', self.id)
        if i > .001 and v < cut:
            self.sim.notes.add('low' + self.id, f'{self.label}: è scesa a {num(v, 2)} V, sotto i {num(cut)} V. Va ricaricata: scaricarla ancora la rovina.', 'warning', self.id)
        if i < -1.05 * self.charge_a():
            self.sim.notes.add('fast' + self.id, f'{self.label}: si carica con {num(-i, 2)} A, più della corrente consigliata ({num(self.charge_a(), 2)} A).', 'warning', self.id)
        if i < -.005 and v > 4.25:
            self.sim.notes.add('over' + self.id, f'{self.label}: caricata a {num(v, 2)} V. Oltre 4,2 V una batteria al litio è pericolosa: usa un caricabatterie (TP4056).', 'error', self.id)
        level = self._rest()
        if level != self.level:
            self.level = level
            self.sim.changed()

    def problems(self):
        out = []
        if self.wired('+') != self.wired('-'):
            out.append('Collega tutti e due i poli della batteria')
        return out

    def state(self):
        i = self.amps / self.t if self.t else 0.
        verb = 'eroga' if i > .0005 else 'in carica' if i < -.0005 else 'a riposo'
        return dict(on=True, brightness=round(self.soc, 3), volts=round(self.level - i * self.p['r_int'], 2),
                    value=f'{round(100 * self.soc)} % · {num(self.level - i * self.p["r_int"], 2)} V · {verb}' + (f' {num(abs(i), 2)} A' if abs(i) > .0005 else ''))


class LiPo(Cell):
    model, label = 'lipo_1s', 'Batteria LiPo 1S'
    hint = 'Batteria piatta da 3,7 V: imposti capacità e misure (503450 = 5 × 34 × 50 mm)'
    part, sheets, color = 'lipo_1s', ('lipo_1s',), '#c8ccd1'
    size = (34., 50., 5.)
    note = 'Il codice stampato dà spessore, larghezza e lunghezza: 503450 = 5,0 × 34 × 50 mm. Leggi capacità e scarica massima sull’etichetta. Le misure cambiano il modello 3D, non l’ingombro del componente nel layout.'
    params = (Param('capacity', 'Capacità', 1000, 'mAh', min=20, max=20000, step=10),
              Param('charge', 'Carica iniziale', 80, '%', min=0, max=100, step=1),
              Param('max_c', 'Scarica massima', 1, 'C', min=.2, max=100, step=.1),
              Param('r_int', 'Resistenza interna (stima)', .12, 'Ω', min=.002, max=2, step=.005),
              Param('thickness', 'Spessore', 5, 'mm', min=1, max=20, step=.1),
              Param('width', 'Larghezza', 34, 'mm', min=5, max=150, step=.5),
              Param('length', 'Lunghezza', 50, 'mm', min=8, max=200, step=.5))

    def max_a(self):
        return self.p['max_c'] * self.p['capacity'] / 1000


class Cell18650(Cell):
    model, label = 'cell_18650', 'Batteria 18650'
    hint = 'Cilindrica da 3,6 V, 18 × 65 mm: capacità e scarica dipendono dal modello'
    part, sheets, color = 'cell_18650', ('cell_18650',), '#2f6db3'
    size = (18., 65., 18.)
    note = 'Valori predefiniti di una cella da 2500 mAh (Samsung INR18650-25R): cambiali con quelli della tua. Le celle con protezione sono più lunghe (circa 69 mm).'
    params = (Param('capacity', 'Capacità', 2500, 'mAh', min=500, max=4000, step=50),
              Param('charge', 'Carica iniziale', 80, '%', min=0, max=100, step=1),
              Param('max_a', 'Scarica massima', 20, 'A', min=.5, max=40, step=.5),
              Param('r_int', 'Resistenza interna (stima)', .03, 'Ω', min=.005, max=1, step=.005))

    def charge_a(self):
        return sheet('cell_18650', 'i_charge_std') * self.p['capacity'] / 2500


class Converter(Device):
    """Adjustable DC/DC module: IN−, OUT− in common; output regulated while the input is in range."""
    category, visual, size_known = CATEGORY, 'module', False
    part = ''
    limit_kind = 'out'             # which current the chip limits: 'out' or 'in' (switch)
    pins = (PinSpec('IN+', 'IN+ ingresso', 'power_in', 'free'), PinSpec('IN-', 'IN− ingresso', 'ground', 'gnd', 0.),
            PinSpec('OUT+', 'OUT+ uscita', 'power_out', 'free', 5.), PinSpec('OUT-', 'OUT− uscita', 'ground', 'gnd', 0.))

    def __init__(self, *a):
        super().__init__(*a)
        self.target, self.r_in, self.vin = 0., 1e6, 0.

    def goal(self, vin):
        raise NotImplementedError

    def elements(self):
        el = {(self.id, 'gnd'): ('R', self.net('IN-'), self.net('OUT-'), .01), (self.id, 'in'): ('R', self.net('IN+'), self.net('IN-'), self.r_in)}
        if self.target > 0:
            el[self.id, 'out'] = ('V', self.net('OUT+'), self.net('OUT-'), self.target, .05)
        return el

    def flags(self):
        return (self.target, self.r_in)

    def integrate(self, dt, ops):
        self.t += dt
        vin = self.volts('IN+', 'IN-')
        iout = max(0., sum(w * self.amp(s, 'out') for w, s in ops)) if self.target else 0.
        self.amps += dt * iout
        lo, hi = sheet(self.part, 'vin_min'), sheet(self.part, 'vin_max')
        if vin > hi:
            self.sim.notes.add('vin' + self.id, f'{self.label}: in ingresso ci sono {num(vin)} V, il massimo è {num(hi)} V: il chip si rompe.', 'error', self.id)
        elif .5 < vin < lo:
            self.sim.notes.add('vlow' + self.id, f'{self.label}: in ingresso ci sono solo {num(vin)} V, ne servono almeno {num(lo)}: il modulo non parte.', 'warning', self.id)
        target = round(max(0., self.goal(vin)) / .02) * .02 if lo <= vin <= hi else 0.
        power = target * iout / (self.p['efficiency'] / 100) + .002 * vin
        r_in = _steps(vin * vin / power) if vin > .2 and power > 1e-4 else 1e6
        iin = power / vin if vin > .2 else 0.
        limit = sheet(self.part, 'i_switch' if self.limit_kind == 'in' else 'i_out')
        if (iin if self.limit_kind == 'in' else iout) > limit:
            self.sim.notes.add('amp' + self.id, f'{self.label}: {"assorbe" if self.limit_kind == "in" else "eroga"} {num(iin if self.limit_kind == "in" else iout, 2)} A, oltre i {num(limit)} A del chip: si spegne o si brucia.', 'error', self.id)
        self.vin = vin
        if (target, r_in) != (self.target, self.r_in):
            self.target, self.r_in = target, r_in
            self.sim.changed()

    def problems(self):
        return [] if self.wired('IN-') or self.wired('OUT-') else ['Collega IN− o OUT− alla massa (GND)']

    def state(self):
        i = self.amps / self.t if self.t else 0.
        on = self.target > 0
        return dict(on=on, volts=round(self.target, 2), color='#ff3b30' if on else None, brightness=1. if on else 0.,
                    value=f'{num(self.vin)} V → {num(self.target, 2)} V · {num(i, 2)} A' if on else 'Spento: manca la tensione in ingresso')


class Mt3608(Converter):
    model, label = 'mt3608', 'Step-up MT3608'
    hint = 'Alza la tensione (da 2 a 24 V fino a 28 V): da batteria 3,7 V a 5 V o 12 V'
    part, sheets, color, size = 'mt3608', ('mt3608',), '#1f4f9c', (17., 36., 12.)
    limit_kind = 'in'
    note = 'L’uscita si regola con il trimmer blu, misurando con il tester prima di collegare il carico. In pratica regge circa 2 A in uscita. Dimensioni indicative.'
    params = (Param('volts', 'Tensione in uscita (trimmer)', 5, 'V', min=2.5, max=28, step=.1),
              Param('efficiency', 'Rendimento (stima)', 85, '%', min=40, max=97, step=1))

    def goal(self, vin):
        return max(self.p['volts'], vin - .35)        # below the input the Schottky diode lets it through


class Mp1584(Converter):
    model, label = 'mp1584en', 'Step-down MP1584EN'
    hint = 'Abbassa la tensione (ingresso 4,5–28 V, fino a 3 A): da 12 V a 5 V per la scheda'
    part, sheets, color, size = 'mp1584en', ('mp1584en',), '#24734c', (17., 22., 4.5)
    note = 'L’uscita si regola con il trimmer; serve almeno un volt in più in ingresso. Dimensioni indicative.'
    params = (Param('volts', 'Tensione in uscita (trimmer)', 5, 'V', min=.8, max=25, step=.1),
              Param('efficiency', 'Rendimento (stima)', 88, '%', min=40, max=97, step=1))

    def goal(self, vin):
        return min(self.p['volts'], vin - .8)


# RPROG on the module -> charge current, from the TP4056 datasheet table
PROG = (('1000', '1000 mA (RPROG 1,2 kΩ, di serie)'), ('900', '900 mA (1,33 kΩ)'), ('780', '780 mA (1,5 kΩ)'), ('690', '690 mA (1,66 kΩ)'),
        ('580', '580 mA (2 kΩ)'), ('400', '400 mA (3 kΩ)'), ('300', '300 mA (4 kΩ)'), ('250', '250 mA (5 kΩ)'), ('130', '130 mA (10 kΩ)'))


class Tp4056(Device):
    """Charger module with protection (TP4056 + DW01A + 8205A): IN from USB, B to the cell, OUT to the circuit."""
    model, label = 'tp4056', 'Caricabatterie TP4056'
    hint = 'Ricarica una batteria al litio da USB e la protegge: B+/B− alla batteria, OUT+/OUT− al circuito'
    category, visual, size_known = CATEGORY, 'module', False
    sheets, color, size = ('tp4056',), '#1f4f9c', (17.5, 28., 4.5)
    note = 'Versione con protezione (sei piazzole). Per batterie piccole abbassa la corrente cambiando la resistenza RPROG. Dimensioni indicative.'
    params = (Param('prog', 'Corrente di carica', '1000', kind='choice', options=PROG),)
    pins = (PinSpec('IN+', 'IN+ (5 V)', 'power_in', 'free'), PinSpec('IN-', 'IN−', 'ground', 'free', 0.),
            PinSpec('B+', 'B+ batteria', 'passive', 'free'), PinSpec('B-', 'B− batteria', 'passive', 'free'),
            PinSpec('OUT+', 'OUT+ carico', 'power_out', 'free', 3.7), PinSpec('OUT-', 'OUT− carico', 'ground', 'gnd', 0.))

    def __init__(self, *a):
        super().__init__(*a)
        self.charging = self.done = self.cut = False
        self.r_chg, self.r_in, self.vin, self.vbat, self.ich = 1., 1e5, 0., 0., 0.

    def elements(self):
        el = {(self.id, 'tie'): ('R', self.net('IN-'), self.net('B-'), .01), (self.id, 'bp'): ('R', self.net('B+'), self.net('OUT+'), .02),
              (self.id, 'prot'): ('R', self.net('OUT-'), self.net('B-'), 1e7 if self.cut else .06), (self.id, 'in'): ('R', self.net('IN+'), self.net('IN-'), self.r_in)}
        if self.charging:
            node = f'{self.id}#chg'
            el[self.id, 'src'] = ('V', node, self.net('B-'), sheet('tp4056', 'v_float'), self.r_chg)
            el[self.id, 'chg'] = ('D', node, self.net('B+'), 0., .01)
        return el

    def flags(self):
        return (self.charging, self.cut, self.r_chg, self.r_in)

    def integrate(self, dt, ops):
        self.t += dt
        vin, vbat = self.volts('IN+', 'IN-'), self.volts('B+', 'B-')
        ich = sum(w * self.amp(s, 'chg') for w, s in ops) if self.charging else 0.
        iout = sum(w * self.amp(s, 'prot') for w, s in ops)
        self.amps += dt * ich
        prog = int(self.p['prog']) / 1000
        if vin > sheet('tp4056', 'vin_max'):
            self.sim.notes.add('vin' + self.id, f'{self.label}: in ingresso ci sono {num(vin)} V, il massimo è {num(sheet("tp4056", "vin_max"))} V: si brucia. Usa 5 V.', 'error', self.id)
        powered = sheet('tp4056', 'vin_min') <= vin <= sheet('tp4056', 'vin_max')
        if self.done and vbat < sheet('tp4056', 'v_recharge'):
            self.done = False
        if powered and self.charging and vbat > 4.15 and ich < prog / 10:
            self.done = True
        charging = powered and not self.done and vbat > .5
        want = prog / 10 if vbat < sheet('tp4056', 'v_trickle') else prog
        r_chg = _steps(max(.05, (sheet('tp4056', 'v_float') - vbat) / want)) if charging else self.r_chg
        r_in = _steps(vin / ich) if charging and ich > 1e-3 and vin > .2 else 1e5
        cut = self.cut
        if vbat < sheet('tp4056', 'v_overdischarge') and vbat > .2:
            if not cut:
                self.sim.notes.add('cut' + self.id, f'{self.label}: batteria a {num(vbat, 2)} V, la protezione stacca OUT per salvarla. Ricaricala.', 'warning', self.id)
            cut = True
        elif cut and (powered or vbat > sheet('tp4056', 'v_release')):
            cut = False
        if iout > sheet('tp4056', 'i_protect'):
            self.sim.notes.add('short' + self.id, f'{self.label}: il circuito chiede {num(iout, 2)} A, la protezione stacca oltre circa {num(sheet("tp4056", "i_protect"))} A.', 'error', self.id)
            cut = True
        self.vin, self.vbat, self.ich = vin, vbat, ich
        if (charging, cut, r_chg, r_in) != (self.charging, self.cut, self.r_chg, self.r_in):
            self.charging, self.cut, self.r_chg, self.r_in = charging, cut, r_chg, r_in
            self.sim.changed()

    def problems(self):
        out = []
        if self.wired('B+') != self.wired('B-'):
            out.append('Collega tutti e due i fili della batteria (B+ e B−)')
        return out

    def state(self):
        powered = self.vin >= sheet('tp4056', 'vin_min')
        if self.charging and self.ich > .002:
            color, text = '#ff3b30', f'In carica: {num(self.ich, 2)} A · batteria {num(self.vbat, 2)} V'
        elif powered and (self.done or self.vbat > 4.1):
            color, text = '#3d86ff', f'Carica completa · {num(self.vbat, 2)} V'
        else:
            color, text = None, 'Uscita staccata: batteria troppo scarica' if self.cut else ('Senza USB · batteria ' + num(self.vbat, 2) + ' V' if self.vbat > .2 else 'Collega USB e batteria')
        return dict(on=color is not None, color=color, brightness=1. if color else 0., volts=round(self.vbat, 2), value=text)
