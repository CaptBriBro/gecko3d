// ESP32 program and simulation: pure rules used by the panels, the run loop and the 3D layer.
import type { CadObject, Project, Vec3 } from '../models/project';
import type {
  DeviceBinding, DeviceDef, DeviceParam, DevicePinDef, DevicePose, DeviceState, DeviceStates, Diagnostic, FirmwareEnvironment,
  FirmwareLibrary, FirmwareProject, ParamValue, SimFrame, SourceFile
} from '../models/firmware';

export const MAX_FILES = 20;
export const MAX_FILE_CHARS = 200_000;
export const MAX_SERIAL_CHARS = 60_000;
export const SPEEDS = [1, 2, 10, 60] as const;
export const BOARD_CHOICES = [
  { fqbn: 'esp32:esp32:esp32c3:CDCOnBoot=cdc', label: 'ESP32-C3 SuperMini' },
  { fqbn: 'esp32:esp32:esp32', label: 'ESP32 DevKit (30 o 38 contatti)' },
  { fqbn: 'esp32:esp32:esp32cam', label: 'ESP32-CAM (AI-Thinker)' }
] as const;
/** Outline drawn in 3D: a part with thickness, width and length values (a LiPo cell) follows them. */
export function partSize(def: DeviceDef, params?: Record<string, ParamValue>): Vec3 {
  if (!def.params.some((p) => p.id === 'thickness')) return def.visual.size;
  const [w, l, h] = def.visual.size;
  const n = (id: string, d: number) => {
    const v = params?.[id] ?? def.params.find((p) => p.id === id)?.default;
    return typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : d;
  };
  return [n('width', w), n('length', l), n('thickness', h)];
}
export const DEFAULT_ENVIRONMENT: FirmwareEnvironment = {
  ambient_c: 20, temperature_c: 20, humidity: 50, light_lux: 200, volume_l: 60, loss_w_per_k: 1.5, react: true
};
export const EMPTY_SKETCH = `// Il programma dell'ESP32.
// setup() viene eseguito una volta all'accensione, loop() si ripete di continuo.

void setup() {
  Serial.begin(115200);
  Serial.println("Ciao!");
}

void loop() {
  delay(1000);
}
`;

// ---------------------------------------------------------------- saved program
export function firmwareOf(project: Project): FirmwareProject {
  return project.firmware ?? { board: null, files: [], devices: {}, environment: { ...DEFAULT_ENVIRONMENT }, fqbn: null };
}
export const withFirmware = (project: Project, patch: Partial<FirmwareProject>): Project => ({
  ...project,
  firmware: { ...firmwareOf(project), ...patch }
});
export const hasSketch = (project: Project) => firmwareOf(project).files.some((f) => f.content.trim().length > 0);

const FILE_NAME = /^[A-Za-z0-9_][A-Za-z0-9_-]{0,60}\.(ino|h|hpp|cpp|c)$/;
/** Reason why the name cannot be used, '' when it is fine. */
export function fileNameProblem(name: string, files: SourceFile[], current = ''): string {
  if (!FILE_NAME.test(name)) return 'Usa lettere, numeri, - e _ e termina con .ino, .h, .hpp, .cpp o .c';
  if (files.some((f) => f.name !== current && f.name.toLowerCase() === name.toLowerCase())) return 'Esiste già un file con questo nome';
  return '';
}
/** A name the program accepts, from any file found on disk. */
export function cleanFileName(raw: string): string {
  const m = raw.match(/^(.*?)(\.(?:ino|h|hpp|cpp|c))?$/i);
  const stem = (m?.[1] ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^-+/, '').slice(0, 60);
  return (stem || 'programma') + (m?.[2]?.toLowerCase() ?? '.ino');
}
export function putFile(files: SourceFile[], name: string, content: string): SourceFile[] {
  const at = files.findIndex((f) => f.name.toLowerCase() === name.toLowerCase());
  if (at >= 0) return files.map((f, i) => (i === at ? { ...f, content } : f));
  if (files.length >= MAX_FILES) throw Error(`Al massimo ${MAX_FILES} file nel programma.`);
  return [...files, { name, content }];
}

/** Everything that needs a restart when it changes: program, wiring, fixed values. Not the place in the 3D scene. */
export function runSignature(project: Project): string {
  const fw = firmwareOf(project);
  const devices = Object.entries(fw.devices).map(([id, b]) => [id, b.model, b.pins, b.params]).sort((a, b) => String(a[0]).localeCompare(String(b[0])));
  return JSON.stringify([
    fw.board, fw.files, devices, fw.environment,
    project.instances.map((i) => [i.id, i.component_id]),
    project.nets.map((n) => [n.id, n.endpoints.map((e) => [e.instance_id, e.pin])])
  ]);
}

