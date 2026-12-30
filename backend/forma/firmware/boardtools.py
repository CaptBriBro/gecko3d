"""The real board: arduino-cli builds the sketch with the official ESP32 core and uploads it over USB."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4

from ..domain.firmware import SourceFile
from .toolchain import diagnostics

PLACES = ('/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli',
          str(Path.home() / 'Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli'),
          '/opt/homebrew/bin/arduino-cli', '/usr/local/bin/arduino-cli')
LIMIT = 15 * 60


class BoardTools:
    def __init__(self, cache: Path):
        self.cache = Path(cache)
        self.jobs = {}
        self.lock = threading.Lock()

    def cli(self):
        return shutil.which('arduino-cli') or next((p for p in PLACES if os.access(p, os.X_OK)), None)

    def _cmd(self, *args):
        exe = self.cli()
        if not exe:
            raise ValueError('Per usare la scheda vera installa Arduino IDE 2 (arduino.cc) e il pacchetto «esp32» di Espressif')
        conf = Path.home() / '.arduinoIDE/arduino-cli.yaml'
        return [exe, *(['--config-file', str(conf)] if conf.is_file() else []), *args]

    def _json(self, *args, timeout=25):
        try:
            r = subprocess.run(self._cmd(*args, '--format', 'json'), capture_output=True, text=True, errors='replace', timeout=timeout)
            return json.loads(r.stdout or 'null')
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            return None

    def core(self):
        got = self._json('core', 'list') if self.cli() else None
        items = got.get('platforms', []) if isinstance(got, dict) else got or []
        return next((p.get('installed_version') or p.get('installed') for p in items if p.get('id') == 'esp32:esp32'), None)

    def ports(self):
        got = self._json('board', 'list')
        items = got.get('detected_ports', []) if isinstance(got, dict) else got or []
        out = []
        for d in items:
            p = d.get('port', d)
            if p.get('protocol') not in (None, 'serial') or 'Bluetooth' in str(p.get('address')) or 'debug-console' in str(p.get('address')):
                continue
            boards = d.get('matching_boards') or []
            out.append(dict(port=p['address'], label=p.get('label') or p['address'], board=boards[0].get('name') if boards else None))
        return out

    def start(self, files: list[SourceFile], fqbn: str, port: str | None = None) -> str:
        cmd = self._cmd('compile')
        if not re.fullmatch(r'[a-z0-9_]+:[a-z0-9_]+:[A-Za-z0-9_.-]+(:[A-Za-z0-9_.=,-]+)?', fqbn or ''):
            raise ValueError('Scegli il tipo di scheda')
        main = next((f for f in files if f.name.endswith('.ino') and f.content.strip()), None)
        if main is None:
            raise ValueError('Il programma è vuoto')
        if port is not None and port not in {p['port'] for p in self.ports()}:
            raise ValueError('La scheda non è più collegata a questa porta: aggiorna l’elenco')
        with self.lock:
            if any(j['state'] == 'running' for j in self.jobs.values()):
                raise ValueError('C’è già una compilazione in corso')
            id = uuid4().hex
            job = self.jobs[id] = dict(state='running', phase='Preparo il programma', log='', diagnostics=[], summary='', proc=None)
            for old in list(self.jobs)[:-10]:
                del self.jobs[old]
        cmd += ['--fqbn', fqbn, '--no-color', *(['--upload', '--port', port] if port else [])]
        threading.Thread(target=self._work, args=(job, cmd, files, main, port), daemon=True).start()
        return id

    def _work(self, job, cmd, files, main, port):
        try:
            self.cache.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.cache, prefix='board-') as tmp:
                folder = Path(tmp) / 'programma'
                folder.mkdir()
                for f in files:
                    (folder / ('programma.ino' if f is main else f.name)).write_text(f.content, encoding='utf-8')
                job['phase'] = 'Compilo per la scheda (la prima volta richiede qualche minuto)'
                job['proc'] = p = subprocess.Popen([*cmd, str(folder)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
                timer = threading.Timer(LIMIT, p.kill)
                timer.start()
                for line in p.stdout:
                    job['log'] = (job['log'] + line.replace(str(folder), ''))[-60_000:]
                    if port and re.search(r'esptool|Connecting|Writing at', line):
                        job['phase'] = 'Carico sulla scheda'
                code = p.wait()
                timer.cancel()
                items = [d for d in diagnostics(job['log'], folder) if d['severity'] == 'error']
                for d in items:
                    d['file'] = main.name if d['file'] == 'programma.ino' else d['file']
                job['diagnostics'] = items
                use = re.findall(r'(\d+) (?:bytes|byte) \((\d+)%\)', job['log'])
                if code:
                    job['summary'] = 'Il programma contiene errori' if items else 'La scheda non risponde: tieni premuto BOOT mentre parte il caricamento e riprova' if job['phase'].startswith('Carico') else 'Compilazione non riuscita: leggi i dettagli'
                else:
                    job['summary'] = ('Programma caricato sulla scheda. ' if port else 'Il programma va bene per la scheda vera. ') + (f'Occupa il {use[0][1]}% della memoria.' if use else '')
                job['phase'] = 'Finito' if not code else 'Non riuscito'
                job['state'] = 'failed' if code else 'done'
        except Exception as e:              # the thread must always leave a readable result
            job.update(state='failed', phase='Non riuscito', summary=str(e)[:400])

    def job(self, id):
        j = self.jobs.get(id)
        if j is None:
            return None
        return {k: v for k, v in j.items() if k != 'proc'}

    def close(self):
        for j in self.jobs.values():
            if j['proc'] and j['proc'].poll() is None:
                j['proc'].terminate()
                time.sleep(.05)
