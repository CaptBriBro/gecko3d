"""ESP32 boards: regulator, USB supply and GPIO drivers seen by the circuit."""
from __future__ import annotations

from .base import Device, PinSpec, sheet


class Board(Device):
    category = 'Schede'
    visual, color = 'board', '#1f5f4a'
    chip = 'esp32c3'
    fqbn = ''
    led = sda = scl = 0
    gpios: tuple = ()
    adc: tuple = ()
    adc_wifi: tuple = ()           # ADC2: not usable while Wi-Fi runs
    input_only: tuple = ()
    avoid: dict = {}               # gpio -> why it is better left free
    dac: tuple = ()
    led_low = False                # on-board LED lit by a low level
    ports: tuple = ()              # (name, side, offset, width, height, bottom) mm, for case openings; side as domain Port

    def __init__(self, *a):
        super().__init__(*a)
        self.drive = {}            # gpio -> ('z',) | ('up',) | ('down',) | ('out', volt) | ('od',) | ('pwm', freq, duty)
        self.mode = {}
        self.latch = {}            # level kept by the output register, whatever the mode
        # output resistance from the guaranteed levels: VOH >= .8 VDD at I source, VOL <= .1 VDD at I sink
        self.r_high = (1 - sheet(self.chip, 'voh')) * 3.3 / (sheet(self.chip, 'i_source') / 1000)
        self.r_low = sheet(self.chip, 'vol') * 3.3 / (sheet(self.chip, 'i_sink') / 1000)
        self.r_pull = sheet(self.chip, 'r_pullup') * 1000
        self.onboard = 0.

    def pin_for(self, gpio):
        return f'GPIO{gpio}'

    @property
    def grounds(self):
        return [q.number for q in self.pins if q.kind == 'ground']

    def pwm_pins(self):
        return {g: d for g, d in self.drive.items() if d[0] == 'pwm'}

    def elements(self, levels=None):
        levels = levels or {}
        gnd = self.sim.ground
        out = {}
        for q in self.pins:
            if q.kind == 'power_out':
                out[self.id, q.number] = ('V', self.net(q.number), gnd, q.voltage, .1 if q.voltage > 4 else .2)
            elif q.kind == 'ground' and self.net(q.number) != gnd:
                out[self.id, q.number] = ('R', self.net(q.number), gnd, .01)
        for g, d in self.drive.items():
            if g not in self.gpios:
                continue
            n = self.net(self.pin_for(g))
            k = (self.id, self.pin_for(g))
            if d[0] in ('out', 'pwm', 'od'):
                v = d[1] if d[0] == 'out' else 3.3 * levels.get(g, 0) if d[0] == 'pwm' else 0.
                out[k] = ('V', n, gnd, v, self.r_low if v < 1.65 else self.r_high)
            elif d[0] == 'up':
                out[k] = ('V', n, gnd, 3.3, self.r_pull)
            elif d[0] == 'down':
                out[k] = ('R', n, gnd, self.r_pull)
        return out

    def flags(self):
        return tuple(sorted((g, d) for g, d in self.drive.items()))

    def integrate(self, dt, ops):
        self.t += dt
        lit = 0.
        d = self.drive.get(self.led, ('z',))
        duty = d[2] if d[0] == 'pwm' else (d[1] > 1.65) if d[0] == 'out' else None
        if duty is not None:
            lit = 1 - duty if self.led_low else duty
        self.onboard += dt * lit
        for q in self.pins:
            if q.kind == 'power_out':
                i = sum(w * self.amp(s, q.number) for w, s in ops)
                if q.voltage > 4:
                    self.amps += dt * i
                limit = .5
                if i > limit:
                    self.sim.notes.add('supply' + q.number, f'Il pin {q.name} fornisce {1000 * i:.0f} mA: la scheda via USB ne regge circa {1000 * limit:.0f}. Usa un alimentatore separato con la massa in comune.', 'error' if i > 1.5 * limit else 'warning', self.id)
        for g, d in self.drive.items():
            if d[0] in ('out', 'pwm', 'od'):
                peak = max((s.i.get((self.id, self.pin_for(g)), 0.) for _, s in ops), key=abs, default=0.)
                lim = sheet(self.chip, 'i_source' if peak > 0 else 'i_sink') / 1000
                if abs(peak) > lim:
                    self.sim.notes.add(f'gpio{g}', f'GPIO{g} lavora a {1000 * abs(peak):.0f} mA, oltre i {1000 * lim:.0f} mA del chip: metti una resistenza più alta o un transistor.', 'error', self.id)

    def state(self):
        b = self.onboard / self.t if self.t else 0.
        self.onboard = 0.
        return dict(on=True, brightness=round(b ** .5, 3), color='#5b9dff' if b > .001 else None, volts=3.3, value='LED della scheda acceso' if b > .001 else 'In funzione')

    def table(self):
        out = []
        for g in self.gpios:
            d = self.drive.get(g)
            if d is None:
                continue
            n = self.net(self.pin_for(g))
            out.append(dict(gpio=g, name=f'GPIO{g}', mode={'z': 'ingresso', 'up': 'ingresso con pull-up', 'down': 'ingresso con pull-down', 'out': 'uscita', 'od': 'uscita open-drain', 'pwm': 'PWM'}[d[0]],
                            volts=round(sum(w * s.v.get(n, 0.) for w, s in self.sim.ops), 3), duty=round(d[2], 4) if d[0] == 'pwm' else None,
                            freq=d[1] if d[0] == 'pwm' else None, current_ma=round(1000 * sum(w * self.amp(s, self.pin_for(g)) for w, s in self.sim.ops), 2)))
        return out


