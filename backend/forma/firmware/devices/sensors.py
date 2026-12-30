"""Sensors and controls. What they measure comes from the environment or from the person's sliders."""
from __future__ import annotations

from .base import Device, Param, PinSpec, num, sheet

V33, V5 = PinSpec('VCC', 'VCC', 'power_in', 'vcc33', 3.3), PinSpec('VCC', 'VCC', 'power_in', 'vcc5', 5.)
GND = PinSpec('GND', 'GND', 'ground', 'gnd', 0.)
FOLLOW = Param('follow', 'Misura l’ambiente simulato', True, kind='bool', live=True)


def _t(lo, hi):
    return Param('temperature', 'Temperatura misurata', 24., '°C', min=lo, max=hi, step=.1, live=True)


HUM = Param('humidity', 'Umidità misurata', 55., '%', min=0, max=100, step=.5, live=True)


class Powered(Device):
    category, visual = 'Sensori', 'sensor'
    vmin = 3.
    idle_a = .001

    def elements(self):
        return {(self.id, 'load'): ('R', self.net('VCC'), self.net('GND'), 3.3 / self.idle_a)}

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def powered(self):
        return self.volts('VCC', 'GND') >= self.vmin - .05

    def problems(self):
        return self.supply('VCC', 'GND', self.vmin) + [f'Collega {q.name} a un GPIO' for q in self.pins if q.role in ('signal', 'sda', 'scl', 'adc') and not self.wired(q.number)]

    def reading(self):
        w = self.sim.world
        return (w.temperature_c, w.humidity) if self.p.get('follow', True) else (self.p['temperature'], self.p.get('humidity', 50.))

    def off(self):
        return dict(on=False, value='Senza alimentazione')


class Dht22(Powered):
    model, label = 'dht22', 'DHT22 temperatura e umidità'
    hint = 'Il più usato per terrari e stanze: un solo filo di dati'
    size, color, sheets = (15.1, 25.1, 7.7), '#f2f2f2', ('dht22',)
    note = 'Una misura ogni 2 secondi. Il segnale sul filo non è riprodotto impulso per impulso: funziona con la libreria DHT.'
    params = (FOLLOW, _t(-40, 80), HUM, Param('fault', 'Sensore scollegato', False, kind='bool', live=True))
    pins = (V33, PinSpec('DATA', 'Dati', 'bidirectional', 'signal'), GND)
    kind = 22

    def dht(self, kind):
        if not self.powered() or self.p['fault']:
            return None
        if kind not in (21, 22):
            self.sim.notes.add('kind' + self.id, 'Il programma dichiara un altro tipo di sensore: per questo usa DHT22.', 'error', self.id)
            return None
        t, h = self.reading()
        return round(min(80., max(-40., t)), 1), round(min(100., max(0., h)), 1)

    def state(self):
        if not self.powered():
            return self.off()
        t, h = self.reading()
        return dict(on=True, value='Scollegato' if self.p['fault'] else f'{num(t)} °C · {num(h, 0)} %', volts=round(self.volts('VCC', 'GND'), 2))


class Ds18b20(Powered):
    model, label = 'ds18b20', 'Sonda di temperatura DS18B20'
    hint = 'Sonda impermeabile per acqua e terreno'
    size, color, sheets, size_known = (6, 50, 6), '#9aa4ad', ('ds18b20',), False
    note = 'Serve una resistenza da 4,7 kΩ fra dati e 3,3 V. Dimensioni indicative della sonda in acciaio.'
    params = (FOLLOW, _t(-55, 125))
    pins = (V33, PinSpec('DATA', 'Dati', 'bidirectional', 'signal'), GND)

    def pulled(self):
        return self.sim.linked(self.net('DATA'), self.net('VCC'))

    def onewire(self):
        if not self.powered():
            return None
        if not self.pulled():
            self.sim.notes.add('pull' + self.id, f'{self.label}: manca la resistenza da 4,7 kΩ fra Dati e 3,3 V, il sensore non risponde.', 'error', self.id)
            return None
        return min(125., max(-55., self.reading()[0]))

    def problems(self):
        out = super().problems()
        return out if out or self.pulled() else ['Manca la resistenza da 4,7 kΩ fra Dati e VCC']

    def state(self):
        return dict(on=True, value=f'{num(self.reading()[0])} °C') if self.powered() else self.off()


