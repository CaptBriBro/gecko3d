"""Motors, relays, transistors, heat, water, sound, supplies and plain resistors."""
from __future__ import annotations

from .base import Device, Param, PinSpec, num, sheet
from .lights import Load


class Servo(Device):
    model, label, category, visual = 'servo_sg90', 'Servo SG90', 'Motori', 'servo'
    real = 'sg90'
    hint = 'Ruota da 0 a 180 gradi: sportelli, leve, bandiere'
    part, run = 'servo_sg90', None                            # datasheet id, current while it moves
    # outline with the mounting ears and the horn (cad/robot/parts.py), as a case or a layout needs it
    size, color, sheets = (11.8, 32.2, 31), '#2d6fd2', ('servo_sg90',)
    note = 'Corsa 500–2400 µs come i modelli più comuni. Le correnti sono dati di rivenditori. La forza non è simulata.'
    params = (Param('min_us', 'Impulso a 0°', 500, 'µs', min=300, max=1500), Param('max_us', 'Impulso a 180°', 2400, 'µs', min=1500, max=3000),
              Param('start', 'Angolo all’accensione', 90, '°', min=0, max=180))
    pins = (PinSpec('GND', 'GND (marrone)', 'ground', 'gnd', 0), PinSpec('VCC', '5 V (rosso)', 'power_in', 'vcc5', 5), PinSpec('PWM', 'Segnale (arancio)', 'input', 'pwm'))
    moving = False

    def __init__(self, *a):
        super().__init__(*a)
        self.angle = float(self.p['start'])

    def elements(self):
        i = (sheet(self.part, self.run) if self.run else sheet(self.part, 'i_stall') / 3) / 1000 if self.moving else sheet(self.part, 'i_idle') / 1000     # no figure: a third of stall (model)
        return {(self.id, 'load'): ('R', self.net('VCC'), self.net('GND'), 5 / i)}

    def flags(self):
        return self.moving

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def tick(self, dt):
        goal, was = self.angle, self.moving
        sig = self.sim.signal(self.net('PWM'))
        v = self.volts('VCC', 'GND')
        if sig and sig[0] == 'pwm' and sig[2] > 0 and v > 4.:
            us = sig[2] / sig[1] * 1e6
            if not 40 <= sig[1] <= 60:
                self.sim.notes.add('freq' + self.id, f'{self.label}: vuole un segnale a 50 Hz, ne arriva uno a {sig[1]:.0f} Hz.', 'warning', self.id)
            lo, hi = self.p['min_us'], self.p['max_us']
            goal = min(180., max(0., (us - lo) / (hi - lo) * 180))
            if us < lo - 30 or us > hi + 30:
                self.sim.notes.add('range' + self.id, f'{self.label}: arriva un impulso di {us:.0f} µs, fuori dalla sua corsa ({lo:g}–{hi:g} µs). Il servo vero può sforzare contro il fermo.', 'warning', self.id)
        elif sig and sig[0] == 'pwm' and sig[2] > 0:
            self.sim.notes.add('power' + self.id, f'{self.label}: alimentato a {num(max(0., v))} V, ne servono circa 5.', 'error', self.id)
        far = 60 / sheet(self.part, 'speed') * dt
        step = min(far, max(-far, goal - self.angle))
        self.angle += step
        self.moving = abs(step) > .01
        if was != self.moving:
            self.sim.changed()

    def problems(self):
        return self.supply('VCC', 'GND', 4.8) + ([] if self.wired('PWM') else ['Collega il segnale a un GPIO o a un canale della PCA9685'])

    def state(self):
        return dict(on=self.moving, angle=round(self.angle, 1), volts=round(self.volts('VCC', 'GND'), 2), value=f'{num(self.angle, 0)}°')


class Mg90s(Servo):
    model, label, part, run = 'servo_mg90s', 'Servo MG90S', 'servo_mg90s', 'i_run'
    real = 'mg90s'
    hint = 'Micro servo con ingranaggi in metallo: zampe e pinze'
    size, color, sheets = (12, 32.5, 35.5), '#7a4fc0', ('servo_mg90s',)
    note = 'Velocità e correnti dal datasheet, senza carico: il peso del robot non rallenta il servo simulato.'


