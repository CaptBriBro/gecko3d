// The program running in the simulated ESP32. One for the whole studio: it goes on while the person
// looks at the scene or opens another tool, and ends with «Ferma», another project or closing the page.
import { api } from '$lib/services/api';
import type { Project } from '$lib/models/project';
import type { FaceHit } from '$lib/models/face';
import type {
  Diagnostic, DeviceStates, FirmwareLibrary, FirmwareStatus, ParamValue, PinState, SimEnvironment, SimWarning, StepResult
} from '$lib/models/firmware';
import {
  FramePlayer, appendSerial, firmwareOf, patchDevice, pauseBefore, poseFromHit, poseOnObject, runSignature, stepLength, withFirmware
} from './firmwarePlan';

export type RunPhase = 'off' | 'building' | 'running' | 'paused' | 'ended';
export interface Placing { id: string; label: string; mode: 'place' | 'link' }
interface Desk { project: () => Project; update: (p: Project) => void }

const text = (e: unknown) => (e instanceof Error ? e.message : String(e));

class FirmwareRun {
  library = $state.raw<FirmwareLibrary | null>(null);
  status = $state.raw<FirmwareStatus | null>(null);
  phase = $state<RunPhase>('off');
  speed = $state(1);
  clock = $state(0);
  devices = $state.raw<DeviceStates>({});
  pins = $state.raw<PinState[]>([]);
  warnings = $state.raw<SimWarning[]>([]);
  notes = $state.raw<string[]>([]);
  environment = $state.raw<SimEnvironment | null>(null);
  diagnostics = $state.raw<Diagnostic[]>([]);
  serial = $state('');
  error = $state('');
  /** backend slower than the chosen speed */
  slow = $state(false);
  placing = $state.raw<Placing | null>(null);
  dark = $state(false);
  /** the program started a web server */
  web = $state(false);
  /** values moved while it runs: instance -> param -> value */
  live = $state<Record<string, Record<string, ParamValue>>>({});
  signature = $state('');
  /** counts the runs from the beginning: who follows the program starts again too */
  started = $state(0);
  readonly player = new FramePlayer();

  private session: string | null = null;
  private ticket = 0;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private sentAt = 0;
  private late = 0;
  private inputs: Record<string, Record<string, ParamValue>> = {};
  private envInputs: Record<string, number | boolean> = {};
  private serialOut = '';
  private desk: Desk | null = null;
  private loading: Promise<void> | null = null;

  get active() { return this.phase === 'running' || this.phase === 'paused' || this.phase === 'ended'; }
  get sessionId() { return this.session; }

  attach(desk: Desk) {
    this.desk = desk;
    return () => {
      if (this.desk !== desk) return;
      this.stop();
      this.placing = null;
      this.desk = null;
    };
  }
  load() {
    this.loading ??= Promise.all([api.firmwareLibrary(), api.firmwareStatus()]).then(
      ([l, s]) => { this.library = l; this.status = s; },
      (e) => { this.loading = null; this.error = text(e); }
    );
    return this.loading;
  }
  stale(project: Project) { return this.active && this.signature !== runSignature(project); }

  async start(project: Project) {
    this.stop();
    const t = ++this.ticket;
    this.phase = 'building';
    this.error = '';
    this.diagnostics = [];
    this.notes = [];
    this.serial = '';
    const signature = runSignature(project);
    try {
      const r = await api.firmwareStart(project);
      if (t !== this.ticket) {                       // stopped or restarted while compiling
        if (r.session_id) void api.firmwareStop(r.session_id).catch(() => {});
        return;
      }
      this.diagnostics = r.diagnostics;
      this.notes = r.warnings;
      if (!r.ok || !r.session_id) {
        this.phase = 'off';
        if (!r.diagnostics.some((d) => d.severity === 'error')) this.error = r.warnings[0] ?? 'Il programma non è partito.';
        return;
      }
      this.session = r.session_id;
      this.signature = signature;
      this.inputs = $state.snapshot(this.live) as typeof this.live;
      this.envInputs = {};
      if (r.snapshot) this.take(r.snapshot, true);
      this.phase = 'running';
      this.sentAt = performance.now() - 100;
      this.schedule(0);
    } catch (e) {
      if (t === this.ticket) { this.phase = 'off'; this.error = text(e); }
    }
  }
  pause() { if (this.phase === 'running') { this.phase = 'paused'; this.clearTimer(); } }
  resume() { if (this.phase === 'paused') { this.phase = 'running'; this.sentAt = performance.now() - 100; this.schedule(0); } }