class I2c(Powered):
    """Parts on the two-wire bus."""
    pins = (V33, GND, PinSpec('SDA', 'SDA', 'bidirectional', 'sda'), PinSpec('SCL', 'SCL', 'input', 'scl'))

    def address(self):
        return int(self.p['address'], 16)

    def i2c(self, data: bytes, want: int) -> bytes | None:
        """Bytes written, bytes asked back. None = no acknowledge."""
        return b''


class Bh1750(I2c):
    model, label = 'bh1750', 'Sensore di luce BH1750'
    hint = 'Misura la luce in lux'
    size, color, sheets, size_known, vmin = (14, 18.5, 3), '#5a4a9c', ('bh1750',), False, 2.4
    note = 'Dimensioni del modulo indicative.'
    params = (FOLLOW, Param('lux', 'Luce misurata', 300, 'lux', min=0, max=54000, live=True), Param('address', 'Indirizzo', '0x23', kind='choice', options=(('0x23', '0x23 (ADDR a massa)'), ('0x5c', '0x5C (ADDR a VCC)'))))
    mode = 0

    def lux(self):
        return self.sim.world.lux if self.p['follow'] else self.p['lux']

    def i2c(self, data, want):
        for c in data:
            if c == 0:
                self.mode = 0
            elif c in (0x10, 0x11, 0x13, 0x20, 0x21, 0x23):
                self.mode = c
        if not want:
            return b''
        raw = 0 if not self.mode else min(65535, int(self.lux() * sheet('bh1750', 'lux_divisor') * (2 if self.mode in (0x11, 0x21) else 1)))
        return raw.to_bytes(2, 'big')[:want]

    def state(self):
        return dict(on=True, value=f'{num(self.lux(), 0)} lux') if self.powered() else self.off()


class Sht31(I2c):
    model, label = 'sht31', 'SHT31 temperatura e umidità (I²C)'
    hint = 'Più preciso del DHT22, si legge quando vuoi'
    size, color, sheets, size_known, vmin = (13, 18, 3), '#3b6ea8', ('sht31',), False, 2.4
    note = 'Dimensioni del modulo indicative: il datasheet dà solo quelle del chip.'
    params = (FOLLOW, _t(-40, 125), HUM, Param('address', 'Indirizzo', '0x44', kind='choice', options=(('0x44', '0x44'), ('0x45', '0x45'))))
    ready = False

    @staticmethod
    def crc(d):
        c = 0xff
        for x in d:
            c ^= x
            for _ in range(8):
                c = (c << 1 ^ 0x31) & 0xff if c & 0x80 else c << 1
        return c

    def i2c(self, data, want):
        if len(data) >= 2 and data[0] in (0x24, 0x2c):
            self.ready = True
        if not want:
            return b''
        if not self.ready:
            return None
        self.ready = False
        t, h = self.reading()
        out = b''
        for x in ((t + 45) / 175, h / 100):
            w = round(min(1., max(0., x)) * 65535).to_bytes(2, 'big')
            out += w + bytes([self.crc(w)])
        return out[:want]

    def state(self):
        t, h = self.reading()
        return dict(on=True, value=f'{num(t)} °C · {num(h, 0)} %') if self.powered() else self.off()