class Mg996r(Servo):
    model, label, part, run = 'servo_mg996r', 'Servo MG996R', 'servo_mg996r', 'i_run'
    real = 'mg996r'
    hint = 'Servo standard robusto: bracci e basi'
    size, color, sheets = (20, 53.6, 47.6), '#2b2f36', ('servo_mg996r',)
    note = Mg90s.note


class Ds3235(Servo):
    model, label, part, run = 'servo_ds3235', 'Servo DS3235 (35 kg)', 'servo_ds3235', 'i_run'
    real = 'ds3235'
    hint = 'Servo molto forte: spalla dei bracci grandi'
    size, color, sheets = (20, 54.5, 48.5), '#1f86c8', ('servo_ds3235',)
    note = Mg90s.note + ' Si vende anche da 270°: in quel caso cambia gli impulsi a 0° e a 180°.'


class Stepper(Device):
    """Motors that turn by steps, without end: the angle is counted from where they were switched on."""
    category, visual = 'Motori', 'stepper'
    angle, was, moving = 0., 0., 0.

    def turn(self, deg):
        self.angle += deg

    def tick(self, dt):
        self.moving = (self.angle - self.was) / dt / 6
        self.was = self.angle

    def state(self):
        rpm = self.moving
        return dict(on=abs(rpm) > .01, angle=round(self.angle, 2), rpm=round(rpm, 1), value=f'{num(self.angle, 0)}°')


class Byj48(Stepper):
    model, label = 'stepper_28byj48', 'Passo-passo 28BYJ-48 con ULN2003'
    real = '28byj48'
    hint = 'Lento e preciso, gira senza fine: basi rotanti leggere'
    size, color, sheets = (28, 31, 19), '#c9ced4', ('stepper_28byj48',)
    note = 'Conta i passi dalle quattro bobine: con la libreria Stepper i pin vanno scritti nell’ordine IN1, IN3, IN2, IN4. Oltre circa 19 giri al minuto perde i passi (limite scelto dal modello).'
    pins = (PinSpec('VCC', '5 V', 'power_in', 'vcc5', 5), PinSpec('GND', 'GND', 'ground', 'gnd', 0), *(PinSpec(f'IN{k}', f'IN{k}', 'input', 'signal') for k in (1, 2, 3, 4)))
    PLACE = {(1, 0, 0, 0): 0, (1, 1, 0, 0): 1, (0, 1, 0, 0): 2, (0, 1, 1, 0): 3, (0, 0, 1, 0): 4, (0, 0, 1, 1): 5, (0, 0, 0, 1): 6, (1, 0, 0, 1): 7}
    SETTLE, FASTEST = 1e-4, 1300.                             # s the four pins need to be written; half steps a second

    def __init__(self, *a):
        super().__init__(*a)
        self.coils, self.since, self.place, self.last = [0, 0, 0, 0], None, 0, 0.

    def elements(self):
        n = sum(self.coils)
        return {(self.id, 'load'): ('R', self.net('VCC'), self.net('GND'), sheet('stepper_28byj48', 'coil') / n)} if n else {}

    def flags(self):
        return sum(self.coils)

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def edge(self, t, pin, level):
        if pin in ('IN1', 'IN2', 'IN3', 'IN4'):
            self.settle(t)
            self.coils[int(pin[2]) - 1] = int(level)
            self.since = t

    def settle(self, t):
        """The magnets have had time to pull: go to the nearest half step."""
        if self.since is None or t - self.since < self.SETTLE:
            return
        at, since, self.since = self.PLACE.get(tuple(self.coils)), self.since, None
        if at is None or at == self.place:
            return
        d = (at - self.place + 4) % 8 - 4
        if self.volts('VCC', 'GND') < 4 and self.sim.ops:
            self.sim.notes.add('power' + self.id, f'{self.label}: gli mancano i 5 V.', 'error', self.id)
        elif d == -4:
            self.sim.notes.add('order' + self.id, f'{self.label}: le bobine si accendono in un ordine sbagliato e il motore vibra senza girare. Con la libreria Stepper scrivi i pin nell’ordine IN1, IN3, IN2, IN4.', 'warning', self.id)
        elif abs(d) / max(since - self.last, 1e-9) > self.FASTEST:
            self.sim.notes.add('fast' + self.id, f'{self.label}: i passi arrivano troppo in fretta e il motore ne perde. Resta sotto i 15 giri al minuto.', 'warning', self.id)
        else:
            self.turn(d * 360 / sheet('stepper_28byj48', 'half_steps'))
        self.place, self.last = at, since

    def tick(self, dt):
        self.settle(self.sim.at)
        super().tick(dt)

    def problems(self):
        return self.supply('VCC', 'GND', 4.8) + ([] if self.wired('IN1', 'IN2', 'IN3', 'IN4') else ['Collega IN1, IN2, IN3 e IN4 a quattro GPIO'])


