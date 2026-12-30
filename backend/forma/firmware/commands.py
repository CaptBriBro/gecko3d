"""Commands of a robot: words typed in the terminal, push buttons and a Wi-Fi page, all read by the sketch on the ESP32.

``comandi.h`` is written here and rewritten at every change. The actions are plain functions ``comando_...`` of the
sketch, where the person can change them: they are added when missing and never touched again. ``rete.h`` keeps the
names and passwords of the networks and is written only once.
"""
from __future__ import annotations

import re

from ..domain.firmware import RobotCommand, RobotControls, SourceFile
from ..domain.models import Project
from .wiring import Wiring

HEADER, NETWORK, MARK = 'comandi.h', 'rete.h', 'Comando · '
# id -> (name, word, it moves the robot, body of the function)
WALK = dict(
    avanti=('Avanti', 'w', True, 'avanti = 1; giro = 0;'),
    indietro=('Indietro', 's', True, 'avanti = -1; giro = 0;'),
    sinistra=('Gira a sinistra', 'a', True, 'avanti = 0; giro = 1;'),
    destra=('Gira a destra', 'd', True, 'avanti = 0; giro = -1;'),
    fermo=('Fermo', 'x', False, 'avanti = 0; giro = 0;'),
    veloce=('Più veloce', '+', False, 'andatura = min(1.5, andatura + 0.25);'),
    lento=('Più lento', '-', False, 'andatura = max(0.5, andatura - 0.25);'))


def standard(group):
    return RobotControls(group=group, commands=[RobotCommand(action=k, label=v[0], word=v[1]) for k, v in WALK.items()])


