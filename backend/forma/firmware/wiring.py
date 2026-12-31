"""Adds a simulated part to the project and wires it to the board, extending the nets already drawn."""
from __future__ import annotations

from uuid import uuid4

from ..domain.firmware import DeviceBinding, FirmwareProject
from ..domain.models import Endpoint, Instance, Net, Pin, Project
from .devices import KNOWN, MODELS, component, model_of, sheet
from .devices.boards import Board
from .devices.lights import Led, LedRgb, Load

E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
COLORS = dict(gnd='#9da7bb', v33='#ed9c70', v5='#e06a5c', vx='#d9577a')
WIRES = ('#65c5b2', '#e4c676', '#76a6df', '#c0a3de', '#8fd070', '#e59ac0')
BY_MOSFET = ('fan_5v', 'motor_coreless', 'led_strip_12v', 'buzzer_active')
POWER_NOTES = dict(
    lipo_1s='non l’ho collegata: falla passare da un caricabatterie (TP4056, B+ e B−) e poi da un convertitore.',
    cell_18650='non l’ho collegata: falla passare da un caricabatterie (TP4056, B+ e B−) e poi da un convertitore.',
    mt3608='IN− e OUT− alla massa. Collega IN+ alla batteria e OUT+ a ciò che deve alimentare; regola il trimmer prima del carico.',
    mp1584en='IN− e OUT− alla massa. Collega IN+ all’alimentatore e OUT+ al carico (per la scheda: al pin 5V, togliendo la USB).',
    tp4056='OUT− alla massa. B+ e B− vanno alla batteria, IN+ e IN− ai 5 V USB, OUT+ al convertitore o al circuito.')


def resistor_for(vf, amps=.008):
    """Next standard value that keeps the LED at about 8 mA from 3.3 V (never below 47 ohm)."""
    r = max(47., (3.3 - vf) / amps)
    d = 1
    while r > 82 * d:
        d *= 10
    return next(float(e * d) for e in E12 if e * d >= r - 1e-9)


