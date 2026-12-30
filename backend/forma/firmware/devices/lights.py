"""LEDs, RGB, addressable strips and lamps. Brightness is what the eye sees: square root of the light."""
from __future__ import annotations

from .base import Device, Param, PinSpec, num, sheet

RD = 10.       # slope of the LED curve above its knee, ohm (model choice: sheets give one point only)
FULL = .020    # current drawn as full brightness, A


def _knee(vf, at):
    return vf - RD * at


class Led(Device):
    category, visual = 'Luci', 'led'
    size = (5, 5, 8.6)
    pins = (PinSpec('A', 'Anodo (+)', 'passive', 'signal'), PinSpec('K', 'Catodo (−)', 'passive', 'gnd'))
    note = 'Va sempre in serie a una resistenza. La pendenza della curva è una scelta del modello: il datasheet dà un solo punto.'
    test_ma = 10
    part = 'led_5mm_red'

    def __init__(self, *a):
        super().__init__(*a)
        self.v0 = _knee(sheet(self.part, 'vf'), self.test_ma / 1000)
        self.i_max, self.i_peak = sheet(self.part, 'if_max') / 1000, sheet(self.part, 'if_peak') / 1000

    def elements(self):
        return {} if self.dead else {(self.id, 'led'): ('D', self.net('A'), self.net('K'), self.v0, RD)}

    def flags(self):
        return self.dead

    def integrate(self, dt, ops):
        i = sum(w * self.amp(s, 'led') for w, s in ops)
        top = max((self.amp(s, 'led') for _, s in ops), default=0.)
        self.t += dt
        self.amps += dt * i
        if i > self.i_max:
            self.over += dt
            self.sim.notes.add('led' + self.id, f'{self.label}: {1000 * i:.0f} mA, il massimo è {1000 * self.i_max:.0f} mA. Aggiungi o aumenta la resistenza in serie.', 'error', self.id)
        else:
            self.over = 0.
        if (self.over > 2 and i > 1.3 * self.i_max) or top > self.i_peak:
            self.dead = True
            self.sim.notes.add('dead' + self.id, f'{self.label} si è bruciato: troppa corrente. Correggi il circuito e premi Riavvia.', 'error', self.id)

    def problems(self):
        out = [] if self.wired('A', 'K') else ['Collega tutti e due i piedini']
        if self.wired('A', 'K') and not self.sim.limited(self.id):
            out.append('Manca una resistenza in serie: il LED e il pin rischiano di rovinarsi')
        return out

    def state(self):
        i = self.amps / self.t if self.t else 0.
        return dict(on=i > 5e-5, brightness=round(min(1., i / FULL) ** .5, 3), color=self.color, volts=round(self.volts('A', 'K'), 2),
                    value='Bruciato' if self.dead else f'{num(1000 * i)} mA' if i > 5e-5 else 'Spento')


def _led(key, name, part, color, ma):
    return type('Led' + key.title(), (Led,), dict(model=f'led_{key}', label=f'LED {name} 5 mm', hint='LED singolo da 5 mm', part=part, sheets=(part,), color=color, test_ma=ma))


LedRed, LedGreen, LedYellow = _led('red', 'rosso', 'led_5mm_red', '#ff3b22', 10), _led('green', 'verde', 'led_5mm_green', '#8ee02c', 10), _led('yellow', 'giallo', 'led_5mm_yellow', '#ffb81f', 10)
LedBlue, LedWhite = _led('blue', 'blu', 'led_5mm_blue', '#2f7bff', 20), _led('white', 'bianco', 'led_5mm_white', '#f4f7ff', 20)