class Nema17(Stepper):
    model, label = 'stepper_nema17', 'NEMA 17 con driver A4988'
    real = 'nema17'
    hint = 'Forte e preciso: due soli fili, STEP e DIR'
    size, color, sheets = (42.3, 42.3, 40), '#2b2f36', ('a4988',)
    note = 'Ogni impulso su STEP è un micropasso. Il condensatore da 100 µF su VMOT e la regolazione della corrente servono sul driver vero: qui non sono simulati. Oltre 600 giri al minuto perde i passi (limite scelto dal modello).'
    params = (Param('micro', 'Micropassi', '1', kind='choice', options=(('1', 'passo intero'), ('2', '1/2'), ('4', '1/4'), ('8', '1/8'), ('16', '1/16'))),)
    pins = (PinSpec('VMOT', 'VMOT (8–35 V)', 'power_in', 'vcc12', 12), PinSpec('GND', 'GND', 'ground', 'gnd', 0), PinSpec('VDD', 'VDD', 'power_in', 'vcc33', 3.3), PinSpec('STEP', 'STEP', 'input', 'signal'),
            PinSpec('DIR', 'DIR', 'input', 'signal'), PinSpec('EN', 'EN (attivo basso)', 'input', 'free'))
    last = -1.

    def off(self):
        s = self.sim.signal(self.net('EN'))
        return bool(s and s[0] == 'out' and s[1] > 1.65)

    def elements(self):
        r = sheet('a4988', 'vmot') / (.6 * sheet('a4988', 'i_coil'))                                           # current from the supply: about 0.6 of the coil current (model)
        return {(self.id, 'logic'): ('R', self.net('VDD'), self.net('GND'), 1000.), (self.id, 'load'): ('R', self.net('VMOT'), self.net('GND'), 1e5 if self.off() else r)}

    def flags(self):
        return self.off()

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def edge(self, t, pin, level):
        if pin != 'STEP' or not level or self.off():
            return
        v, k = self.volts('VMOT', 'GND'), 1 / float(self.p['micro'])
        gap, self.last = t - self.last, t
        if self.sim.ops and (v < sheet('a4988', 'vmot', 'min') or self.volts('VDD', 'GND') < 2.9):
            self.sim.notes.add('power' + self.id, f'{self.label}: VMOT vuole 8–35 V e VDD 3,3 V. Arrivano {num(max(0., v))} V e {num(max(0., self.volts("VDD", "GND")))} V.', 'error', self.id)
        elif k / max(gap, 1e-9) > 2000:
            self.sim.notes.add('fast' + self.id, f'{self.label}: impulsi troppo veloci, il motore perde i passi. Rallenta o accelera poco per volta.', 'warning', self.id)
        else:
            d = self.sim.signal(self.net('DIR'))
            self.turn((1 if d and d[0] == 'out' and d[1] > 1.65 else -1) * k * 360 / sheet('a4988', 'steps'))

    def problems(self):
        return ([] if self.wired('VMOT', 'GND') else ['Collega VMOT e GND a un alimentatore da 12 V']) + ([] if self.wired('VDD') else ['Collega VDD ai 3,3 V']) + ([] if self.wired('STEP', 'DIR') else ['Collega STEP e DIR a due GPIO'])