// ---------------------------------------------------------------- devices of the project
export interface ProjectDevice { id: string; label: string; def: DeviceDef | null; binding: DeviceBinding | null }

export function deviceDef(library: FirmwareLibrary | null, project: Project, instanceId: string): DeviceDef | null {
  const inst = project.instances.find((i) => i.id === instanceId);
  if (!library || !inst) return null;
  const model = firmwareOf(project).devices[instanceId]?.model;
  return library.devices.find((d) => (model ? d.model === model : d.component.id === inst.component_id)) ?? null;
}
export function projectDevices(library: FirmwareLibrary | null, project: Project): ProjectDevice[] {
  const fw = firmwareOf(project);
  return project.instances.map((i) => ({ id: i.id, label: i.label, def: deviceDef(library, project, i.id), binding: fw.devices[i.id] ?? null }));
}
export function patchDevice(project: Project, id: string, patch: Partial<DeviceBinding>): Project {
  const fw = firmwareOf(project);
  const old = fw.devices[id] ?? { model: null, pins: {}, params: {}, pose: null };
  return withFirmware(project, { devices: { ...fw.devices, [id]: { ...old, ...patch } } });
}
export function paramValue(device: ProjectDevice, param: string) {
  return device.binding?.params[param] ?? device.def?.params.find((p) => p.id === param)?.default ?? '';
}

/** Live controls to show: a sensor that measures the simulated environment (`follow`) ignores its own sliders. */
export function liveParams(params: DeviceParam[], value: (id: string) => ParamValue): DeviceParam[] {
  const live = params.filter((p) => p.live);
  const follows = live.some((p) => p.id === 'follow') && value('follow') === true;
  return follows ? live.filter((p) => p.kind !== 'number') : live;
}

/** Contacts whose GPIO the person may choose. Power, ground, free contacts and the I2C bus are wired by the backend. */
export function signalPins(pins: DevicePinDef[]): DevicePinDef[] {
  const out = pins.filter((p) => ['signal', 'adc', 'pwm'].includes(p.role));
  // lamps, heaters, fans: the GPIO drives the relay or transistor added with them
  if (!out.length && pins.some((p) => p.role === 'load+')) return [{ number: 'signal', name: 'Comando', role: 'signal' }];
  return out;
}

export interface GpioChoice { value: string; label: string; used: boolean }
export function gpioChoices(project: Project, library: FirmwareLibrary | null): GpioChoice[] {
  const board = firmwareOf(project).board ?? project.instances.find((i) => deviceDef(library, project, i.id)?.visual.kind === 'board')?.id;
  const inst = project.instances.find((i) => i.id === board);
  const comp = project.components.find((c) => c.id === inst?.component_id);
  if (!inst || !comp) return [];
  const used = new Set(project.nets.flatMap((n) => n.endpoints.filter((e) => e.instance_id === inst.id).map((e) => e.pin)));
  return comp.pins
    .flatMap((p) => {
      const n = /(?:GPIO|^IO)(\d+)/i.exec(`${p.number} ${p.name}`)?.[1];
      return n ? [{ value: n, label: `GPIO${n}`, used: used.has(p.number) }] : [];
    });
}

export function libraryGroups(devices: DeviceDef[], query = ''): { category: string; devices: DeviceDef[] }[] {
  const fold = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const words = fold(query).split(/\s+/).filter(Boolean);
  const out: { category: string; devices: DeviceDef[] }[] = [];
  for (const d of devices) {
    const text = fold(`${d.label} ${d.category} ${d.hint} ${d.model} ${d.notes}`);
    if (!words.every((w) => text.includes(w))) continue;
    const g = out.find((x) => x.category === d.category);
    if (g) g.devices.push(d);
    else out.push({ category: d.category, devices: [d] });
  }
  return out;
}

// ---------------------------------------------------------------- place in the 3D scene
const round = (v: number) => Math.round(v * 1000) / 1000;
export function poseFromHit(hit: { point: Vec3; normal: Vec3 }, old: DevicePose | null = null): DevicePose {
  const n = Math.hypot(...hit.normal) || 1;
  const normal = hit.normal.map((v) => {
    const x = v / n;
    return Math.abs(x) < 1e-3 ? 0 : Math.abs(Math.abs(x) - 1) < 1e-3 ? Math.sign(x) : round(x);
  }) as Vec3;
  return { position: hit.point.map(round) as Vec3, normal, spin: old?.spin ?? 0, object_id: null };
}
/** Tie the part to a scene object: the object itself lights up. */
export const poseOnObject = (o: CadObject, old: DevicePose | null = null): DevicePose => ({
  position: [...o.position] as Vec3, normal: old?.normal ?? [0, 0, 1], spin: old?.spin ?? 0, object_id: o.id
});
export const turn = (pose: DevicePose, deg: number): DevicePose => ({ ...pose, spin: ((((pose.spin + deg) % 360) + 540) % 360) - 180 });