class Oled(I2c):
    model, label, category, visual = 'ssd1306', 'Display OLED 128×64', 'Schermi', 'display'
    hint = 'Schermino per scrivere valori e disegni'
    size, color, sheets, size_known, idle_a = (27, 27, 4), '#15181c', ('ssd1306_oled_096',), False, .02
    note = 'Dimensioni del modulo indicative: cambiano fra i venditori, come l’ordine dei pin VCC e GND.'
    params = (Param('address', 'Indirizzo', '0x3c', kind='choice', options=(('0x3c', '0x3C'), ('0x3d', '0x3D'))),)
    W, H = 128, 64

    def __init__(self, *a):
        super().__init__(*a)
        self.ram = bytearray(self.W * self.H // 8)
        self.lit, self.inv, self.all = False, False, False
        self.addr_mode, self.col, self.page = 2, 0, 0
        self.c0, self.c1, self.p0, self.p1 = 0, 127, 0, 7
        self.wait = []

    ARGS = {0x20: 1, 0x21: 2, 0x22: 2, 0x81: 1, 0xA8: 1, 0xD3: 1, 0xD5: 1, 0xD9: 1, 0xDA: 1, 0xDB: 1, 0x8D: 1, 0x26: 6, 0x27: 6, 0x29: 5, 0x2A: 5, 0xA3: 2}

    def command(self, c):
        if self.wait:
            self.wait.append(c)
            if len(self.wait) <= self.ARGS[self.wait[0]]:
                return
            op, *a = self.wait
            self.wait = []
            if op == 0x20:
                self.addr_mode = a[0] & 3
            elif op == 0x21:
                self.c0, self.c1 = a[0] & 127, a[1] & 127
                self.col = self.c0
            elif op == 0x22:
                self.p0, self.p1 = a[0] & 7, a[1] & 7
                self.page = self.p0
        elif c in self.ARGS:
            self.wait = [c]
        elif c in (0xAE, 0xAF):
            self.lit = c == 0xAF
        elif c in (0xA6, 0xA7):
            self.inv = c == 0xA7
        elif c in (0xA4, 0xA5):
            self.all = c == 0xA5
        elif c < 0x10:
            self.col = self.col & 0xF0 | c
        elif c < 0x20:
            self.col = (self.col & 0x0F | (c & 7) << 4)
        elif 0xB0 <= c <= 0xB7:
            self.page = c & 7

    def put(self, d):
        self.ram[self.page * 128 + self.col] = d
        if self.addr_mode == 2:
            self.col = self.col + 1 & 127
            return
        a, b = ('col', 'page') if self.addr_mode == 0 else ('page', 'col')
        end = dict(col=(self.c0, self.c1), page=(self.p0, self.p1))
        for k in (a, b):
            if getattr(self, k) != end[k][1]:
                setattr(self, k, getattr(self, k) + 1 & (127 if k == 'col' else 7))
                return
            setattr(self, k, end[k][0])

    def i2c(self, data, want):
        if data:
            i = 0
            while i < len(data):
                ctl = data[i]
                if ctl & 0x80:                    # one byte, then another control byte
                    if i + 1 < len(data):
                        (self.put if ctl & 0x40 else self.command)(data[i + 1])
                    i += 2
                    continue
                for c in data[i + 1:]:
                    (self.put if ctl & 0x40 else self.command)(c)
                break
        return bytes(want)

    def bits(self):
        import numpy as np
        a = np.frombuffer(bytes(self.ram), np.uint8).reshape(8, 128)
        b = np.unpackbits(a[:, None, :], axis=1, bitorder='little').reshape(64, 128)
        b = np.ones_like(b) if self.all else 1 - b if self.inv else b
        return np.packbits(b, axis=1).tobytes()

    def state(self):
        import base64
        if not self.powered():
            return self.off()
        return dict(on=self.lit, brightness=1. if self.lit else 0., value='Acceso' if self.lit else 'Spento',
                    display=dict(width=128, height=64, bits=base64.b64encode(self.bits() if self.lit else bytes(1024)).decode()))


class Ldr(Device):
    model, label, category, visual = 'ldr', 'Fotoresistenza (LDR)', 'Sensori', 'sensor'
    hint = 'Resistenza che cala con la luce: si legge con un partitore'
    size, color, sheets = (5.1, 4.3, 2.1), '#d9a441', ('ldr_gl5528',)
    note = 'Valore a 10 lux a metà fra minimo e massimo del datasheet: ogni pezzo è diverso.'
    params = (FOLLOW, Param('lux', 'Luce misurata', 300, 'lux', min=0, max=100000, live=True))
    pins = (PinSpec('1', '1', 'passive', 'vcc33'), PinSpec('2', '2', 'passive', 'adc'))

    def lux(self):
        return self.sim.world.lux if self.p['follow'] else self.p['lux']

    def ohm(self):
        r = 500 * (sheet('ldr_gl5528', 'r_10lux', 'min') + sheet('ldr_gl5528', 'r_10lux', 'max'))
        return min(1000 * 1000 * sheet('ldr_gl5528', 'r_dark'), r * (max(self.lux(), 1e-3) / 10) ** -sheet('ldr_gl5528', 'gamma'))

    def elements(self):
        return {(self.id, 'r'): ('R', self.net('1'), self.net('2'), float(f'{self.ohm():.3g}'))}

    def flags(self):
        return f'{self.ohm():.3g}'

    def problems(self):
        return [] if self.wired() else ['Collega tutti e due i piedini']

    def state(self):
        return dict(on=True, value=f'{num(self.lux(), 0)} lux · {num(self.ohm() / 1000)} kΩ')


class Ultrasonic(Powered):
    model, label = 'hc_sr04', 'Sensore di distanza HC-SR04'
    hint = 'Misura la distanza con gli ultrasuoni, da 2 a 400 cm'
    size, color, sheets, vmin, idle_a = (45, 20, 15), '#2f6fb0', ('hc_sr04',), 4.5, .015
    note = 'L’uscita ECHO è a 5 V: verso l’ESP32 ci vuole un partitore. Senza ostacoli l’impulso di 38 ms viene da una guida, non dal datasheet.'
    params = (Param('distance', 'Distanza dell’ostacolo', 30, 'cm', min=0, max=500, step=1, live=True),)
    pins = (V5, PinSpec('TRIG', 'TRIG', 'input', 'signal'), PinSpec('ECHO', 'ECHO', 'output', 'signal', 5.), GND)
    up = ping = None

    def edge(self, t, net, level):
        if net != 'TRIG':
            return
        if level:
            self.up = t
        elif self.up is not None and (t - self.up) * 1e6 >= sheet('hc_sr04', 'trigger_pulse') - 1:
            self.ping = t

    def pulse(self, t, level):
        """(wait, width) in us of the echo of the last ping."""
        if self.ping is None or t - self.ping > .06 or not level or not self.powered():
            return None
        self.ping = None
        d = self.p['distance']
        far = d < sheet('hc_sr04', 'range', 'min') or d > sheet('hc_sr04', 'range', 'max')
        return 450, 1000 * sheet('hc_sr04', 'echo_timeout_no_object') if far else round(d * sheet('hc_sr04', 'echo_formula'))

    def problems(self):
        out = super().problems()
        if self.wired('ECHO') and self.sim.gpio_on(self.net('ECHO')) is not None:
            out.append('ECHO è a 5 V e va a un GPIO da 3,3 V: metti un partitore (1 kΩ e 2 kΩ)')
        return out

    def state(self):
        return dict(on=True, value=f'{num(self.p["distance"], 0)} cm') if self.powered() else self.off()


class Pir(Powered):
    model, label = 'pir', 'Sensore di movimento HC-SR501'
    hint = 'Si attiva quando passa una persona o un animale'
    size, color, sheets, vmin = (32, 24, 25), '#e8e8e8', ('pir_hc_sr501',), 4.5
    note = 'Altezza indicativa. Il tempo di attesa si regola con una vite sul sensore vero.'
    params = (Param('motion', 'Movimento', False, kind='bool', live=True), Param('hold', 'Resta attivo per', 3, 's', min=.3, max=300))
    pins = (V5, PinSpec('OUT', 'OUT', 'output', 'signal', 3.3), GND)
    left = 0.

    def tick(self, dt):
        was = self.left > 0
        self.left = self.p['hold'] if self.p['motion'] and self.powered() else max(0., self.left - dt)
        if was != (self.left > 0):
            self.sim.changed()

    def elements(self):
        out = super().elements()
        out[self.id, 'out'] = ('V', self.net('OUT'), self.net('GND'), 3.3 if self.left > 0 else 0., 1000)
        return out

    def flags(self):
        return self.left > 0

    def state(self):
        return dict(on=self.left > 0, value='Movimento' if self.left > 0 else 'Fermo') if self.powered() else self.off()


class Soil(Powered):
    model, label = 'soil', 'Umidità del terreno (capacitivo)'
    hint = 'Si infila nella terra: più è bagnata, più la tensione scende'
    size, color, sheets, idle_a = (23, 98, 4), '#2f2f35', ('soil_moisture_capacitive',), .005
    note = 'Andamento lineare scelto per il modello: il sensore vero va tarato a secco e in acqua. Spessore indicativo.'
    params = (Param('wet', 'Umidità del terreno', 40, '%', min=0, max=100, live=True), Param('dry_v', 'Tensione a secco', 2.8, 'V', min=0, max=3), Param('wet_v', 'Tensione in acqua', 1.2, 'V', min=0, max=3))
    pins = (V33, GND, PinSpec('AOUT', 'AOUT', 'output', 'adc'))

    def out(self):
        return self.p['dry_v'] + (self.p['wet_v'] - self.p['dry_v']) * self.p['wet'] / 100 if self.powered() else 0.

    def elements(self):
        e = super().elements()
        e[self.id, 'out'] = ('V', self.net('AOUT'), self.net('GND'), round(self.p['dry_v'] + (self.p['wet_v'] - self.p['dry_v']) * self.p['wet'] / 100, 4), 10000)
        return e

    def flags(self):
        return self.p['wet']

    def state(self):
        return dict(on=True, value=f'{num(self.p["wet"], 0)} %') if self.powered() else self.off()


class Button(Device):
    model, label, category, visual = 'button', 'Pulsante 6×6', 'Comandi', 'button'
    hint = 'Da premere: collegalo fra un GPIO e GND con INPUT_PULLUP'
    size, color, sheets = (6, 6, 5), '#c94f4f', ('switch_tactile_6x6',)
    note = 'I rimbalzi del contatto (fino a 5 ms) non sono simulati. Altezza indicativa.'
    params = (Param('pressed', 'Premuto', False, kind='bool', live=True),)
    pins = (PinSpec('1', 'Contatto 1', 'passive', 'signal'), PinSpec('2', 'Contatto 2', 'passive', 'gnd'))

    def elements(self):
        return {(self.id, 'c'): ('R', self.net('1'), self.net('2'), sheet('switch_tactile_6x6', 'contact_resistance') / 1000)} if self.p['pressed'] else {}

    def flags(self):
        return self.p['pressed']

    def problems(self):
        return [] if self.wired() else ['Collega tutti e due i contatti']

    def state(self):
        return dict(on=self.p['pressed'], value='Premuto' if self.p['pressed'] else 'Libero')


class Pot(Device):
    model, label, category, visual = 'potentiometer', 'Potenziometro 10 kΩ', 'Comandi', 'knob'
    hint = 'Manopola per regolare luminosità, velocità, soglie'
    size, color, sheets = (9.53, 9.53, 4.83), '#3a62b8', ('potentiometer_10k',)
    note = 'Dimensioni del modello Bourns 3386.'
    params = (Param('position', 'Posizione', 50, '%', min=0, max=100, live=True), Param('ohm', 'Resistenza', 10000, 'Ω', min=100, max=1e6))
    pins = (PinSpec('A', 'Estremo A (3,3 V)', 'passive', 'vcc33'), PinSpec('W', 'Cursore', 'passive', 'adc'), PinSpec('B', 'Estremo B (GND)', 'passive', 'gnd'))

    def elements(self):
        k, r = self.p['position'] / 100, self.p['ohm']
        return {(self.id, 'a'): ('R', self.net('A'), self.net('W'), max(1., (1 - k) * r)), (self.id, 'b'): ('R', self.net('W'), self.net('B'), max(1., k * r))}

    def flags(self):
        return self.p['position']

    def problems(self):
        return [] if self.wired() else ['Collega tutti e tre i piedini']

    def state(self):
        return dict(on=True, angle=round(-140 + 2.8 * self.p['position'], 1), value=f'{num(self.p["position"], 0)} %')