class Brushless(Device):
    model, label, category, visual = 'esc_brushless', 'Motore brushless con ESC', 'Motori', 'propeller'
    real = 'm2207'
    hint = 'Per droni: si comanda come un servo, da 1000 a 2000 µs'
    size, color, sheets = (29, 29, 33), '#d04848', ('esc_blheli',)
    note = 'Parte solo dopo un secondo di segnale al minimo, come gli ESC veri. Giri e corrente con l’elica sono una stima dal KV. Spinta e volo non sono simulati.'
    params = (Param('kv', 'KV del motore', 1855, 'giri/V', min=100, max=20000), Param('max_a', 'Corrente a piena potenza', 25, 'A', min=.5, max=80))
    pins = (PinSpec('+', '+ batteria', 'power_in', 'free', 16), PinSpec('-', '− batteria', 'ground', 'gnd', 0), PinSpec('S', 'Segnale', 'input', 'pwm'))
    rpm = thr = low = 0.
    armed = False

    def elements(self):
        i = max(.02, self.p['max_a'] * self.thr ** 2)
        return {(self.id, 'load'): ('R', self.net('+'), self.net('-'), 15 / i)}

    def flags(self):
        return round(self.thr, 3)

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def tick(self, dt):
        sig, v, thr = self.sim.signal(self.net('S')), self.volts('+', '-'), 0.
        if not sig or sig[0] != 'pwm' or sig[2] <= 0 or v < 3:
            self.armed, self.low = False, 0.
        else:
            us = sig[2] / sig[1] * 1e6
            if not self.armed:
                self.low = self.low + dt if us <= 1060 else 0.
                self.armed = self.low >= 1.
                if us > 1060:
                    self.sim.notes.add('arm' + self.id, f'{self.label}: l’ESC non parte se all’accensione il gas non è a zero. Manda 1000 µs per almeno due secondi prima di accelerare.', 'warning', self.id)
            else:
                thr = min(1., max(0., (us - 1060) / 940))
        if abs(thr - self.thr) > 1e-3:
            self.thr = thr
            self.sim.changed()
        self.rpm += (self.p['kv'] * v * (.05 + .75 * thr if thr else 0.) - self.rpm) * min(1., dt / .06)      # about 80% of the free speed at full power (model)

    def problems(self):
        return ([] if self.wired('+', '-') else ['Collega + e − alla batteria']) + ([] if self.wired('S') else ['Collega il segnale a un GPIO'])

    def state(self):
        return dict(on=self.rpm > 50, rpm=round(self.rpm), volts=round(self.volts('+', '-'), 2), value=f'{round(self.rpm, -2):.0f} giri/min' if self.rpm > 50 else 'Pronto' if self.armed else 'Fermo')


class RelayModule(Device):
    model, label, category, visual = 'relay_module', 'Modulo relè 1 canale', 'Potenza', 'relay'
    hint = 'Interruttore comandato dalla scheda, per lampade, tappetini, pompe'
    size, color, sheets, size_known = (26, 50, 18.5), '#27557f', ('relay_module_1ch', 'relay_srd05'), False
    note = 'I moduli più diffusi si accendono con il pin a livello basso. Dimensioni indicative. Non usare la simulazione per collegare la rete a 230 V.'
    params = (Param('active', 'Si accende con', 'low', kind='choice', options=(('low', 'livello basso (LOW)'), ('high', 'livello alto (HIGH)'))),)
    pins = (PinSpec('VCC', 'VCC', 'power_in', 'vcc5', 5), PinSpec('GND', 'GND', 'ground', 'gnd', 0), PinSpec('IN', 'IN', 'input', 'signal'),
            PinSpec('COM', 'COM', 'passive', 'free'), PinSpec('NO', 'NO (aperto a riposo)', 'passive', 'free'), PinSpec('NC', 'NC (chiuso a riposo)', 'passive', 'free'))
    coil = closed = False
    wait = 0.

    def elements(self):
        r, v = sheet('relay_module_1ch', 'input_series_resistor'), 1.2          # optocoupler LED: about 1.2 V (model)
        a, b = ('VCC', 'IN') if self.p['active'] == 'low' else ('IN', 'GND')
        out = {(self.id, 'in'): ('D', self.net(a), self.net(b), v, r)}
        if self.coil:
            out[self.id, 'coil'] = ('R', self.net('VCC'), self.net('GND'), sheet('relay_srd05', 'coil_resistance'))
        out[self.id, 'contact'] = ('R', self.net('COM'), self.net('NO' if self.closed else 'NC'), sheet('relay_srd05', 'contact_resistance') / 1000)
        return out

    def flags(self):
        return self.coil, self.closed

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * (self.amp(s, 'coil') + self.amp(s, 'in')) for w, s in ops)

    def tick(self, dt):
        i = sum(w * self.amp(s, 'in') for w, s in self.sim.ops)
        coil = i > .001 and self.volts('VCC', 'GND') >= sheet('relay_srd05', 'pull_in_voltage')
        if coil != self.coil:
            self.coil, self.wait = coil, (sheet('relay_srd05', 'operate_time') if coil else sheet('relay_srd05', 'release_time')) / 1000
            self.sim.changed()
        elif self.closed != self.coil:
            self.wait -= dt
            if self.wait <= 0:
                self.closed = self.coil
                self.sim.changed()

    def problems(self):
        return self.supply('VCC', 'GND', 5) + ([] if self.wired('IN') else ['Collega IN a un GPIO']) + ([] if self.wired('COM') and (self.wired('NO') or self.wired('NC')) else ['Collega i contatti COM e NO alla lampada o al motore da accendere'])

    def state(self):
        return dict(on=self.closed, brightness=float(self.coil), color='#ff4b30', volts=round(self.volts('VCC', 'GND'), 2), value='Attivo' if self.closed else 'A riposo')