def _p(n, kind='bidirectional', v=3.3, role=''):
    return PinSpec(n, n, kind, role, v)


class SuperMini(Board):
    model, label = 'esp32c3_supermini', 'ESP32-C3 SuperMini'
    hint = 'Piccola scheda con Wi-Fi e USB-C, basta per LED, sensori e servo'
    size = (18, 22.52, 4.5)
    sheets = ('esp32c3_supermini', 'esp32c3')
    note = 'Scheda di produttori diversi: controlla le scritte sulla tua. Altezza indicativa.'
    fqbn = 'esp32:esp32:esp32c3:CDCOnBoot=cdc'
    ports = (('USB-C', 'back', 0., 11.5, 5.2, 0.),)          # plug opening, connector at the +y edge
    led, sda, scl, led_low = 8, 8, 9, True
    gpios = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 21)
    adc = (0, 1, 2, 3, 4, 5)
    adc_wifi = (5,)
    avoid = {2: 'decide l’avvio della scheda', 8: 'è il LED della scheda e decide l’avvio', 9: 'è il pulsante BOOT', 20: 'porta seriale', 21: 'porta seriale'}
    pins = tuple(_p(f'GPIO{g}') for g in (5, 6, 7, 8, 9, 10, 20, 21)) + (_p('5V', 'power_out', 5.), _p('GND', 'ground', 0.), _p('3V3', 'power_out', 3.3)) + tuple(_p(f'GPIO{g}') for g in (4, 3, 2, 1, 0))


class DevKit(Board):
    model, label = 'esp32_devkit_v1', 'ESP32 DevKit V1 (30 pin)'
    hint = 'Scheda classica con molti pin, due core e uscite analogiche'
    chip = 'esp32'
    size = (28.33, 51.45, 5)
    sheets = ('esp32_devkit_v1', 'esp32')
    note = 'Controlla le scritte sulla tua scheda: ne esistono versioni diverse. Altezza indicativa.'
    fqbn = 'esp32:esp32:esp32'
    ports = (('micro-USB', 'front', 0., 10.5, 5.6, .3),)
    led, sda, scl = 2, 21, 22
    gpios = (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13, 23, 22, 1, 3, 21, 19, 18, 5, 17, 16, 4, 2, 15)
    adc = (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13, 4, 2, 15)
    adc_wifi = (25, 26, 27, 14, 12, 13, 4, 2, 15)
    input_only = (34, 35, 36, 39)
    dac = (25, 26)
    avoid = {0: 'decide l’avvio', 2: 'è il LED della scheda e decide l’avvio', 12: 'decide l’avvio', 15: 'decide l’avvio', 5: 'decide l’avvio', 1: 'porta seriale', 3: 'porta seriale'}
    pins = (_p('EN', 'input'),) + tuple(_p(f'GPIO{g}', 'input' if g in (34, 35, 36, 39) else 'bidirectional') for g in (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12, 13)) + (
        _p('GND', 'ground', 0.), _p('VIN', 'power_out', 5.)) + tuple(_p(f'GPIO{g}') for g in (23, 22, 1, 3, 21, 19, 18, 5, 17, 16, 4, 2, 15)) + (_p('GND2', 'ground', 0.), _p('3V3', 'power_out', 3.3))