class LedRgb(Device):
    model, label, category, visual = 'led_rgb', 'LED RGB 5 mm (catodo comune)', 'Luci', 'rgb'
    hint = 'Tre LED in uno: mescola rosso, verde e blu'
    size, color, sheets = (5, 5, 8.6), '#ffffff', ('led_rgb_5mm',)
    note = 'Una resistenza per ogni colore. L’ordine di verde e blu cambia da un produttore all’altro.'
    pins = (PinSpec('R', 'Rosso', 'passive', 'signal'), PinSpec('K', 'Comune (−)', 'passive', 'gnd'), PinSpec('B', 'Blu', 'passive', 'signal'), PinSpec('G', 'Verde', 'passive', 'signal'))
    NAMES = dict(R='red', G='green', B='blue')

    def __init__(self, *a):
        super().__init__(*a)
        self.sum = dict(R=0., G=0., B=0.)

    def elements(self):
        return {(self.id, c): ('D', self.net(c), self.net('K'), _knee(sheet('led_rgb_5mm', 'vf_' + n), .02), RD) for c, n in self.NAMES.items()}

    def integrate(self, dt, ops):
        self.t += dt
        for c, n in self.NAMES.items():
            i = sum(w * self.amp(s, c) for w, s in ops)
            self.sum[c] += dt * i
            self.amps += dt * i
            top = sheet('led_rgb_5mm', 'if_max_' + n) / 1000
            if i > top:
                self.sim.notes.add('led' + self.id + c, f'{self.label}, colore {self.sim.IT[n]}: {1000 * i:.0f} mA, il massimo è {1000 * top:.0f} mA.', 'error', self.id)

    def problems(self):
        out = [] if self.wired('K') and any(self.wired(c) for c in 'RGB') else ['Collega il comune e almeno un colore']
        return out + [f'Manca la resistenza sul colore {self.sim.IT[self.NAMES[c]]}' for c in 'RGB' if self.wired(c, 'K') and not self.sim.limited(self.id, c)]

    def state(self):
        lin = {c: min(1., (v / self.t if self.t else 0.) / FULL) for c, v in self.sum.items()}
        self.sum = dict(R=0., G=0., B=0.)
        top = max(lin.values())
        col = '#' + ''.join(f'{round(255 * (lin[c] / top) ** .45):02x}' for c in 'RGB') if top > 1e-4 else None
        return dict(on=top > 2e-3, brightness=round(top ** .5, 3), color=col, value='Acceso' if top > 2e-3 else 'Spento')


class PixelStrip(Device):
    model, label, category, visual = 'ws2812b', 'Striscia LED indirizzabile WS2812B', 'Luci', 'pixel_strip'
    hint = 'Ogni LED ha il suo colore: arcobaleni, fiamme, scie (NeoPixel)'
    size, color, sheets = (100, 10, 2), '#20242a', ('ws2812b',)
    note = 'Va alimentata a 5 V con la massa in comune con la scheda. Oltre una decina di LED serve un alimentatore separato.'
    params = (Param('count', 'Numero di LED', 8, kind='number', min=1, max=300, step=1), Param('pitch', 'Distanza fra i LED', 16.7, 'mm', min=5, max=100, step=.1))
    pins = (PinSpec('5V', '5V', 'power_in', 'vcc5', 5), PinSpec('GND', 'GND', 'ground', 'gnd', 0), PinSpec('DIN', 'Dati (DIN)', 'input', 'signal'), PinSpec('DOUT', 'Uscita dati', 'output', 'free'))

    def __init__(self, *a):
        super().__init__(*a)
        self.px = [(0, 0, 0)] * int(self.p['count'])
        self.load = 0.

    def current(self):
        q, c = sheet('ws2812b', 'quiescent_current'), sheet('ws2812b', 'channel_current')
        return (q * len(self.px) + c * sum(sum(p) for p in self.px) / 255) / 1000

    def elements(self):
        return {(self.id, 'load'): ('R', self.net('5V'), self.net('GND'), 5 / max(self.load, 1e-6))}

    def flags(self):
        return round(self.load, 4)

    def powered(self):
        return self.volts('5V', 'GND') >= sheet('ws2812b', 'vdd', 'min')

    def data(self, raw):
        """Bytes in the order they arrive: green, red, blue. What is left goes on through DOUT."""
        v = self.volts('5V', 'GND')
        if not self.powered():
            self.sim.notes.add('power' + self.id, f'{self.label}: arrivano {num(max(0, v))} V, ne servono almeno 3,7: non si accende.', 'error', self.id)
            return b''
        if 3.3 < sheet('ws2812b', 'vih') * v:
            self.sim.notes.add('vih' + self.id, f'{self.label}: con {num(v)} V di alimentazione i dati a 3,3 V sono al limite. Serve un adattatore di livello.', 'warning', self.id)
        n = min(len(self.px), len(raw) // 3)
        for i in range(n):
            g, r, b = raw[3 * i:3 * i + 3]
            self.px[i] = (r, g, b)
        self.load = self.current()
        self.sim.changed()
        return raw[3 * len(self.px):]

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)

    def problems(self):
        out = self.supply('5V', 'GND', 3.7)
        return out if self.wired('DIN') else out + ['Collega DIN a un GPIO']

    def state(self):
        on = self.powered() and any(any(p) for p in self.px)
        px = [''.join(f'{c:02x}' for c in (p if on else (0, 0, 0))) for p in self.px]
        top = max((max(p) for p in self.px), default=0) if on else 0
        mean = [sum(p[k] for p in self.px) for k in range(3)] if on else [0, 0, 0]
        m = max(mean)
        lit = sum(any(p) for p in self.px) if on else 0
        return dict(on=on, brightness=round((top / 255) ** .45, 3), pixels=px, color='#' + ''.join(f'{round(255 * c / m):02x}' for c in mean) if m else None,
                    volts=round(self.volts('5V', 'GND'), 2), value=f'{lit} LED accesi su {len(px)}')