class Wiring:
    def __init__(self, project: Project):
        self.p = project.model_copy(deep=True)
        if self.p.firmware is None:
            self.p.firmware = FirmwareProject()
        self.notes: list[str] = []
        self.board = self._board()
        self._complete()

    # -- project
    def _board(self):
        fw = self.p.firmware
        found = [i for i in self.p.instances if issubclass(MODELS.get(self.model(i) or '', object), Board)]
        b = next((i for i in found if i.id == fw.board), found[0] if found else None)
        if b:
            fw.board = b.id
        return b

    def _complete(self):
        """The catalogue's first ESP32 lists six contacts only: add the missing ones in the free places of its two rows."""
        c = self.board and next(c for c in self.p.components if c.id == self.board.component_id)
        if not c or c.id not in KNOWN or c.verified:
            return
        have = {q.number.upper() for q in c.pins} | {q.name.upper() for q in c.pins}
        places = [(x, round(8 - 2.54 * k, 2)) for x in (-8, 8) for k in range(8)]
        free = [a for a in places if all(abs(a[0] - q.x) + abs(a[1] - q.y) > 1 for q in c.pins)]
        missing = [q for q in self.spec.pins if q.number.upper() not in have]
        for q, (x, y) in zip(missing, free):
            c.pins.append(Pin(number=q.number, name=q.name, kind=q.kind, voltage=q.voltage, x=x, y=y))
        if missing:
            self.notes.append(f'{c.name}: ho aggiunto i contatti che mancavano nella scheda. La posizione nel disegno è indicativa.')

    def model(self, i: Instance):
        b = self.p.firmware.devices.get(i.id)
        return (b.model if b and b.model else None) or model_of(i.component_id)

    @property
    def spec(self) -> type[Board]:
        return MODELS[self.model(self.board)]

    def put(self, model, params=None, label=None) -> Instance:
        c = component(model)
        cls = MODELS[model]
        if c.id not in {x.id for x in self.p.components}:
            if len(self.p.components) >= 100:
                raise ValueError('Troppi tipi di componente nel progetto (massimo 100)')
            self.p.components.append(c.model_copy(deep=True))
        if len(self.p.instances) >= 100:
            raise ValueError('Troppi componenti nel progetto (massimo 100)')
        sizes = {x.id: x for x in self.p.components}
        right = max((i.x + max(sizes[i.component_id].width, sizes[i.component_id].length) / 2 for i in self.p.instances), default=-5 - c.width / 2)
        n = sum(i.component_id == c.id for i in self.p.instances) + 1
        base = label or cls.label.split(' (')[0]
        i = Instance(id=str(uuid4()), component_id=c.id, label=base if n == 1 else f'{base} {n}', x=round(right + 5 + max(c.width, c.length) / 2, 2), y=0)
        self.p.instances.append(i)
        known = {q.id: q for q in cls.params}
        values = {}
        for k, v in (params or {}).items():
            if k not in known:
                raise ValueError(f'{cls.label}: il valore «{k}» non esiste')
            values[k] = known[k].clean(v)
        self.p.firmware.devices[i.id] = DeviceBinding(model=model, params=values)
        if issubclass(cls, Board) and self.board is None:
            self.board = i
            self.p.firmware.board = i.id
            self.p.firmware.fqbn = self.p.firmware.fqbn or cls.fqbn
        return i

    def net(self, i, pin):
        return next((n for n in self.p.nets if any(e.instance_id == i.id and e.pin == pin for e in n.endpoints)), None)

    def join(self, name, color, *ends):
        """Connects (instance, pin) couples, on the net that one of them already has."""
        have = {id(n): n for n in (self.net(i, p) for i, p in ends) if n}
        if len(have) > 1:
            raise ValueError(f'Per collegare {name} bisognerebbe unire due collegamenti diversi: fallo a mano nell’elettronica')
        free = [Endpoint(instance_id=i.id, pin=p) for i, p in ends if not self.net(i, p)]
        if have:
            next(iter(have.values())).endpoints.extend(free)
        else:
            if len(self.p.nets) >= 200:
                raise ValueError('Troppi collegamenti nel progetto (massimo 200)')
            self.p.nets.append(Net(name=name[:60], color=color, endpoints=free))

    def pin_of(self, i, wanted):
        """Pin number on the project's own component (older boards may lack some)."""
        c = next(c for c in self.p.components if c.id == i.component_id)
        return next((q.number for q in c.pins if q.number == wanted or q.name.upper() == wanted.upper()), None)

    # -- board
    def rail(self, kind, *ends):
        """GND, 3V3 or 5V of the board."""
        names = dict(gnd=['GND', 'GND2'], v33=['3V3'], v5=['5V', 'VIN'])[kind]
        pin = next((q for q in (self.pin_of(self.board, n) for n in names) if q), None)
        if pin is None:
            raise ValueError(f'La scheda di questo progetto non ha il pin {names[0]}: usa una scheda della libreria')
        self.join(dict(gnd='GND', v33='3V3', v5='5V')[kind], COLORS[kind], (self.board, pin), *ends)

    def gpio(self, want=None, adc=False, out=False):
        """A free GPIO: the one asked for, or the most harmless one."""
        s = self.spec
        free = [g for g in s.gpios if self.pin_of(self.board, f'GPIO{g}') and not self.net(self.board, self.pin_of(self.board, f'GPIO{g}'))]
        if want not in (None, ''):
            t = str(want).upper().replace('GPIO', '').strip()
            if not t.isdigit() or int(t) not in s.gpios:
                raise ValueError(f'GPIO{t} non c’è su questa scheda')
            g = int(t)
            if g not in free:
                raise ValueError(f'GPIO{g} è già collegato ad altro')
            if adc and g not in s.adc:
                raise ValueError(f'GPIO{g} non legge tensioni: scegli fra {", ".join(f"GPIO{x}" for x in sorted(s.adc))}')
            if out and g in s.input_only:
                raise ValueError(f'GPIO{g} può solo leggere')
            if g in s.avoid:
                self.notes.append(f'GPIO{g} {s.avoid[g]}: se puoi, usane un altro.')
            return g
        ok = [g for g in free if g not in s.avoid and not (out and g in s.input_only) and (not adc or g in s.adc)]
        if adc:
            ok.sort(key=lambda g: g in s.adc_wifi)
        else:                      # keep the analog pins for sensors that need them
            ok.sort(key=lambda g: (g in s.adc and g not in s.adc_wifi and g != 4, g in s.input_only))
        if not ok:
            raise ValueError('Non ci sono più GPIO liberi adatti su questa scheda')
        return ok[0]

    def to_gpio(self, g, *ends, name='Segnale'):
        used = sum(n.color in WIRES for n in self.p.nets)
        self.join(f'{name} GPIO{g}', WIRES[used % len(WIRES)], (self.board, self.pin_of(self.board, f'GPIO{g}')), *ends)

    def resistor(self, ohm):
        return self.put('resistor', dict(ohm=ohm), f'Resistenza {ohm / 1000:g}k'.replace('.', ',') if ohm >= 1000 else f'Resistenza {ohm:g} Ω')

    # -- parts
    def add(self, model, params=None, gpio=None, auto=True):
        """-> (instance, {model pin: gpio number})."""
        if model not in MODELS:
            raise ValueError('Componente sconosciuto')
        cls, gpio = MODELS[model], {k: v for k, v in (gpio or {}).items() if v not in (None, '')}
        if issubclass(cls, Board):
            i = self.put(model, params)
            if self.board is not i:
                self.notes.append('C’era già una scheda: la simulazione usa una sola scheda alla volta.')
            return i, {}
        if auto and self.board is None:
            self.put('esp32c3_supermini')
            self.notes.append('Ho aggiunto anche una scheda ESP32-C3 SuperMini.')
        i = self.put(model, params)
        if not auto or model in ('resistor', 'diode'):
            self.notes.append(f'{i.label}: aggiunto senza collegamenti. Collegalo nella scheda Elettronica.')
            return i, {}
        one = next(iter(gpio.values()), None)
        if issubclass(cls, Led):
            return i, self._led(i, cls, one)
        if issubclass(cls, LedRgb):
            used = {}
            for c, n in LedRgb.NAMES.items():
                g = self.gpio(gpio.get(c), out=True)
                r = self.resistor(resistor_for(sheet('led_rgb_5mm', 'vf_' + n)))
                self.to_gpio(g, (r, '1'), name=n)
                self.join(f'{i.label} {c}', WIRES[0], (r, '2'), (i, c))
                used[c] = g
            self.rail('gnd', (i, 'K'))
            self.notes.append('LED RGB: ' + ', '.join(f'{c} su GPIO{g}' for c, g in used.items()) + ', con tre resistenze.')
            return i, used
        if issubclass(cls, Load):
            return i, self._load(i, cls, one)
        if model == 'relay_module':
            g = self.gpio(one, out=True)
            self.rail('v5', (i, 'VCC'))
            self.rail('gnd', (i, 'GND'))
            self.to_gpio(g, (i, 'IN'), name='Relè')
            self.notes.append(f'{i.label} su GPIO{g}. Collega COM e NO a quello che deve accendere.')
            return i, {'IN': g}
        if model == 'mosfet':
            g = self.gpio(one, out=True)
            self.to_gpio(g, (i, 'G'), name='Comando')
            self.rail('gnd', (i, 'S'))
            self.notes.append(f'{i.label} su GPIO{g}. Collega il Drain al − del carico.')
            return i, {'G': g}
        if model in ('stepper_nema17', 'esc_brushless'):
            self._own_supply(i, cls, 12. if model == 'stepper_nema17' else 16., 2. if model == 'stepper_nema17' else 30.)
        if model in POWER_NOTES:
            for q in cls.pins:
                if q.role == 'gnd':
                    self.rail('gnd', (i, q.number))
            self.notes.append(f'{i.label}: {POWER_NOTES[model]}')
            return i, {}
        if model == 'power_supply':
            self.rail('gnd', (i, '-'))
            self.notes.append('Alimentatore con la massa in comune con la scheda.')
            return i, {}
        used = {}
        for q in cls.pins:
            if q.role == 'vcc33':
                self.rail('v33', (i, q.number))
            elif q.role == 'vcc5':
                self.rail('v5', (i, q.number))
            elif q.role == 'gnd':
                self.rail('gnd', (i, q.number))
            elif q.role in ('sda', 'scl'):
                g = self._bus(q.role)
                used[q.number] = g
                self.to_gpio(g, (i, q.number), name=q.role.upper())
            elif q.role in ('signal', 'adc', 'pwm'):
                g = self.gpio(gpio.get(q.number, one if len(gpio) == 1 and not used else None), adc=q.role == 'adc', out=q.role == 'pwm' or q.kind == 'input')
                used[q.number] = g
                if model == 'hc_sr04' and q.number == 'ECHO':
                    a, b = self.resistor(1000.), self.resistor(2000.)
                    self.join('ECHO 5 V', WIRES[1], (i, 'ECHO'), (a, '1'))
                    self.to_gpio(g, (a, '2'), (b, '1'), name='ECHO')
                    self.rail('gnd', (b, '2'))
                else:
                    self.to_gpio(g, (i, q.number), name=q.name)
                if model == 'ds18b20':
                    r = self.resistor(4700.)
                    self.to_gpio(g, (r, '1'))
                    self.rail('v33', (r, '2'))
                if model == 'ldr':
                    r = self.resistor(10000.)
                    self.to_gpio(g, (r, '1'))
                    self.rail('gnd', (r, '2'))
        self.notes.append(f'{i.label}: ' + ', '.join(f'{next(q.name for q in cls.pins if q.number == k)} su GPIO{g}' for k, g in used.items()) + '.')
        extra = dict(hc_sr04='Ho messo un partitore 1 kΩ / 2 kΩ: ECHO è a 5 V e l’ESP32 ne regge 3,3.', ds18b20='Ho messo la resistenza da 4,7 kΩ che la sonda richiede.', ldr='Ho messo una resistenza da 10 kΩ verso GND: insieme fanno un partitore.').get(model)
        if extra:
            self.notes.append(extra)
        if model == 'ws2812b' and float((params or {}).get('count', 8)) > 12:
            self.notes.append('Con tanti LED la porta USB non basta: aggiungi un alimentatore da 5 V con la massa in comune.')
        return i, used

    def _own_supply(self, i, cls, volts, amps):
        """Motors that need more than the board can give."""
        plus = next((s for s in self.p.instances if self.model(s) == 'power_supply' and abs(float(self.p.firmware.devices[s.id].params.get('volts', 12)) - volts) < .6), None) if self.p.firmware.devices else None
        if plus is None:
            plus = self.put('power_supply', dict(volts=volts, max_a=amps), f'Alimentatore {volts:g} V')
            self.rail('gnd', (plus, '-'))
            self.notes.append(f'Ho aggiunto un alimentatore da {volts:g} V con la massa in comune.')
        self.join(f'{volts:g} V', COLORS['vx'], (plus, '+'), (i, cls.pins[0].number))

    def _led(self, i, cls, want):
        g = self.gpio(want, out=True)
        ohm = resistor_for(sheet(cls.part, 'vf'))
        r = self.resistor(ohm)
        self.to_gpio(g, (r, '1'), name=i.label)
        self.join(f'{i.label} +', WIRES[0], (r, '2'), (i, 'A'))
        self.rail('gnd', (i, 'K'))
        self.notes.append(f'{i.label} su GPIO{g} con una resistenza da {ohm:g} Ω.')
        if sheet(cls.part, 'vf') > 3:
            self.notes.append(f'{i.label}: chiede circa {sheet(cls.part, "vf"):.1f} V, quasi tutti i 3,3 V della scheda, quindi farà poca luce.'.replace('.', ',', 1))
        return {'A': g}

    def _bus(self, role):
        s = self.spec
        g = getattr(s, role)
        pin = self.pin_of(self.board, f'GPIO{g}')
        n = pin and self.net(self.board, pin)
        ours = {i.id for i in self.p.instances if any(q.role == role for q in getattr(MODELS.get(self.model(i) or ''), 'pins', ()))}
        if pin and (n is None or any(e.instance_id in ours for e in n.endpoints)):
            return g
        for n in self.p.nets:                    # bus already on other pins
            on = {e.instance_id for e in n.endpoints}
            e = next((e for e in n.endpoints if e.instance_id == self.board.id), None)
            if e and any(x.instance_id in ours and x.pin.lower() == role for x in n.endpoints) and self.board.id in on:
                return int(e.pin.upper().replace('GPIO', ''))
        g = self.gpio()
        self.notes.append(f'{role.upper()} non è sul pin abituale: nel programma scrivi Wire.begin(SDA, SCL) con i pin giusti.')
        return g

    def _load(self, i, cls, want):
        """Lamp, heater, fan…: supply, then relay or transistor as switch."""
        dev = cls(i.id, i.label, dict(self.p.firmware.devices[i.id].params), None)
        v, w = dev.rated()
        plus = None
        if v > 5.5 or w > 1.5:
            for s in self.p.instances:
                b = self.p.firmware.devices.get(s.id)
                if b and b.model == 'power_supply' and abs(float(b.params.get('volts', 12)) - v) < .6:
                    plus = s
            if plus is None:
                plus = self.put('power_supply', dict(volts=v, max_a=max(1., round(1.5 * w / v + .4, 1))), f'Alimentatore {v:g} V')
                self.rail('gnd', (plus, '-'))
                self.notes.append(f'Ho aggiunto un alimentatore da {v:g} V con la massa in comune.')
        feed = lambda *e: self.join(f'{v:g} V', COLORS['vx'], (plus, '+'), *e) if plus else self.rail('v5', *e)
        g = self.gpio(want, out=True)
        if cls.model in BY_MOSFET:
            t = self.put('mosfet')
            self.to_gpio(g, (t, 'G'), name=i.label)
            self.rail('gnd', (t, 'S'))
            feed((i, '+'))
            self.join(f'{i.label} −', WIRES[3], (i, '-'), (t, 'D'))
            if cls.model in ('fan_5v', 'motor_coreless'):
                d = self.put('diode')
                self.join(f'{i.label} −', WIRES[3], (i, '-'), (d, 'A'))
                feed((d, 'K'))
            self.notes.append(f'{i.label} comandato da GPIO{g} con un transistor: HIGH accende, e con analogWrite() si regola.')
        else:
            t = self.put('relay_module')
            self.rail('v5', (t, 'VCC'))
            self.rail('gnd', (t, 'GND'), (i, '-'))
            self.to_gpio(g, (t, 'IN'), name=i.label)
            feed((t, 'COM'))
            self.join(f'{i.label} +', WIRES[3], (t, 'NO'), (i, '+'))
            self.notes.append(f'{i.label} comandato da GPIO{g} con un relè: LOW accende, HIGH spegne.')
        return {'signal': g}

    def done(self) -> Project:
        return Project.model_validate(self.p.model_dump())
