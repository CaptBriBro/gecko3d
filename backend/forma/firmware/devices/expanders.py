"""PCA9685: sixteen PWM channels on two wires, used for many servos."""
from __future__ import annotations

from .base import Param, PinSpec, sheet
from .sensors import GND, V33, I2c


class Pca9685(I2c):
    model, label, category, visual = 'pca9685', 'Scheda PCA9685, 16 servi', 'Motori', 'module'
    real = 'pca9685'
    hint = 'Comanda fino a 16 servi con due soli fili'
    size, color, sheets, vmin, idle_a = (62.2, 25.4, 12), '#1d4f8a', ('pca9685',), 2.3, .01
    note = 'I servi prendono corrente dal morsetto V+, mai dai 3,3 V. Nella simulazione i canali comandano servi ed ESC, non LED.'
    params = (Param('address', 'Indirizzo', '0x40', kind='choice', options=tuple((f'0x{a:02x}', f'0x{a:02X}') for a in range(0x40, 0x48))),)
    pins = (GND, V33, PinSpec('SDA', 'SDA', 'bidirectional', 'sda'), PinSpec('SCL', 'SCL', 'input', 'scl'), PinSpec('V+', 'V+ (servi)', 'passive', 'free'),
            *(PinSpec(f'CH{k}', f'Canale {k}', 'output', 'free') for k in range(16)))
    PRESCALE = 0xFE

    def __init__(self, *a):
        super().__init__(*a)
        self.reg = bytearray(256)
        self.reg[0], self.reg[1], self.reg[self.PRESCALE], self.at = 0x11, 0x04, sheet('pca9685', 'prescale'), 0
        for k in range(16):
            self.reg[9 + 4 * k] = 0x10                         # every channel full off

    def i2c(self, data, want):
        if data:
            self.at = data[0]
            for v in data[1:]:
                self.write(self.at, v)
                self.next()
        out = bytearray()
        for _ in range(want):
            out.append(0 if 0xFA <= self.at <= 0xFD else self.reg[self.at])
            self.next()
        return bytes(out)

    def next(self):
        if self.reg[0] & 0x20:                                 # auto-increment
            self.at = 0 if self.at in (0x45, 0xFF) else self.at + 1

    def write(self, r, v):
        if r == 0:
            v &= 0x7F                                          # writing 1 to RESTART clears it
        elif r == self.PRESCALE:
            if not self.reg[0] & 0x10:
                self.sim.notes.add('pre' + self.id, f'{self.label}: la frequenza si può cambiare solo con il chip a riposo. Il comando è stato ignorato.', 'warning', self.id)
                return
            v = max(3, v)
        elif 0xFA <= r <= 0xFD:                                # all channels at once
            for k in range(16):
                self.reg[6 + 4 * k + r - 0xFA] = v
            return
        elif 0x46 <= r < 0xFA:
            return
        self.reg[r] = v

    def hz(self):
        return sheet('pca9685', 'osc') * 1e6 / 4096 / (self.reg[self.PRESCALE] + 1)

    def output(self, pin):
        """Signal on a channel, in the form the board uses for its GPIOs."""
        if not pin.startswith('CH') or not self.powered():
            return None
        a, b, c, d = self.reg[6 + 4 * int(pin[2:]):10 + 4 * int(pin[2:])]
        on, off = a | (b & 15) << 8, c | (d & 15) << 8
        if self.reg[0] & 0x10 or d & 0x10:                     # asleep or full off
            return 'pwm', self.hz(), 0.
        return 'pwm', self.hz(), 1. if b & 0x10 else ((off - on) % 4096) / 4096

    def state(self):
        n = sum(1 for k in range(16) if (self.output(f'CH{k}') or (0, 0, 0))[2] > 0)
        return dict(on=n > 0, value=f'{n} canali attivi' if n else 'Ferma') if self.powered() else self.off()