class Load(Device):
    """Something that takes power between + and −, linear up to its rated point."""
    pins = (PinSpec('+', '+', 'power_in', 'load+'), PinSpec('-', '−', 'passive', 'load-'))

    def rated(self):
        return self.p['volts'], self.p['watt']

    def elements(self):
        v, w = self.rated()
        return {(self.id, 'load'): ('R', self.net('+'), self.net('-'), v * v / max(w, 1e-3))}

    def integrate(self, dt, ops):
        self.t += dt
        self.amps += dt * sum(w * self.amp(s, 'load') for w, s in ops)
        v, _ = self.rated()
        top = max((self.across(s, '+', '-') for _, s in ops), default=0.)
        self.watt = sum(w * self.amp(s, 'load') * self.across(s, '+', '-') for w, s in ops)
        if top > 1.25 * v:
            self.sim.notes.add('volts' + self.id, f'{self.label}: riceve {num(top)} V ma è da {num(v, 0)} V.', 'error', self.id)

    watt = 0.

    def share(self):
        return max(0., self.watt) / max(self.rated()[1], 1e-3)

    def problems(self):
        return [] if self.wired('+', '-') else ['Collega + e −']


class Lamp(Load):
    model, label, category, visual = 'lamp', 'Lampada o neon a bassa tensione', 'Luci', 'lamp'
    hint = 'Per i neon e le luci del terrario: si accende con un relè o un transistor'
    size, color = (300, 16, 16), '#fff6dc'
    note = 'Potenza, luce e calore li scegli tu: leggili sulla lampada vera. Solo bassa tensione: per i 230 V usa apparecchi certificati.'
    params = (Param('volts', 'Tensione', 12, 'V', min=3, max=48), Param('watt', 'Potenza', 8, 'W', min=.1, max=200), Param('lux', 'Luce che arriva ai sensori', 2000, 'lux', min=0, max=100000),
              Param('heat', 'Quota di potenza che scalda', 70, '%', min=0, max=100), Param('color', 'Colore', '#fff6dc', kind='color'))

    def tick(self, dt):
        self.sim.world.heat_w += max(0., self.watt) * self.p['heat'] / 100
        self.sim.world.lamp_lux += self.p['lux'] * min(1., self.share())

    def state(self):
        k = min(1., self.share())
        return dict(on=k > .002, brightness=round(k ** .5, 3), color=self.p['color'], volts=round(self.volts('+', '-'), 2), value=f'{num(self.watt)} W' if k > .002 else 'Spenta')


class Strip12(Load):
    model, label, category, visual = 'led_strip_12v', 'Striscia LED 12 V (un colore)', 'Luci', 'strip'
    hint = 'Luce continua a 12 V, comandata da un transistor'
    size, color, sheets = (500, 8, 2), '#fff0c4', ('led_strip_12v',)
    note = 'Consumo dal datasheet di una striscia 3528 da 60 LED al metro: altre consumano di più.'
    params = (Param('meters', 'Lunghezza', .5, 'm', min=.05, max=10, step=.05), Param('lux', 'Luce che arriva ai sensori', 500, 'lux', min=0, max=100000), Param('color', 'Colore', '#fff0c4', kind='color'))

    def rated(self):
        return sheet('led_strip_12v', 'vdd'), sheet('led_strip_12v', 'power_per_m') * self.p['meters']

    def tick(self, dt):
        self.sim.world.lamp_lux += self.p['lux'] * min(1., self.share())

    state = Lamp.state