  /** Same program from the beginning; when program or wiring changed it is compiled again. */
  async restart(project: Project) {
    if (!this.session || this.stale(project)) return this.start(project);
    const t = ++this.ticket;
    this.clearTimer();
    try {
      const r = await api.firmwareReset(this.session);
      if (t !== this.ticket) return;
      this.serial = '';
      this.error = '';
      this.inputs = $state.snapshot(this.live) as typeof this.live;
      this.take(r, true);
      this.phase = 'running';
      this.sentAt = performance.now() - 100;
      this.schedule(0);
    } catch {
      if (t === this.ticket) await this.start(project);      // the session was gone
    }
  }
  stop(leaving = false) {
    this.ticket++;
    this.clearTimer();
    const id = this.session;
    this.session = null;
    this.phase = 'off';
    this.player.reset();
    this.devices = {};
    this.pins = [];
    this.warnings = [];
    this.environment = null;
    this.web = false;
    this.clock = 0;
    this.slow = false;
    this.inputs = {};
    this.envInputs = {};
    this.serialOut = '';
    if (id) void api.firmwareStop(id, leaving).catch(() => {});
  }

  setLive(id: string, param: string, value: ParamValue) {
    this.live = { ...this.live, [id]: { ...this.live[id], [param]: value } };
    if (this.active) this.inputs = { ...this.inputs, [id]: { ...this.inputs[id], [param]: value } };
  }
  setEnvironment(key: string, value: number | boolean) {
    this.envInputs = { ...this.envInputs, [key]: value };
    if (this.environment && typeof value === 'number') this.environment = { ...this.environment, [key]: value };
  }
  send(line: string) { if (this.active) this.serialOut += line; }
  clearSerial() { this.serial = ''; }

  private clearTimer() { if (this.timer) clearTimeout(this.timer); this.timer = null; }
  private schedule(ms: number) { this.clearTimer(); this.timer = setTimeout(() => void this.step(), ms); }

  private async step() {
    const id = this.session, t = this.ticket;
    if (!id || this.phase !== 'running') return;
    const now = performance.now();
    const since = now - this.sentAt;
    this.sentAt = now;
    const body = { dt_ms: stepLength(since, this.speed), inputs: this.inputs, environment: this.envInputs, serial: this.serialOut.slice(0, 4000) };
    this.inputs = {};
    this.envInputs = {};
    this.serialOut = this.serialOut.slice(4000);
    try {
      const r = await api.firmwareStep(id, body);
      if (t !== this.ticket) return;
      const took = performance.now() - now;
      this.late = this.late * 0.8 + (took > 160 ? 0.2 : 0);
      this.slow = this.late > 0.5;
      this.take(r, false);
      if (!r.running || r.error) { this.phase = 'ended'; this.error = r.error ?? 'Il programma si è fermato.'; return; }
      if ((this.phase as RunPhase) === 'running') this.schedule(pauseBefore(took));
    } catch (e) {
      if (t !== this.ticket) return;
      this.session = null;
      this.phase = 'ended';
      this.error = `La simulazione si è interrotta: ${text(e)}`;
    }
  }
  private take(r: StepResult, first: boolean) {
    if (first) { this.player.reset(r.devices, r.time_ms); this.started++; }
    else this.player.push(r.frames.length ? r.frames : [{ t_ms: r.time_ms, devices: r.devices }], r.time_ms);
    this.clock = r.time_ms;
    this.devices = r.devices;
    this.pins = r.pins;
    this.warnings = r.warnings;
    this.environment = r.environment;
    this.web = r.web;
    if (r.serial) this.serial = appendSerial(this.serial, r.serial);
  }

  // -- place in the scene ------------------------------------------------
  askPlace(id: string, label: string, mode: Placing['mode']) { this.placing = { id, label, mode }; }
  cancelPlace() { this.placing = null; }
  picked(hit: FaceHit) {
    const p = this.placing, desk = this.desk;
    if (!p || !desk) return;
    const project = desk.project();
    const old = firmwareOf(project).devices[p.id]?.pose ?? null;
    const object = project.cad_objects.find((o) => o.id === hit.id);
    if (project.instances.some((i) => i.id === hit.id) || (p.mode === 'link' && !object)) return;   // a part of the circuit is not a support
    this.placing = null;
    desk.update(patchDevice(project, p.id, { pose: p.mode === 'link' && object ? poseOnObject(object, old) : poseFromHit(hit, old) }));
  }
  update(p: Project) { this.desk?.update(p); }
  setPrefs(project: Project, patch: Parameters<typeof withFirmware>[1]) { this.desk?.update(withFirmware(project, patch)); }
}

export const firmwareRun = new FirmwareRun();
if (typeof window !== 'undefined') window.addEventListener('pagehide', () => firmwareRun.stop(true));
