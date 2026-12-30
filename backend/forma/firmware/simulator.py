"""One running program: the compiled sketch, the drawn circuit, the parts and the air around them.

The sketch runs in its own process on virtual time. It advances one slice, tells what it did to its
pins (with the exact instant) and waits. Between two events the circuit is constant (PWM = weighted
mix of operating points), so fast blinking and software PWM give the right average."""
from __future__ import annotations

import os
import selectors
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from pathlib import Path

from ..domain.firmware import Environment
from ..domain.models import Project
from .circuit import solve
from .devices import MODELS, Notes, World, model_of
from .devices.boards import Board

SILENCE = 4.          # real seconds without a word from the program: it is stuck
NET_POWER = ('power_out', 'ground')


class Bench:
    """Circuit and parts, without the program (also used for the wiring check)."""
    IT = dict(red='rosso', green='verde', blue='blu')

    def __init__(self, project: Project):
        self.project = p = project
        fw = p.firmware
        self.notes = Notes()
        env = fw.environment if fw else Environment()
        self.world = World(ambient_c=env.ambient_c, temperature_c=env.temperature_c, humidity=env.humidity, light_lux=env.light_lux,
                           volume_l=env.volume_l, loss_w_per_k=env.loss_w_per_k, react=env.react)
        comps = {c.id: c for c in p.components}
        pin_net = {(e.instance_id, e.pin): n.id for n in p.nets for e in n.endpoints}
        self._net, self.unknown = {}, []
        binds = fw.devices if fw else {}
        self.devices, boards = {}, []
        todo = []
        for i in p.instances:
            b = binds.get(i.id)
            model = (b.model if b and b.model else None) or model_of(i.component_id)
            if model not in MODELS:
                self.unknown.append(i)
                continue
            cls = MODELS[model]
            have = {q.number: q for q in comps[i.component_id].pins}
            for q in cls.pins:
                real = (b.pins.get(q.number) if b else None) or (q.number if q.number in have else next((h.number for h in have.values() if h.name.upper() == q.number.upper()), None))
                if real is not None and (i.id, real) in pin_net:
                    self._net[i.id, q.number] = pin_net[i.id, real]
            todo.append((i, cls, dict(b.params) if b else {}))
            if issubclass(cls, Board):
                boards.append(i.id)
        want = fw.board if fw else None
        self.board_id = want if want in boards else boards[0] if boards else None
        self.ground = 'gnd'
        if self.board_id:
            cls = next(c for i, c, _ in todo if i.id == self.board_id)
            g = [q.number for q in cls.pins if q.kind == 'ground']
            self.ground = next((self._net[self.board_id, q] for q in g if (self.board_id, q) in self._net), 'gnd')
        for i, cls, values in todo:
            if issubclass(cls, Board) and i.id != self.board_id:
                self.notes.add('board' + i.id, f'{i.label}: si simula una sola scheda alla volta, questa resta spenta.', 'info', i.id)
                continue
            self.devices[i.id] = cls(i.id, i.label, values, self)
        self.board: Board | None = self.devices.get(self.board_id)
        if self.board:
            self._net.setdefault((self.board_id, 'GND'), self.ground)
        self.on_net = {}
        for (i, q), n in self._net.items():
            if i in self.devices:
                self.on_net.setdefault(n, []).append((self.devices[i], q))
        self._near = {}
        self._cache = OrderedDict()
        self.ops = []
        self.stale = True

    # -- netlist
    def net_of(self, id, pin):
        return self._net.get((id, pin)) or f'{id}/{pin}'

    def connected(self, id, pin):
        """The pin shares a net with another known part."""
        n = self._net.get((id, pin))
        return n is not None and any(d.id != id or q != pin for d, q in self.on_net.get(n, ()))

    def _strong(self, net):
        return net == self.ground or any(isinstance(d, Board) or d.model in ('power_supply', 'mosfet', 'relay_module') for d, _ in self.on_net.get(net, ()))

    def limited(self, id, pin=None):
        """A resistor sits in series with the LED: one of its nets leads only through a resistor."""
        nets = [self.net_of(id, pin or 'A'), self.net_of(id, 'K')]
        return any(not self._strong(n) for n in nets)

    def near(self, net):
        """Nets joined to this one by resistors, without crossing supply or ground (signals through a series resistor)."""
        if net not in self._near:
            seen, todo = {net}, [net]
            stop = {self.ground} | {n for n, ds in self.on_net.items() if any(next(p for p in d.pins if p.number == q).kind in NET_POWER for d, q in ds)}
            while todo:
                n = todo.pop()
                for d, q in self.on_net.get(n, ()):
                    if d.model == 'resistor' and d.p['ohm'] <= 50_000:
                        m = self.net_of(d.id, '2' if q == '1' else '1')
                        if m not in seen and m not in stop:
                            seen.add(m)
                            todo.append(m)
            self._near[net] = seen
        return self._near[net]

    def linked(self, a, b):
        """Same net, or a resistor directly between the two."""
        return a == b or any(d.model == 'resistor' and self.net_of(d.id, '2' if q == '1' else '1') == b for d, q in self.on_net.get(a, ()))

    def gpio_on(self, net):
        for d, q in self.on_net.get(net, ()):
            if d is self.board and q.startswith('GPIO'):
                return int(q[4:])
        return None

    def signal(self, net):
        """What the board, or a PWM board, drives on this wire, straight or through a resistor."""
        for n in self.near(net):
            g = self.gpio_on(n)
            if g is not None and g in self.board.drive:
                return self.board.drive[g]
            for d, q in self.on_net.get(n, ()):
                if hasattr(d, 'output'):                         # a channel of a PWM board
                    return d.output(q)
        return None

    def at_gpio(self, gpio, method):
        """(device, pin) wired to a GPIO that know ``method``."""
        out = []
        for n in self.near(self.net_of(self.board_id, f'GPIO{gpio}')):
            out += [(d, q) for d, q in self.on_net.get(n, ()) if hasattr(d, method)]
        return out

    # -- operating point
    def changed(self):
        self.stale = True

    def solve(self):
        """Weighted operating points now: one, or one per interval between PWM edges."""
        if not self.stale:
            return self.ops
        self.stale = False
        pwm = self.board.pwm_pins() if self.board else {}
        cuts = sorted({0., 1., *(d[2] for d in pwm.values())})
        flags = tuple((d.id, d.flags()) for d in self.devices.values() if d is not self.board)
        fixed = tuple((g, d) for g, d in self.board.flags() if d[0] != 'pwm') if self.board else ()
        ops = []
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 1e-9:
                continue
            lev = {g: int(d[2] >= b - 1e-12) for g, d in pwm.items()}
            key = (flags, fixed, tuple(sorted(lev.items())))
            s = self._cache.get(key)
            if s is None:
                el = {}
                for d in self.devices.values():
                    el.update(d.elements(lev) if d is self.board else d.elements())
                s = self._cache[key] = solve(el, self.ground)
                if len(self._cache) > 400:
                    self._cache.popitem(last=False)
            ops.append((b - a, s))
        self.ops = ops
        return ops

    def advance(self, dt):
        """The circuit stays as it is for ``dt`` seconds."""
        if dt <= 0:
            return
        ops = self.solve()
        for d in self.devices.values():
            d.integrate(dt, ops)

    def problems(self):
        out = []
        for d in self.devices.values():
            if d is not self.board:
                out.append((d, d.problems()))
        return out