const LIGHTS = ['led', 'rgb', 'lamp'];                    // go behind any printed part that lets the light through
const LINKS: { test: RegExp; kinds: string[] }[] = [
  { test: /\bneon\b|lampada|tubo led|\bt[58]\b/i, kinds: ['lamp', 'strip', 'led'] },
  { test: /striscia (di )?led|led strip/i, kinds: ['pixel_strip', 'strip', 'lamp'] },
  { test: /temperatura|umidit|sensore|sonda|bh1750/i, kinds: ['sensor'] },
  { test: /scheda di controllo|esp32/i, kinds: ['board'] },
  { test: /rel[eè]/i, kinds: ['relay'] },
  { test: /ventola/i, kinds: ['fan'] },
  { test: /display|schermo/i, kinds: ['display'] },
  { test: /tappetino|radiante|riscaldant/i, kinds: ['heater'] },
  { test: /pompa/i, kinds: ['pump'] }
];
export interface LinkSuggestion { deviceId: string; deviceLabel: string; objectId: string; objectName: string }
/** Parts already in the scene (bought ones, and the printed glass of a street lamp) that fit a part of the circuit not placed yet. */
export function linkSuggestions(project: Project, devices: ProjectDevice[]): LinkSuggestion[] {
  const taken = new Set(devices.flatMap((d) => (d.binding?.pose?.object_id ? [d.binding.pose.object_id] : [])));
  const parts = project.cad_objects.filter((o) => (o.manufacturing_reference || o.mechanical_role === 'scenery_glass') && o.visible && !/clip|supporto|staffa/i.test(o.name));
  const out: LinkSuggestion[] = [];
  for (const d of devices) {
    if (!d.def || d.binding?.pose) continue;
    const kind = d.def.visual.kind;
    const o = parts.find((x) => !taken.has(x.id) && (x.mechanical_role === 'scenery_glass' && LIGHTS.includes(kind) || LINKS.some((l) => l.kinds.includes(kind) && l.test.test(x.name))));
    if (!o) continue;
    taken.add(o.id);
    out.push({ deviceId: d.id, deviceLabel: d.label, objectId: o.id, objectName: o.name });
  }
  return out;
}

// ---------------------------------------------------------------- run loop
export const STEP_MS = 100;
/** Simulated time asked with one request. When the backend is late the clock slows down instead of piling up work. */
export function stepLength(sinceLastMs: number, speed: number): number {
  const real = Math.min(STEP_MS * 1.6, Math.max(STEP_MS * 0.5, sinceLastMs));
  return Math.min(60_000, Math.round(real * speed));
}
export const pauseBefore = (tookMs: number) => Math.max(0, STEP_MS - tookMs);

/** Plays the frames of the last answers back at the right pace, one step late. */
export class FramePlayer {
  states: DeviceStates = {};
  time = 0;
  /** called for every computed moment, even when several are shown together */
  tap: ((states: DeviceStates, ms: number) => void) | null = null;
  private last = 0;
  private queue: SimFrame[] = [];
  private end = 0;

  reset(states: DeviceStates = {}, time = 0) {
    this.states = { ...states };
    this.queue = [];
    this.time = this.end = this.last = time;
  }
  push(frames: SimFrame[], end: number) {
    this.queue.push(...frames);
    this.end = Math.max(this.end, end);
  }
  advance(realSeconds: number, speed: number): boolean {
    const lag = this.end - this.time;
    if (lag <= 0 && !this.queue.length) return false;
    // never more than a few steps behind what has been computed
    const jump = Math.max(0, lag - 4 * STEP_MS * speed);
    this.time = Math.min(this.end, this.time + jump + realSeconds * 1000 * speed);
    let changed = false;
    let n = 0;
    while (n < this.queue.length && this.queue[n].t_ms <= this.time + 1e-6) {
      this.states = { ...this.states, ...this.queue[n].devices };
      this.tap?.(this.states, this.queue[n].t_ms - this.last);
      this.last = this.queue[n].t_ms;
      changed = true;
      n++;
    }
    if (n) this.queue.splice(0, n);
    return changed;
  }
}

export function clockText(ms: number): string {
  const s = Math.floor(ms / 1000);
  const two = (n: number) => String(n).padStart(2, '0');
  const h = Math.floor(s / 3600);
  return `${h ? h + ':' : ''}${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`;
}
/** Serial text kept to a size the page can show; the oldest whole lines go first. */
export function appendSerial(old: string, more: string, cap = MAX_SERIAL_CHARS): string {
  const all = old + more.replace(/\r\n?/g, '\n');
  if (all.length <= cap) return all;
  const cut = all.slice(all.length - cap);
  const nl = cut.indexOf('\n');
  return nl >= 0 ? cut.slice(nl + 1) : cut;
}