class DevKit38(DevKit):
    model, label = 'esp32_devkit_38', 'ESP32 DevKit 38 pin (WROOM-32)'
    hint = 'Versione lunga con tutti i pin e USB-C: file a 25,4 mm, non entra in una breadboard sola'
    size = (27.9, 54.4, 5)
    sheets = ('esp32_devkit_38', 'esp32')
    note = 'Modello diffuso in molte copie (NodeMCU-32S, DevKitC): controlla le scritte e il LED sulla tua. Dimensioni indicative.'
    size_known = False
    ports = (('USB-C', 'front', 0., 11.5, 5.2, .2),)
    pins = (_p('3V3', 'power_out', 3.3), _p('EN', 'input')) + tuple(_p(f'GPIO{g}', 'input' if g in (34, 35, 36, 39) else 'bidirectional') for g in (36, 39, 34, 35, 32, 33, 25, 26, 27, 14, 12)) + (
        _p('GND', 'ground', 0.), _p('GPIO13'), _p('SD2', 'passive', None), _p('SD3', 'passive', None), _p('CMD', 'passive', None), _p('5V', 'power_out', 5.),
        _p('GND2', 'ground', 0.)) + tuple(_p(f'GPIO{g}') for g in (23, 22, 1, 3, 21)) + (_p('GND3', 'ground', 0.),) + tuple(_p(f'GPIO{g}') for g in (19, 18, 5, 17, 16, 4, 0, 2, 15)) + (
        _p('SD1', 'passive', None), _p('SD0', 'passive', None), _p('CLK', 'passive', None))
    avoid = {**DevKit.avoid, 0: 'è il pulsante BOOT e decide l’avvio'}


class Cam(DevKit):
    model, label = 'esp32_cam', 'ESP32-CAM (AI-Thinker)'
    hint = 'ESP32 con fotocamera OV2640, scheda microSD e LED flash; si programma con un adattatore USB-seriale'
    size = (27, 40.5, 9)                # with the camera on the shield
    sheets = ('esp32_cam', 'esp32')
    note = 'Non ha la USB: serve l’adattatore ESP32-CAM-MB o un convertitore USB-seriale (GPIO0 a GND per caricare). La fotocamera non è simulata. Dimensioni indicative.'
    size_known = False
    fqbn = 'esp32:esp32:esp32cam'
    ports = ()
    led, sda, scl, led_low = 33, 14, 15, True
    gpios = (0, 1, 2, 3, 4, 12, 13, 14, 15, 16, 33)
    adc = (2, 4, 12, 13, 14, 15)
    adc_wifi = (2, 4, 12, 13, 14, 15)
    input_only = ()
    dac = ()
    avoid = {0: 'decide l’avvio (a GND per programmare)', 1: 'porta seriale', 3: 'porta seriale', 2: 'decide l’avvio e serve alla microSD',
             4: 'accende il LED flash e serve alla microSD', 12: 'decide la tensione della memoria all’avvio', 16: 'usato dalla PSRAM', 33: 'è il LED rosso della scheda'}
    pins = (_p('5V', 'power_out', 5.), _p('GND', 'ground', 0.)) + tuple(_p(f'GPIO{g}') for g in (12, 13, 15, 14, 2, 4)) + (
        _p('3V3', 'power_out', 3.3), _p('GPIO16'), _p('GPIO0'), _p('GND2', 'ground', 0.), _p('VCC', 'power_out', 3.3), _p('GPIO3'), _p('GPIO1'), _p('GND3', 'ground', 0.))