def text(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def write(w: Wiring, controls: RobotControls):
    """Buttons in the circuit and files of the program, on the project held by ``w``."""
    c, fw = controls.model_copy(deep=True), w.p.firmware
    _buttons(w, c, fw.controls)
    fw.controls = c
    main = next((f for f in fw.files if f.name.endswith('.ino') and uses(f.content)), None)
    if main is None:
        raise ValueError('Il programma aperto non legge i comandi: riscrivilo dal pannello, oppure aggiungi #include "comandi.h", iniziaComandi() in setup() e leggiComandi() in loop().')
    everything = '\n'.join(f.content for f in fw.files if f.name != HEADER)
    for k in c.commands:
        if not re.search(rf'\bvoid\s+comando_{k.action}\s*\(', everything):
            body = WALK[k.action][3] if k.action in WALK else f'// scrivi qui che cosa fa il comando "{k.label}"'
            main.content = main.content.rstrip('\n') + f'\n\nvoid comando_{k.action}() {{\n  {body}\n}}\n'
            if k.action not in WALK:
                w.notes.append(f'Comando «{k.label}»: scrivi che cosa fa nella funzione comando_{k.action}() in fondo a {main.name}.')
    files = [f for f in fw.files if f.name != HEADER]
    files.insert(files.index(main) + 1, SourceFile(name=HEADER, content=header(w, c)))
    if c.wifi != 'off' and not any(f.name == NETWORK for f in files):
        files.append(SourceFile(name=NETWORK, content=NETWORKS))
        w.notes.append(f'Nome e password della rete sono nel file {NETWORK}: cambiali prima di caricare il programma sulla scheda vera.')
    fw.files = files


def uses(code):
    """Does the sketch read the commands? Comments do not count."""
    code = re.sub(r'//[^\n]*|/\*.*?\*/', '', code, flags=re.S)
    return bool(re.search(r'\bleggiComandi\s*\(', code) and re.search(r'#include\s*"comandi\.h"', code))


def _buttons(w, c, old):
    kept = {k.button for k in c.commands}
    gone = {k.button for k in (old.commands if old else []) if k.button and k.button not in kept}
    # only the buttons added here go away: one drawn by the person stays in the circuit
    gone = {i.id for i in w.p.instances if i.id in gone and i.label.startswith(MARK)}
    if gone:
        for n in w.p.nets:
            n.endpoints = [e for e in n.endpoints if e.instance_id not in gone]
        w.p.nets = [n for n in w.p.nets if len(n.endpoints) > 1]
        w.p.instances = [i for i in w.p.instances if i.id not in gone]
        w.p.firmware.devices = {k: b for k, b in w.p.firmware.devices.items() if k not in gone}
    for k in c.commands:
        if k.button == 'new':
            i, _ = w.add('button')
            i.label, k.button = f'{MARK}{k.label}', i.id
        elif k.button and not any(i.id == k.button and w.model(i) == 'button' for i in w.p.instances):
            k.button = None                                   # taken away from the circuit in the meantime
        elif k.button:
            i = next(i for i in w.p.instances if i.id == k.button)
            if i.label.startswith(MARK):
                i.label = f'{MARK}{k.label}'


def _gpio(w, k):
    """GPIO of a button that closes towards GND."""
    if not k.button:
        return -1
    i = next(i for i in w.p.instances if i.id == k.button)
    ends = [[e.pin.upper() for e in n.endpoints if e.instance_id == w.board.id] if (n := w.net(i, p)) else [] for p in ('1', '2')]
    for a, b in (ends, ends[::-1]):
        g = next((int(p[4:]) for p in a if p.startswith('GPIO')), None)
        if g is not None and any(p.startswith('GND') for p in b):
            return g
    raise ValueError(f'«{i.label}» deve stare fra un GPIO della scheda e GND: controlla i suoi collegamenti.')


NETWORKS = '''// Reti Wi-Fi del robot. Questo file e' tuo: Forma non lo riscrive.
#pragma once

// rete creata dal robot: il telefono si collega a questa
const char *RETE_ROBOT = "Robot-Forma";
const char *PASSWORD_ROBOT = "cambiami123";      // almeno 8 caratteri

// rete di casa, se il robot si collega a quella
const char *RETE_CASA = "nome-della-rete";
const char *PASSWORD_CASA = "password";
'''


def header(w, c):
    pins = [_gpio(w, k) for k in c.commands]
    if len({p for p in pins if p >= 0}) != sum(p >= 0 for p in pins):
        raise ValueError('Due comandi usano lo stesso pulsante: scegline uno per ciascuno.')
    wifi, buttons, moves = c.wifi != 'off', any(p >= 0 for p in pins), lambda k: k.action in WALK and WALK[k.action][2]
    rows = ',\n'.join(f'  {{ "{k.action}", {text(k.label)}, {text(k.word)}, {p}, {"true" if moves(k) else "false"}, comando_{k.action} }}' for k, p in zip(c.commands, pins))
    out = [f'''// Comandi del robot. Questo file lo scrive Forma dal pannello "Comandi": le modifiche fatte a mano si perdono.
// Che cosa fa ogni comando lo decidi tu, nelle funzioni comando_... del programma.
#pragma once
#include <Arduino.h>''']
    if wifi:
        out.append('#include <WiFi.h>\n#include <WebServer.h>\n#include "rete.h"')
    out.append('\n' + '\n'.join(f'void comando_{k.action}();' for k in c.commands))
    out.append(f'''
struct Comando {{
  const char *id, *nome, *parola;    // parola = quella da scrivere nel terminale
  int pin;                           // pulsante verso GND, -1 = nessuno
  bool muove;                        // fa camminare il robot
  void (*fai)();
}};
static const Comando COMANDI[] = {{
{rows}
}};

static void esegui(const Comando &c, const char *da) {{
  Serial.printf("%s: %s\\n", da, c.nome);
  c.fai();
}}
''')
    if c.serial:
        out.append('''// terminale: una parola per riga, oppure un tasto solo
static void cercaParola(String testo) {
  testo.trim();
  if (testo.length() == 0) return;
  for (const Comando &c : COMANDI)
    if (c.parola[0] && testo.equalsIgnoreCase(c.parola)) { esegui(c, "Terminale"); return; }
  Serial.printf("Non conosco \\"%s\\". Comandi:", testo.c_str());
  for (const Comando &c : COMANDI) if (c.parola[0]) Serial.printf(" %s", c.parola);
  Serial.println();
}

static void leggiTerminale() {
  static String testo;
  static unsigned long ultimo = 0;
  while (Serial.available()) {
    char c = Serial.read();
    ultimo = millis();
    if (c == '\\n' || c == '\\r') { cercaParola(testo); testo = ""; }
    else if (testo.length() < 40) testo += c;
  }
  if (testo.length() && millis() - ultimo > 100) { cercaParola(testo); testo = ""; }   // terminale che non manda l'invio
}
''')
    if buttons:
        hold = '''
    else if (COMANDI[i].muove) {                       // lasciato: si ferma, se non ne tieni premuto un altro
      bool altro = false;
      for (int k = 0; k < N; k++) if (premuto[k] && COMANDI[k].muove) { esegui(COMANDI[k], "Pulsante"); altro = true; break; }
      if (!altro) comando_fermo();
    }''' if c.hold else ''
        out.append(f'''// pulsanti fra il pin e GND: premuto = LOW
static void leggiPulsanti() {{
  const int N = sizeof(COMANDI) / sizeof(COMANDI[0]);
  static bool premuto[N];
  static unsigned long cambiato[N];
  for (int i = 0; i < N; i++) {{
    if (COMANDI[i].pin < 0 || millis() - cambiato[i] < 30) continue;      // aspetta che il contatto smetta di rimbalzare
    bool ora = digitalRead(COMANDI[i].pin) == LOW;
    if (ora == premuto[i]) continue;
    premuto[i] = ora;
    cambiato[i] = millis();
    if (ora) esegui(COMANDI[i], "Pulsante");{hold}
  }}
}}
''')
    if wifi:
        out.append(_web(c))
    out.append('static void iniziaComandi() {')
    if buttons:
        out.append('  for (const Comando &c : COMANDI) if (c.pin >= 0) pinMode(c.pin, INPUT_PULLUP);')
    if wifi:
        out.append('''  WiFi.mode(WIFI_AP);
  WiFi.softAP(RETE_ROBOT, PASSWORD_ROBOT);
  Serial.printf("Collega il telefono alla rete %s e apri http://%s\\n", RETE_ROBOT, WiFi.softAPIP().toString().c_str());''' if c.wifi == 'ap' else '''  WiFi.mode(WIFI_STA);
  WiFi.begin(RETE_CASA, PASSWORD_CASA);                 // non aspetta: intanto gli altri comandi funzionano''')
        out.append('''  serverComandi.on("/", paginaComandi);
  serverComandi.on("/comando", comandoWeb);
  serverComandi.begin();''')
    if c.serial:
        out.append('  Serial.print("Comandi:");\n  for (const Comando &c : COMANDI) if (c.parola[0]) Serial.printf("  %s = %s", c.parola, c.nome);\n  Serial.println();')
    out.append('}\n\n// da chiamare di continuo, in loop()\nstatic void leggiComandi() {')
    out += [f'  {f}();' for f, on in (('leggiTerminale', c.serial), ('leggiPulsanti', buttons), ('leggiWifi', wifi)) if on]
    out.append('}\n')
    return '\n'.join(out)


def _web(c):
    hold = c.hold
    press = '''let t;const via=()=>{if(t){clearInterval(t);t=0;manda('fermo')}};
document.querySelectorAll('button').forEach(b=>{const n=b.dataset.id;
if(b.dataset.m=='1'){b.onpointerdown=()=>{clearInterval(t);manda(n);t=setInterval(()=>manda(n),300)};b.onpointerup=b.onpointerleave=b.onpointercancel=via}
else b.onclick=()=>manda(n)});''' if hold else '''document.querySelectorAll('button').forEach(b=>b.onclick=()=>manda(b.dataset.id));'''
    guard = '''
  if (c->muove) ultimoWeb = millis();
  if (c != attivoWeb) esegui(*c, "Wi-Fi");               // la pagina ripete il comando finche' tieni premuto
  attivoWeb = c->muove ? c : nullptr;''' if hold else '''
  esegui(*c, "Wi-Fi");'''
    state = '''static const Comando *attivoWeb = nullptr;
static unsigned long ultimoWeb = 0;
''' if hold else ''
    late = '''
  if (attivoWeb && millis() - ultimoWeb > 1000) {        // il telefono non si sente piu': si ferma
    attivoWeb = nullptr;
    comando_fermo();
  }''' if hold else ''
    found = '''
  static bool detto = false;
  if (!detto && WiFi.status() == WL_CONNECTED) {
    detto = true;
    Serial.printf("Apri http://%s dal telefono\\n", WiFi.localIP().toString().c_str());
  }''' if c.wifi == 'station' else ''
    return f'''// Wi-Fi: una pagina con i pulsanti; ogni pulsante chiama /comando?nome=...
static WebServer serverComandi(80);
{state}static const char PAGINA[] = R"pagina(<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Robot</title><style>body{{font:18px sans-serif;background:#16222e;color:#eee;text-align:center}}
button{{font-size:20px;margin:6px;padding:22px 14px;width:44%;border:0;border-radius:12px;background:#2c665c;color:#fff;touch-action:none;user-select:none}}</style><h1>Robot</h1>)pagina";
static const char SCRIPT[] = R"pagina(<p id=stato></p><script>
const manda=n=>fetch('/comando?nome='+n).then(r=>r.text()).then(x=>stato.textContent=x).catch(()=>stato.textContent='Robot non raggiungibile');
{press}
</script>)pagina";

static void paginaComandi() {{
  String html = PAGINA;
  for (const Comando &c : COMANDI)
    html += String("<button data-id='") + c.id + "' data-m='" + (c.muove ? "1" : "0") + "'>" + c.nome + "</button>";
  html += SCRIPT;
  serverComandi.send(200, "text/html", html);
}}

static void comandoWeb() {{
  const Comando *c = nullptr;
  for (const Comando &q : COMANDI) if (serverComandi.arg("nome") == q.id) c = &q;
  if (!c) {{ serverComandi.send(404, "text/plain", "Comando sconosciuto"); return; }}{guard}
  serverComandi.send(200, "text/plain", c->nome);
}}

static void leggiWifi() {{{found}
  serverComandi.handleClient();{late}
}}
'''


def apply(project: Project, controls: RobotControls, rewrite=False):
    """New commands on a robot already connected. ``rewrite`` puts back the starting program of the robot."""
    from . import robots
    recipe = next((o.get('mechanical_recipe') or {} for o in project.cad_objects if o.get('mechanical_group') == controls.group and o.get('robot_rig')), None)
    if recipe is None:
        raise ValueError('Nella scena non trovo più il robot di questi comandi.')
    if recipe.get('model') != 'walker':
        raise ValueError('I comandi ci sono per i robot con le zampe.')
    if rewrite:
        return robots.connect(project, controls.group, True, controls)
    w = Wiring(project)
    before = {i.id for i in w.p.instances}
    write(w, controls)
    objects = [o for o in project.cad_objects if o.get('mechanical_group') == controls.group and o.get('robot_rig')]
    robots._bench(w, objects, before)
    return w.done(), w.notes
