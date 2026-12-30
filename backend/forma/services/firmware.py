"""ESP32 programs: library, wiring, simulated sessions, real board. One service for UI and scripts."""
from __future__ import annotations

import atexit
import threading
import time
from pathlib import Path
from uuid import uuid4

from ..core.errors import NotFound
from ..domain.firmware import HttpProbe, StepRequest
from ..domain.models import Project
from ..firmware import commands, examples, robots
from ..firmware.boardtools import BoardTools
from ..firmware.devices import MODELS, describe
from ..firmware.devices.boards import Board
from ..firmware.simulator import Bench, Simulator, defines
from ..firmware.toolchain import CompileError, Toolchain, compiler
from ..firmware.wiring import Wiring

MAX_SESSIONS = 4
IDLE = 10 * 60          # seconds without steps: the page was closed


class FirmwareService:
    def __init__(self, folder: Path):
        self.toolchain = Toolchain(Path(folder) / 'build')
        self.board = BoardTools(Path(folder) / 'board')
        self.sessions: dict[str, Simulator] = {}
        self.lock = threading.Lock()
        atexit.register(self.close)

    # -- library and wiring
    def library(self):
        return dict(devices=[describe(m) for m in MODELS], examples=examples.listing(), boards=[m for m, c in MODELS.items() if issubclass(c, Board)])

    def status(self):
        core = self.board.core()
        msg = []
        if not compiler():
            msg.append('Per simulare serve il compilatore C++: sul Mac si installa con «xcode-select --install».')
        if not self.board.cli():
            msg.append('Per caricare sulla scheda vera installa Arduino IDE 2.')
        elif not core:
            msg.append('In Arduino IDE manca il pacchetto «esp32» di Espressif: aggiungilo dal gestore schede.')
        return dict(compiler=bool(compiler()), arduino_cli=bool(self.board.cli()), esp32_core=core, messages=msg)

    def add(self, project: Project, model, params, gpio, auto_wire):
        w = Wiring(project)
        i, _ = w.add(model, params, gpio, auto_wire)
        return dict(project=w.done(), instance_id=i.id, notes=w.notes)

    def example(self, project: Project, example_id):
        p, notes = examples.apply(project, example_id)
        return dict(project=p, notes=notes)

    def robot(self, project: Project, group, sketch=True):
        p, notes = robots.connect(project, group, sketch)
        return dict(project=p, notes=notes)

    def commands(self, project: Project, group, controls=None, rewrite=False):
        c = controls.model_copy(update=dict(group=group)) if controls else commands.standard(group)
        p, notes = commands.apply(project, c, rewrite)
        return dict(project=p, notes=notes)

    def check(self, project: Project):
        b = Bench(project)
        items = [dict(instance_id=d.id, label=d.label, model=d.model, wired=not bad, problems=bad) for d, bad in b.problems()]
        warn = [n['message'] for n in b.notes.items.values()]
        if not b.board:
            warn.insert(0, 'Manca la scheda ESP32: aggiungila dai componenti.')
        warn += [f'{i.label}: di questo componente non conosco il comportamento, nella simulazione non fa nulla.' for i in b.unknown]
        return dict(warnings=warn, board=b.board_id, devices=items)

    # -- sessions
    def start(self, project: Project):
        self._sweep()
        fw = project.firmware
        if fw is None:
            raise ValueError('Il progetto non ha ancora un programma: scegli un esempio')
        b = Bench(project)
        if not b.board:
            raise ValueError('Manca la scheda ESP32: aggiungila dai componenti')
        try:
            binary, notes = self.toolchain.build(fw.files, defines(type(b.board)))
        except CompileError as e:
            return dict(session_id=None, ok=False, diagnostics=e.items, warnings=[], snapshot=None)
        check = self.check(project)
        sim = Simulator(project, binary)
        with self.lock:
            full = len(self.sessions) >= MAX_SESSIONS
            if not full:
                id = uuid4().hex
                self.sessions[id] = sim
        if full:
            sim.close()
            raise ValueError('Ci sono già quattro simulazioni aperte: fermane una')
        snap = sim.step(1, {}, {}, '')
        return dict(session_id=id, ok=True, diagnostics=notes, warnings=check['warnings'] + [f'{d["label"]}: {p}' for d in check['devices'] for p in d['problems']], snapshot=snap)

    def _get(self, id) -> Simulator:
        s = self.sessions.get(id)
        if s is None:
            raise NotFound('Simulazione chiusa: premi Avvia')
        return s

    def step(self, id, r: StepRequest):
        return self._get(id).step(r.dt_ms, r.inputs, r.environment, r.serial)

    def reset(self, id):
        return self._get(id).reset()

    def request(self, id, r: HttpProbe):
        return self._get(id).request(r.method, r.path, r.body, r.headers)

    def stop(self, id):
        with self.lock:
            s = self.sessions.pop(id, None)
        if s:
            s.close()

    def _sweep(self):
        for id, s in list(self.sessions.items()):
            if time.monotonic() - s.used > IDLE:
                self.stop(id)

    def close(self):
        for id in list(self.sessions):
            self.stop(id)
        self.board.close()