class Mosfet(Device):
    model, label, category, visual = 'mosfet', 'Transistor MOSFET AO3400A', 'Potenza', 'part'
    hint = 'Accende e dosa strisce LED, ventole e pompe con il PWM'
    size, color, sheets, size_known = (2.9, 2.8, 1.1), '#30343a', ('mosfet_ao3400a',), False
    note = 'Adatto ai 3,3 V della scheda. Con motori e pompe aggiungi un diodo in parallelo al motore. Dimensioni indicative.'
    pins = (PinSpec('G', 'Gate (comando)', 'input', 'pwm'), PinSpec('S', 'Source (GND)', 'passive', 'gnd'), PinSpec('D', 'Drain (verso il −)', 'passive', 'free'))

    def elements(self):
        return {(self.id, 'ch'): ('S', self.net('D'), self.net('S'), self.net('G'), self.net('S'), sheet('mosfet_ao3400a', 'vgs_th', 'max'), sheet('mosfet_ao3400a', 'rds_on_2v5', 'max') / 1000)}

    def integrate(self, dt, ops):
        self.t += dt
        i = sum(w * self.amp(s, 'ch') for w, s in ops)
        self.amps += dt * i
        if i > sheet('mosfet_ao3400a', 'id_max'):
            self.sim.notes.add('id' + self.id, f'{self.label}: passano {num(i)} A, il massimo è 5,7 A.', 'error', self.id)

    def problems(self):
        return [] if self.wired() else ['Collega Gate a un GPIO, Source a GND e Drain al − del carico']

    def state(self):
        return dict(on=self.amps > 1e-6, value='Conduce' if self.amps > 1e-6 else 'Aperto')


class Fan(Load):
    model, label, category, visual = 'fan_5v', 'Ventola 40×40 5 V', 'Motori', 'fan'
    hint = 'Ricambio d’aria: raffredda e asciuga'
    size, color, sheets = (40, 40, 10), '#23272d', ('fan_4010_5v',)
    note = 'Va comandata con un transistor o un relè, non direttamente da un pin. L’effetto sull’aria lo scegli tu.'
    params = (Param('cooling', 'Calore portato via a piena velocità', 2., 'W/°C', min=0, max=100),)

    def rated(self):
        return sheet('fan_4010_5v', 'vdd'), sheet('fan_4010_5v', 'vdd') * sheet('fan_4010_5v', 'current')

    rpm = 0.

    def tick(self, dt):
        v = self.volts('+', '-')
        goal = sheet('fan_4010_5v', 'speed') * min(1.2, v / 5) if v > (1. if self.rpm > 100 else sheet('fan_4010_5v', 'start_voltage')) else 0.
        self.rpm += (goal - self.rpm) * min(1., dt / .4)
        self.sim.world.extra_loss += self.p['cooling'] * self.rpm / sheet('fan_4010_5v', 'speed')

    def state(self):
        return dict(on=self.rpm > 50, rpm=round(self.rpm), volts=round(self.volts('+', '-'), 2), value=f'{round(self.rpm, -1):.0f} giri/min' if self.rpm > 50 else 'Ferma')


