"""Sketch -> local program: Arduino-style preparation, clang++, errors on the lines of the sketch."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..domain.firmware import SourceFile

HERE = Path(__file__).resolve().parent / 'arduino'
STD = ['-std=gnu++20', '-O1', '-w', '-fno-strict-aliasing', '-fsigned-char']
CHECKS = ['-Wreturn-type', '-Wuninitialized', '-Wformat', '-Wdiv-by-zero', '-Warray-bounds', '-Wparentheses-equality', '-Wparentheses', '-fno-caret-diagnostics', '-fdiagnostics-absolute-paths', '-ferror-limit=20']
HEADER_ONLY = {'ArduinoJson.h': 'ArduinoJson/src'}       # libraries of the Arduino IDE that need no hardware
TIMEOUT = 90


def compiler():
    return shutil.which('clang++') or shutil.which('g++')


def libraries_dir():
    for p in (Path.home() / 'Documents/Arduino/libraries', Path.home() / 'Arduino/libraries'):
        if p.is_dir():
            return p
    return None


# ---------------------------------------------------------------- .ino -> .cpp
def blank(src: str) -> str:
    """Same length and lines, comments and strings replaced by spaces."""
    out = re.sub(r'//[^\n]*|/\*.*?\*/|R"(\w*)\(.*?\)\1"|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'',
                 lambda m: re.sub(r'[^\n]', ' ', m.group(0)), src, flags=re.S)
    return re.sub(r'^[ \t]*#(?:[^\n]*\\\n)*[^\n]*', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), out, flags=re.M)


FUNC = re.compile(r'(?:^|(?<=[;}\n]))[ \t]*((?:[A-Za-z_][\w:<>,]*[\s*&]+)+)([A-Za-z_]\w*)\s*\(([^(){};]*(?:\([^()]*\)[^(){};]*)*)\)\s*\{')
NOT_TYPES = {'else', 'return', 'new', 'struct', 'class', 'enum', 'union', 'namespace', 'typedef', 'template', 'operator', 'extern', 'case', 'goto', 'do', 'using'}


def prototypes(src: str):
    """(offset of the first function, declarations) so that functions may be used before they are written."""
    clean = blank(src)
    depth, flat = 0, []
    for c in clean:
        if c == '}':
            depth -= 1
        flat.append(c if depth <= 0 or c == '\n' else ' ')
        if c == '{':
            depth += 1
    flat = ''.join(flat)
    first, out = None, []
    for m in FUNC.finditer(flat):
        words = re.findall(r'\w+', m.group(1))
        if first is None:
            first = m.start(1)
        if NOT_TYPES & set(words) or m.group(2) in ('if', 'while', 'for', 'switch') or re.search(r'template\s*<[^;{}]*$', flat[:m.start(1)]):
            continue
        a, b = m.span(3)
        args = re.sub(r'=\s*[^,]+', '', src[a:b])
        if '=' in src[a:b]:                 # a default value may be written only once
            continue
        out.append(' '.join(m.group(1).split()) + f' {m.group(2)}({" ".join(re.sub(r"//.*", "", args).split())});')
    return first, out


def translation(files: list[SourceFile]) -> str:
    """The .ino files joined like the Arduino IDE does, with line markers."""
    parts = ['#include <Arduino.h>\n']
    ino = [f for f in files if f.name.endswith('.ino')]
    body = ''.join(f'#line 1 "{f.name}"\n{f.content}\n' for f in ino)
    at, protos = prototypes(body)
    if at is None:
        return parts[0] + body
    before = body[:at]
    marks = list(re.finditer(r'^#line 1 "([^"]+)"\n', before, re.M))
    line, name = before[marks[-1].end():].count('\n') + 1, marks[-1].group(1)
    return parts[0] + before + '\n' + '\n'.join(protos) + f'\n#line {line} "{name}"\n' + body[at:]


# ---------------------------------------------------------------- messages
ITALIAN = [
    (r"use of undeclared identifier '(\w+)'(?:; did you mean '(\w+)'\?)?", lambda m: f'«{m[1]}» non esiste' + (f': volevi scrivere «{m[2]}»?' if m[2] else '. Controlla come è scritto o dichiaralo prima')),
    (r"expected ';'.*", lambda m: 'manca un punto e virgola'),
    (r"expected '(.+?)'.*", lambda m: f'manca «{m[1]}»'),
    (r"extraneous closing brace.*", lambda m: 'c’è una parentesi graffa chiusa di troppo'),
    (r"expected expression", lambda m: 'l’istruzione non è completa'),
    (r"'(.+?)' file not found", lambda m: f'la libreria «{m[1]}» non è disponibile nella simulazione'),
    (r"unknown type name '(.+?)'.*", lambda m: f'tipo «{m[1]}» sconosciuto: forse manca un #include'),
    (r"no matching (?:member )?function for call to '(.+?)'", lambda m: f'«{m[1]}» è chiamata con valori non adatti'),
    (r"no member named '(.+?)' in '(.+?)'", lambda m: f'«{m[2]}» non ha «{m[1]}» (o la simulazione non lo prevede)'),
    (r"redefinition of '(.+?)'", lambda m: f'«{m[1]}» è definito due volte'),
    (r"too (few|many) arguments.*", lambda m: 'mancano dei valori fra le parentesi' if m[1] == 'few' else 'ci sono troppi valori fra le parentesi'),
    (r"a type specifier is required for all declarations|C\+\+ requires a type specifier for all declarations", lambda m: 'istruzione fuori posto: manca il tipo, oppure una parentesi graffa si chiude troppo presto'),
    (r"non-void function.*", lambda m: 'la funzione deve restituire un valore ma in qualche caso non lo fa'),
    (r"using the result of an assignment as a condition.*", lambda m: 'nel confronto c’è un solo «=»: volevi scrivere «==»?'),
]


def diagnostics(text: str, folder: Path):
    out = []
    for m in re.finditer(r'^(.+?):(\d+):(\d+): (fatal error|error|warning): (.*)$', text, re.M):
        name, sev, msg = Path(m[1]).name, 'warning' if m[4] == 'warning' else 'error', re.sub(r' \[-W[^\]]*\]$', '', m[5])
        for pat, f in ITALIAN:
            k = re.fullmatch(pat, msg)
            if k:
                msg = f(k)
                msg = msg[:1].upper() + msg[1:]
                break
        inside = not str(m[1]).startswith(str(HERE))
        out.append(dict(file=name if inside else '', line=int(m[2]) if inside else 0, column=int(m[3]) if inside else 0, severity=sev, message=msg[:500]))
    miss = re.search(r'(?:undefined (?:symbols|reference)|Undefined symbols)[\s\S]*', text)
    if miss:
        names = set(re.findall(r'"_?([\w:~]+(?:\([^"]*\))?)", referenced', text)) | set(re.findall(r"undefined reference to `(.+?)'", text))
        for n in sorted(names)[:5]:
            out.append(dict(file='', line=0, column=0, severity='error', message=f'Manca la funzione «{n}»' + (': ogni programma deve averla' if n.split('(')[0] in ('setup', 'loop') else '')))
    return out[:40]


# ---------------------------------------------------------------- build
class CompileError(Exception):
    def __init__(self, items):
        super().__init__('Il programma contiene errori')
        self.items = items


class Toolchain:
    def __init__(self, cache: Path):
        self.cache = Path(cache)

    def _run(self, cmd, cwd):
        env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': str(cwd), 'TMPDIR': str(cwd), 'LANG': 'C'}
        for k in ('SDKROOT', 'DEVELOPER_DIR', 'SYSTEMROOT'):
            if k in os.environ:
                env[k] = os.environ[k]
        try:
            return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors='replace', timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            raise CompileError([dict(file='', line=0, column=0, severity='error', message='La preparazione del programma dura troppo: è stata interrotta')]) from None

    def build(self, files: list[SourceFile], defines: dict) -> tuple[Path, list[dict]]:
        cxx = compiler()
        if not cxx:
            raise ValueError('Per simulare il programma serve il compilatore C++ (clang++). Sul Mac si installa con il comando: xcode-select --install')
        if not any(f.name.endswith('.ino') and f.content.strip() for f in files):
            raise ValueError('Il programma è vuoto: scegli un esempio o scrivi le funzioni setup() e loop()')
        flags = STD + [f'-D{k}={v}' for k, v in sorted(defines.items())] + [f'-I{HERE}']
        text = '\n'.join(f.content for f in files)
        libs = libraries_dir()
        for h, sub in HEADER_ONLY.items():
            if re.search(rf'#\s*include\s*[<"]{re.escape(h)}[>"]', text) and libs and (libs / sub / h).is_file():
                flags.append(f'-isystem{libs / sub}')
        key = hashlib.sha256()
        for f in sorted(HERE.rglob('*')):
            if f.is_file():
                key.update(f.read_bytes())
        key.update(repr((cxx, flags)).encode())
        base = self.cache / ('rt-' + key.hexdigest()[:24])
        for f in files:
            key.update(repr((f.name, f.content)).encode())
        done = self.cache / ('sk-' + key.hexdigest()[:32])
        binary = done / ('sketch.exe' if sys.platform == 'win32' else 'sketch')
        if binary.is_file():
            os.utime(done)
            return binary, []
        self.cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.cache, prefix='tmp-') as tmp:
            tmp = Path(tmp)
            for f in files:
                (tmp / f.name).write_text(f.content, encoding='utf-8')
            (tmp / 'forma_sketch_main.cpp').write_text(translation(files), encoding='utf-8')
            units = [('forma_sketch_main.cpp', flags + CHECKS + [f'-I{tmp}'])] + [(f.name, flags + CHECKS + [f'-I{tmp}'] + ([] if f.name.endswith('.c') else ['-include', 'Arduino.h'])) for f in files if f.name.endswith(('.cpp', '.c'))]
            jobs = [[cxx, *fl, '-c', str(tmp / n), '-o', str(tmp / (n + '.o'))] for n, fl in units]
            fresh = not base.is_dir()
            if fresh:
                jobs += [[cxx, *flags, '-c', str(s), '-o', str(tmp / ('rt_' + s.stem + '.o'))] for s in sorted(HERE.glob('*.cpp'))]
            with ThreadPoolExecutor(4) as ex:
                got = list(ex.map(lambda c: self._run(c, tmp), jobs))
            items = [d for r in got for d in diagnostics(r.stderr, tmp)]
            bad = [r for r in got if r.returncode]
            if bad:
                raise CompileError([d for d in items if d['severity'] == 'error'] or [dict(file='', line=0, column=0, severity='error', message=(bad[0].stderr.strip() or 'Errore del compilatore')[-600:])])
            if fresh:
                keep = tmp / 'rt'
                keep.mkdir()
                for o in tmp.glob('rt_*.o'):
                    shutil.copy2(o, keep / o.name)
                try:
                    keep.rename(base)
                except OSError:
                    pass                      # another build put it there first
            objs = [str(o) for o in sorted(base.glob('*.o'))] + [str(tmp / (n + '.o')) for n, _ in units]      # runtime first: its globals must exist before those of the sketch
            r = self._run([cxx, *objs, '-o', str(tmp / binary.name), *(['-pthread'] if sys.platform.startswith('linux') else [])], tmp)
            if r.returncode:
                raise CompileError(diagnostics(r.stderr, tmp) or [dict(file='', line=0, column=0, severity='error', message=r.stderr.strip()[-600:])])
            out = tmp / 'out'
            out.mkdir()
            shutil.copy2(tmp / binary.name, out / binary.name)
            try:
                out.rename(done)
            except OSError:
                pass
        self._prune()
        return binary, items

    def _prune(self, keep=20):
        """Only folders this class made: the oldest compiled sketches go."""
        for p in sorted(self.cache.glob('sk-*'), key=lambda p: -p.stat().st_mtime)[keep:]:
            shutil.rmtree(p, ignore_errors=True)