def sandbox(binary: Path):
    """Command that runs the sketch without network, files or other programs."""
    if sys.platform == 'darwin' and os.path.exists('/usr/bin/sandbox-exec'):
        b = str(binary.resolve())
        rule = (f'(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read* (subpath "/Users") (subpath "/Volumes"))'
                f'(allow file-read* (literal "{b}"))(allow file-read-metadata)(deny process-fork)(deny process-exec*)(allow process-exec* (literal "{b}"))'
                '(deny mach-lookup)(deny signal)')
        return ['/usr/bin/sandbox-exec', '-p', rule, b]
    return [str(binary)]


class Program:
    """The process of the sketch and its line protocol."""

    def __init__(self, binary):
        if '"' in str(binary):
            raise ValueError('Percorso della cartella dati non valido')
        self.proc = subprocess.Popen(sandbox(binary), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd='/' if os.name != 'nt' else None,
                                     env={'PATH': '/usr/bin:/bin'}, bufsize=0)
        self.buf = b''
        self.lines = []
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.proc.stdout, selectors.EVENT_READ)

    def send(self, line: str):
        try:
            self.proc.stdin.write(line.encode() + b'\n')
        except (BrokenPipeError, OSError):
            pass                        # its last words are still in the pipe

    def read(self):
        """Next line, None at the end, TimeoutError when it says nothing for too long."""
        while not self.lines:
            if not self.sel.select(SILENCE):
                raise TimeoutError
            data = os.read(self.proc.stdout.fileno(), 1 << 16)
            if not data:
                return None
            self.buf += data
            if len(self.buf) > 32_000_000:
                raise TimeoutError
            *done, self.buf = self.buf.split(b'\n')
            self.lines = [x.decode('ascii', 'replace') for x in reversed(done) if x]
        return self.lines.pop()

    def stop(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=5)
        self.sel.close()
        self.proc.stdin.close()
        self.proc.stdout.close()