class Coreless(Fan):
    model, label, visual = 'motor_coreless', 'Motorino 8520 a spazzole', 'propeller'
    real = 'm8520'
    hint = 'Per droni minuscoli: si regola con un transistor e analogWrite()'
    size, color, sheets, size_known = (8.5, 8.5, 20), '#c9ced4', (), False
    note = 'Tensione, potenza e giri li scegli tu: leggili sul motore vero. Spinta e volo non sono simulati.'
    params = (Param('volts', 'Tensione', 3.7, 'V', min=1, max=12), Param('watt', 'Potenza', 6, 'W', min=.1, max=100), Param('speed', 'Giri a piena tensione', 40000, 'giri/min', min=100, max=100000))

    def rated(self):
        return self.p['volts'], self.p['watt']

    def tick(self, dt):
        self.rpm += (self.p['speed'] * max(0., self.volts('+', '-')) / self.p['volts'] - self.rpm) * min(1., dt / .1)


class Heater(Load):
    model, label, category, visual = 'heater', 'Tappetino riscaldante', 'Potenza', 'heater'
    hint = 'Scalda il terrario: accendilo con un relè e un termostato'
    size, color = (150, 100, 2), '#b5532d'
    note = 'Tensione e potenza vanno lette sul tappetino vero. Nel terrario vero serve anche una protezione indipendente dal programma.'
    params = (Param('volts', 'Tensione', 12, 'V', min=3, max=48), Param('watt', 'Potenza', 15, 'W', min=.5, max=300))

    def tick(self, dt):
        self.sim.world.heat_w += max(0., self.watt)

    def state(self):
        k = min(1., self.share())
        return dict(on=k > .01, brightness=round(k, 3), color='#ff6a2a', volts=round(self.volts('+', '-'), 2), value=f'Scalda, {num(self.watt)} W' if k > .01 else 'Spento')


class Pump(Load):
    model, label, category, visual = 'pump', 'Pompa o nebulizzatore', 'Motori', 'pump'
    hint = 'Bagna o fa nebbia: alza l’umidità'
    size, color = (30, 45, 25), '#4aa3c7'
    note = 'Valori scelti da te: leggili sulla pompa vera.'
    params = (Param('volts', 'Tensione', 5, 'V', min=3, max=24), Param('watt', 'Potenza', 1.5, 'W', min=.1, max=60), Param('wet', 'Umidità aggiunta', 6, '% al minuto', min=0, max=100))

    def tick(self, dt):
        self.sim.world.wet_per_min += self.p['wet'] * (min(1., self.share()) if self.share() > .3 else 0.)

    def state(self):
        on = self.share() > .3
        return dict(on=on, brightness=float(on), color='#7fd0ee', volts=round(self.volts('+', '-'), 2), value='In funzione' if on else 'Ferma')


class Buzzer(Load):
    model, label, category, visual = 'buzzer_active', 'Cicalino attivo 5 V', 'Suoni', 'buzzer'
    hint = 'Suona appena riceve corrente'
    size, color, sheets = (12, 12, 9.5), '#1d1f22', ('buzzer_active_5v',)
    note = 'Il datasheet lo dà da 4 a 7 V: a 3,3 V suona più piano o per niente. Assorbe fino a 35 mA: meglio con un transistor.'
    pins = (PinSpec('+', '+', 'passive', 'signal'), PinSpec('-', '−', 'passive', 'gnd'))

    def rated(self):
        return 5, 5 * sheet('buzzer_active_5v', 'current') / 1000

    def state(self):
        v = self.volts('+', '-')
        on = v > 2.5
        if on and v < sheet('buzzer_active_5v', 'vdd', 'min'):
            self.sim.notes.add('buzz' + self.id, f'{self.label}: riceve {num(v)} V, il datasheet ne chiede almeno 4.', 'info', self.id)
        return dict(on=on, brightness=float(on), volts=round(v, 2), value='Suona' if on else 'Muto')