// ---------------------------------------------------------------- light and display
export const LIT_KINDS = new Set(['led', 'rgb', 'pixel_strip', 'lamp', 'strip']);
export const glow = (s: DeviceState | undefined) => (!s || s.damaged || !s.on ? 0 : Math.min(1, Math.max(0, s.brightness)));
/** Perceived brightness: a LED at 10 % duty does not look nearly off. */
export const seen = (b: number) => (b <= 0 ? 0 : Math.pow(b, 0.45));
/** Few real lights are affordable in the 3D view: the strongest win, ties keep their order (no flicker). */
export function strongest<T extends { power: number }>(items: T[], max: number): T[] {
  return items.map((v, i) => ({ v, i })).filter((x) => x.v.power > 0.004).sort((a, b) => b.v.power - a.v.power || a.i - b.i).slice(0, max).map((x) => x.v);
}
export function averageColor(pixels: string[]): { color: string; level: number } {
  if (!pixels.length) return { color: '#000000', level: 0 };
  const sum = [0, 0, 0];
  let level = 0;
  for (const p of pixels) {
    const v = [0, 2, 4].map((i) => parseInt(p.replace('#', '').slice(i, i + 2), 16) || 0);
    v.forEach((x, i) => (sum[i] += x));
    level += Math.max(...v) / 255;
  }
  const top = Math.max(...sum);
  return { color: '#' + sum.map((x) => Math.round(top ? (x / top) * 255 : 0).toString(16).padStart(2, '0')).join(''), level: level / pixels.length };
}
/** One bit per dot, rows one after the other, most significant bit first. */
export function displayDots(d: { width: number; height: number; bits: string }): Uint8Array {
  const raw = atob(d.bits);
  const out = new Uint8Array(d.width * d.height);
  const row = Math.ceil(d.width / 8);
  for (let y = 0; y < d.height; y++)
    for (let x = 0; x < d.width; x++) out[y * d.width + x] = ((raw.charCodeAt(y * row + (x >> 3)) || 0) >> (7 - (x & 7))) & 1;
  return out;
}

// ---------------------------------------------------------------- editor
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const TOKEN = /(\/\/[^\n]*|\/\*[\s\S]*?(?:\*\/|$))|("(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)|(^[ \t]*#[a-z]+)|\b(0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?[fFuUlL]*)\b|\b([A-Za-z_]\w*)\b/gm;
const KEYWORDS = new Set('if else for while do switch case default break continue return const static volatile struct class enum public private protected new delete template typename using namespace true false nullptr sizeof this auto extern inline typedef override virtual'.split(' '));
const TYPES = new Set('void int float double bool char long short unsigned signed byte word String size_t uint8_t uint16_t uint32_t uint64_t int8_t int16_t int32_t int64_t'.split(' '));
const ARDUINO = new Set('setup loop pinMode digitalWrite digitalRead analogRead analogWrite delay delayMicroseconds millis micros Serial HIGH LOW INPUT OUTPUT INPUT_PULLUP INPUT_PULLDOWN LED_BUILTIN tone noTone pulseIn map constrain random attachInterrupt ledcAttach ledcWrite analogReadMilliVolts Wire WiFi'.split(' '));
/** Escaped HTML with colours; the text itself is never changed. */
export function highlightCpp(code: string): string {
  let out = '', last = 0;
  for (const m of code.matchAll(TOKEN)) {
    out += esc(code.slice(last, m.index));
    last = m.index + m[0].length;
    const cls = m[1] ? 'c' : m[2] ? 's' : m[3] ? 'p' : m[4] ? 'n' : KEYWORDS.has(m[5]) ? 'k' : TYPES.has(m[5]) ? 't' : ARDUINO.has(m[5]) ? 'a' : '';
    out += cls ? `<i class="${cls}">${esc(m[0])}</i>` : esc(m[0]);
  }
  return out + esc(code.slice(last));
}
/** Worst message of each line of a file. */
export function lineMarks(diagnostics: Diagnostic[], file: string): Map<number, Diagnostic> {
  const rank = { error: 2, warning: 1, note: 0 };
  const out = new Map<number, Diagnostic>();
  for (const d of diagnostics) {
    if (d.file !== file || d.line < 1 || d.severity === 'note') continue;
    const old = out.get(d.line);
    if (!old || rank[d.severity] > rank[old.severity]) out.set(d.line, d);
  }
  return out;
}