class Simulator(Bench):
    def __init__(self, project: Project, binary: Path):
        super().__init__(project)
        if not self.board:
            raise ValueError('Nel progetto manca la scheda ESP32: aggiungila dai componenti')
        self.binary = binary
        self.lock = threading.RLock()
        self.used = time.monotonic()
        self.nvs = {}
        self.flash = {}              # files of LittleFS: hex path -> hex content
        self.epoch = time.time()
        self.program = None
        self.total = 0.              # seconds of the whole session, restarts included
        self.boot = 0.               # session time of the last power on
        self.at = 0.                 # program time already integrated
        self.error = None
        self.restarts = 0
        self.serial = []
        self.http = None
        self.web = False
        self.last = {}
        self.mark = 0.
        self._start()

    # -- program
    def _start(self):
        self.board.drive.clear()
        self.board.mode.clear()
        self.board.latch.clear()
        self.changed()
        self.at, self.adc = 0., set()
        self.boot = self.total
        self.program = Program(self.binary)
        early = []                                               # pins touched by global objects, before setup()
        while (r := self.program.read()) is not None and r[0] in 'MWPVXSQ' and len(early) < 1000:
            early.append(r)
        if r is None or not r.startswith('D'):
            return self._fail('Il programma non parte')
        for s in early:
            self._event(s)

    def _fail(self, text):
        self.error = text
        self.notes.add('stop', f'Programma fermo: {text}', 'error', self.board_id)
        self.program.stop()

    def close(self):
        with self.lock:
            self.program.stop()

    def reset(self):
        """Power off and on: broken parts come back new, saved preferences stay."""
        with self.lock:
            self.program.stop()
            world, old = self.world, self.devices
            nvs, flash, total = self.nvs, self.flash, self.total
            Bench.__init__(self, self.project)
            self.world = world
            for k, d in self.devices.items():
                d.p = old[k].p
            self.nvs, self.flash, self.total, self.error, self.restarts, self.serial, self.last, self.web = nvs, flash, total, None, 0, [], {}, False
            self._start()
            return self.step(1, {}, {}, '')

    def _to(self, us):
        t = int(us) / 1e6
        if t > self.at:
            self.advance(t - self.at)
            self.at = t

    def _drive(self, gpio, state):
        b = self.board
        if gpio not in b.gpios:
            self.notes.add(f'nopin{gpio}', f'Il programma usa GPIO{gpio}, che su questa scheda non c’è.', 'error', self.board_id)
            return
        if gpio in b.input_only and state[0] not in ('z',):
            self.notes.add(f'input{gpio}', f'GPIO{gpio} può solo leggere: non ha uscita né pull-up.', 'error', self.board_id)
            state = ('z',)
        old = b.drive.get(gpio)
        if old == state:
            return
        b.drive[gpio] = state
        self.changed()
        if state[0] in ('out', 'od') or (old and old[0] in ('out', 'od')):
            for d, q in self.at_gpio(gpio, 'edge'):
                d.edge(self.at, q, state[0] == 'out' and state[1] > 1.65)

    def _event(self, s):
        k, _, rest = s.partition(' ')
        t, _, rest = rest.partition(' ')
        self._to(t)
        b = self.board
        if k == 'W':
            g, v = map(int, rest.split())
            m = b.mode.get(g)
            if m is not None:
                b.latch[g] = v
            if m is None:                              # core 3.x ignores it
                self.notes.add(f'mode{g}', f'digitalWrite su GPIO{g} prima di pinMode({g}, OUTPUT): la scheda lo ignora.', 'error', self.board_id)
            elif m & 2:                                  # an output
                self._drive(g, ('od',) if m & 0x10 and not v else ('z',) if m & 0x10 else ('out', 3.3 if v else 0.))
            else:
                self.notes.add(f'in{g}', f'digitalWrite su GPIO{g} mentre è un ingresso: il pin non si accende. Serve pinMode({g}, OUTPUT).', 'info', self.board_id)
        elif k == 'M':
            g, m = map(int, rest.split())
            b.mode[g] = m
            v = b.latch.get(g, 0)
            self._drive(g, ('z',) if m & 0x10 and v else ('od',) if m & 0x10 else ('out', 3.3 * v) if m & 2 else ('up',) if m & 4 else ('down',) if m & 8 else ('z',))
        elif k == 'P':
            g, f, d = rest.split()
            b.mode[int(g)] = 3
            self._drive(int(g), ('pwm', float(f), float(d)))
        elif k == 'V':
            g, v = rest.split()
            if int(g) in b.dac:
                b.mode[int(g)] = 3
                self._drive(int(g), ('out', float(v)))
            else:
                self.notes.add(f'dac{g}', f'GPIO{g} non ha l’uscita analogica (dacWrite): usa analogWrite.', 'error', self.board_id)
        elif k == 'A':
            g = int(rest)
            if g not in b.adc:
                self.notes.add(f'adc{g}', f'GPIO{g} non può leggere tensioni: usa uno fra {", ".join(f"GPIO{x}" for x in sorted(b.adc))}.', 'error', self.board_id)
            else:
                self.adc.add(g)
                if g in b.adc_wifi:
                    self.notes.add(f'adc2{g}', f'GPIO{g} appartiene al secondo convertitore (ADC2): non è affidabile, soprattutto con il Wi-Fi acceso. Meglio un altro pin.', 'info', self.board_id)
        elif k == 'X':
            g, data = rest.split()
            hit = self.at_gpio(int(g), 'data')
            raw = b'' if data == '-' else bytes.fromhex(data)
            if not hit:
                self.notes.add(f'pix{g}', f'Il programma manda colori a GPIO{g} ma lì non è collegata nessuna striscia.', 'warning', self.board_id)
            for d, q in hit:
                if q == 'DIN':
                    self._chain(d, raw)
        elif k == 'S':
            self.serial.append(bytes.fromhex(rest).decode('utf-8', 'replace'))
        elif k == 'Q':
            self.program.send(self._answer(rest) or '-')
        elif k == 'K':
            ns, key, v = rest.split()
            if v == '!':
                self.nvs.get(ns, {}).pop(key, None)
            else:
                self.nvs.setdefault(ns, {})[key] = '' if v == '-' else v
        elif k == 'F':
            path, v = rest.split()
            if v == '!':
                self.flash.pop(path, None)
            else:
                self.flash[path] = '' if v == '-' else v
        elif k == 'L':
            id, _, text = rest.partition(' ')
            self.notes.add('prog-' + id, text.replace("e' ", 'è '), 'info')
        elif k == 'H':
            self.web = True
        elif k == 'h':
            code, kind, body = rest.split()
            self.http = dict(status=int(code), content_type=bytes.fromhex(kind).decode('utf-8', 'replace'), body='' if body == '-' else bytes.fromhex(body).decode('utf-8', 'replace'))

    def _chain(self, strip, raw):
        for _ in range(20):
            raw = strip.data(raw)
            if not raw or not strip.wired('DOUT'):
                return
            n = strip.net('DOUT')
            strip = next((d for m in self.near(n) for d, q in self.on_net.get(m, ()) if q == 'DIN' and hasattr(d, 'data')), None)
            if strip is None:
                return

    # -- questions of the program
    def _inputs(self):
        ops = self.solve()
        out = []
        for g, d in self.board.drive.items():
            if d[0] in ('z', 'up', 'down', 'od'):
                n = self.net_of(self.board_id, f'GPIO{g}')
                v = sum(w * s.v.get(n, 0.) for w, s in ops)
                if v > 3.7:
                    self.notes.add(f'hi{g}', f'Su GPIO{g} arrivano {v:.1f} V: l’ESP32 regge 3,3 V, il pin vero si romperebbe.'.replace('.', ',', 1), 'error', self.board_id)
                out.append(f'{g}:{v:.4f}')
        for g in self.adc:
            if g not in self.board.drive:
                n = self.net_of(self.board_id, f'GPIO{g}')
                out.append(f'{g}:{sum(w * s.v.get(n, 0.) for w, s in ops):.4f}')
        return ' '.join(out)

    def _answer(self, q):
        a = q.split()
        if a[0] == 'in':
            return self._inputs() or '0:0'
        if a[0] == 'dht':
            hit = self.at_gpio(int(a[1]), 'dht')
            if not hit:
                self.notes.add('dht' + a[1], f'Il programma cerca un sensore DHT su GPIO{a[1]} ma lì non c’è: le letture sono «nan».', 'warning', self.board_id)
                return None
            r = hit[0][0].dht(int(a[2]))
            return r and f'{r[0]} {r[1]}'
        if a[0] == 'ds':
            r = [v for v in (d.onewire() for d, _ in self.at_gpio(int(a[1]), 'onewire')) if v is not None]
            return str(r[int(a[2])]) if int(a[2]) < len(r) else None
        if a[0] == 'pulse':
            for d, p in self.at_gpio(int(a[1]), 'pulse'):
                r = d.pulse(self.at, int(a[2])) if p == 'ECHO' else None
                if r and r[0] <= int(a[3]):
                    return f'{r[0]} {r[1]}' if r[0] + r[1] <= int(a[3]) else f'{a[3]} 0'
            return f'{a[3]} 0'
        if a[0] == 'i2c':
            return self._i2c(int(a[1]), int(a[2]), int(a[3]), b'' if a[4] == '-' else bytes.fromhex(a[4]), int(a[5]))
        if a[0] == 'nvs':
            return ''.join(f'{k}={v};' for k, v in self.nvs.get(a[1], {}).items()) or ';'
        if a[0] == 'fs':
            return ''.join(f'{k}={v};' for k, v in self.flash.items()) or ';'
        if a[0] == 'time':
            return f'{self.epoch + self.total:.3f}'
        if a[0] == 'tz':
            return str(-(time.altzone if time.localtime().tm_isdst else time.timezone))
        return None

    def _i2c(self, sda, scl, addr, data, want):
        a, b = self.near(self.net_of(self.board_id, f'GPIO{sda}')), self.near(self.net_of(self.board_id, f'GPIO{scl}'))
        seen = False
        for d in self.devices.values():
            if hasattr(d, 'i2c') and d.address() == addr:
                seen = True
                x, y = d.net('SDA'), d.net('SCL')
                if x in a and y in b:
                    if not d.powered():
                        break
                    r = d.i2c(data, want)
                    return '2 ' if r is None else '0 ' + r.hex()
                if x in b and y in a:
                    self.notes.add('swap' + d.id, f'{d.label}: SDA e SCL sono scambiati.', 'error', d.id)
        if not seen:
            others = [f'0x{d.address():02X}' for d in self.devices.values() if hasattr(d, 'i2c')]
            if data or want:
                self.notes.add(f'i2c{addr}', f'Nessun componente risponde all’indirizzo 0x{addr:02X}.' + (f' Nel circuito ci sono: {", ".join(others)}.' if others else ''), 'warning', self.board_id)
        return '2 '

    # -- time
    def _slice(self, dt, serial=''):
        """The program and the parts go on by ``dt`` seconds."""
        end = self.at + dt
        self.program.send(f'run {round(end * 1e6)} {serial.encode().hex() or "-"} {self._inputs()}')
        while True:
            try:
                s = self.program.read()
            except TimeoutError:
                return self._fail('è bloccato in un ciclo senza fine. Dentro i cicli lunghi metti un delay() o leggi millis()')
            if s is None:
                return self._fail('si è chiuso all’improvviso')
            if s[0] == 'D':
                self._to(s.split()[1])
                return None
            if s[0] == 'E':
                self._to(s.split()[1])
                return self._fail(s.split(' ', 2)[2])
            if s[0] == 'Z':
                self._to(s.split()[1])
                self.program.stop()
                self.restarts += 1
                self.serial.append('\n--- riavvio della scheda ---\n')
                if self.restarts > 50:
                    return self._fail('la scheda continua a riavviarsi')
                self.total += self.at - self.mark
                self.mark = 0.
                return self._start()
            self._event(s)

    def step(self, dt_ms, inputs, environment, serial):
        with self.lock:
            self.used = time.monotonic()
            for id, values in inputs.items():
                d = self.devices.get(id)
                if d is None:
                    raise ValueError('Componente non trovato nella simulazione')
                for k, v in values.items():
                    d.set(k, v)
                self.changed()
            for k, v in environment.items():
                if k not in ('ambient_c', 'temperature_c', 'humidity', 'light_lux', 'react', 'volume_l', 'loss_w_per_k'):
                    raise ValueError(f'Valore dell’ambiente sconosciuto: {k}')
                Environment.model_validate({k: v})
                setattr(self.world, k, bool(v) if k == 'react' else float(v))
                if k == 'humidity':
                    self.world.rest_humidity = float(v)
            frames, dt = [], dt_ms / 1000
            n = max(1, min(100, round(dt / .01)))
            every = max(1, n // 50, round(.02 / (dt / n)))
            started = time.monotonic()
            for i in range(n):
                if self.error:
                    break
                self.mark = self.at
                self._slice(dt / n, serial if i == 0 else '')
                self.total += self.at - self.mark
                for d in self.devices.values():
                    d.tick(dt / n)
                self.world.tick(dt / n)
                if (i + 1) % every == 0 or i == n - 1:
                    diff = {}
                    for id, d in self.devices.items():
                        if d.t or id not in self.last:
                            s = d.frame()
                            if s != self.last.get(id):
                                self.last[id] = diff[id] = s
                    if diff:
                        frames.append(dict(t_ms=round(1000 * self.total, 1), devices=diff))
                if time.monotonic() - started > 8:       # too heavy for this speed: the clock slows down
                    self.notes.add('slow', 'Il programma è pesante: il tempo simulato rallenta.', 'info')
                    break
            out = ''.join(self.serial)
            self.serial = []
            if len(out) > 200_000:
                out = '…' + out[-200_000:]
            if self.error:
                self.board.drive = {}
                self.changed()
            return dict(time_ms=round(1000 * self.total, 1), running=self.error is None, error=self.error, frames=frames, devices=dict(self.last),
                        pins=self.board.table(), serial=out, warnings=list(self.notes.items.values()), environment=self.world.dump(), web=self.web)

    def request(self, method, path, body, headers=None):
        """Question to the web server of the sketch; time goes on until it answers."""
        with self.lock:
            self.used = time.monotonic()
            if self.error:
                raise ValueError('Il programma è fermo')
            if not self.web:
                raise ValueError('Il programma non ha ancora avviato un server web (server.begin())')
            self.http = None
            heads = ''.join(f'{k}:{v}\n' for k, v in (headers or {}).items())
            self.program.send(f'http {method} {path.encode().hex()} {body.encode().hex()} {heads.encode().hex()}')
            for _ in range(500):
                self.mark = self.at
                self._slice(.01)
                self.total += self.at - self.mark
                for d in self.devices.values():
                    d.tick(.01)
                self.world.tick(.01)
                if self.http or self.error:
                    break
            if not self.http:
                raise ValueError('Il server del programma non risponde: manca server.handleClient() nel loop?')
            return self.http


def defines(board: type[Board]):
    return {'FORMA_LED': board.led, 'FORMA_SDA': board.sda, 'FORMA_SCL': board.scl, 'FORMA_A0': 0 if board.chip == 'esp32c3' else 36,
            'CONFIG_IDF_TARGET_ESP32C3' if board.chip == 'esp32c3' else 'CONFIG_IDF_TARGET_ESP32': 1}