class Piezo(Device):
    model, label, category, visual = 'buzzer_passive', 'Cicalino passivo (melodie)', 'Suoni', 'buzzer'
    hint = 'Suona la nota che gli mandi con tone()'
    size, color, sheets = (14, 14, 10), '#1d1f22', ('buzzer_passive',)
    pins = (PinSpec('1', '1', 'passive', 'pwm'), PinSpec('2', '2', 'passive', 'gnd'))

    def elements(self):
        return {(self.id, 'z'): ('R', self.net('1'), self.net('2'), 10000)}

    def problems(self):
        return [] if self.wired() else ['Collega tutti e due i piedini']

    def state(self):
        s = self.sim.signal(self.net('1'))
        on = bool(s and s[0] == 'pwm' and .02 < s[2] < .98 and 20 <= s[1] <= 20000)
        return dict(on=on, brightness=float(on), value=f'{s[1]:.0f} Hz' if on else 'Muto')


class Supply(Device):
    model, label, category, visual = 'power_supply', 'Alimentatore', 'Potenza', 'part'
    hint = 'Per strisce LED, tappetini e motori: massa in comune con la scheda'
    size, color, size_known = (50, 110, 32), '#3a3f45', False
    note = 'Tensione e corrente si leggono sull’etichetta. Dimensioni indicative.'
    params = (Param('volts', 'Tensione', 12, 'V', min=3, max=48), Param('max_a', 'Corrente massima', 2, 'A', min=.1, max=300))
    pins = (PinSpec('+', '+', 'power_out', 'free', 12), PinSpec('-', '−', 'ground', 'gnd', 0))

    def elements(self):
        return {(self.id, 'src'): ('V', self.net('+'), self.net('-'), self.p['volts'], .05)}

    def integrate(self, dt, ops):
        self.t += dt
        i = sum(w * self.amp(s, 'src') for w, s in ops)
        self.amps += dt * i
        if i > self.p['max_a']:
            self.sim.notes.add('amp' + self.id, f'{self.label}: servono {num(i, 2)} A ma ne fornisce {num(self.p["max_a"])}.', 'error', self.id)

    def problems(self):
        return [] if self.wired('-') and self.sim.linked(self.net('-'), self.sim.ground) else ['Collega il − alla massa (GND) della scheda']

    def state(self):
        return dict(on=True, volts=round(self.volts('+', '-'), 2), value=f'{num(self.p["volts"])} V · {num(self.amps / self.t if self.t else 0, 2)} A')


class Resistor(Device):
    model, label, category, visual = 'resistor', 'Resistenza', 'Base', 'part'
    hint = 'Limita la corrente: una per ogni LED'
    size, color, sheets = (2.4, 6.3, 2.4), '#d8b98a', ('resistor_cf_quarter_watt',)
    params = (Param('ohm', 'Valore', 220, 'Ω', min=.1, max=1e7),)
    pins = (PinSpec('1', '1', 'passive', 'free'), PinSpec('2', '2', 'passive', 'free'))

    def elements(self):
        return {(self.id, 'r'): ('R', self.net('1'), self.net('2'), self.p['ohm'])}

    def integrate(self, dt, ops):
        self.t += dt
        i = sum(w * abs(self.amp(s, 'r')) for w, s in ops)
        self.amps += dt * i
        w = sum(w * self.amp(s, 'r') ** 2 for w, s in ops) * self.p['ohm']
        if w > sheet('resistor_cf_quarter_watt', 'power'):
            self.sim.notes.add('watt' + self.id, f'{self.label}: dissipa {num(w, 2)} W, il massimo è 0,25 W: scotta.', 'error', self.id)

    def problems(self):
        return [] if self.wired() else ['Collega tutti e due i capi']

    def state(self):
        r = self.p['ohm']
        return dict(on=self.amps > 1e-9, value=f'{r / 1000:g} kΩ'.replace('.', ',') if r >= 1000 else f'{r:g} Ω'.replace('.', ','))


class Diode(Device):
    model, label, category, visual = 'diode', 'Diodo 1N4007', 'Base', 'part'
    hint = 'Fa passare la corrente in un verso solo: protegge dai motori'
    size, color, sheets, size_known = (2.7, 5.2, 2.7), '#2a2a2a', ('diode_1n4007',), False
    note = 'Dimensioni indicative.'
    pins = (PinSpec('A', 'Anodo', 'passive', 'free'), PinSpec('K', 'Catodo (riga)', 'passive', 'free'))

    def elements(self):
        return {(self.id, 'd'): ('D', self.net('A'), self.net('K'), .7, .4)}       # through 1.1 V at 1 A

    def problems(self):
        return [] if self.wired() else ['Collega tutti e due i capi']

    def state(self):
        return dict(value='')
