import { get } from 'svelte/store';
import { parseBed } from '$lib/models/printBed';
import { printBedDefault } from '$lib/stores/printBed';
import { api } from '$lib/services/api';
import type { CadObject, Mesh, Project } from '$lib/models/project';
import { besideScene, meshBoxes, unionBox } from './surfaceSnap';
import type { TerrariumCatalog, TerrariumCommand, TerrariumFrame, TerrariumModule, TerrariumPlan } from '$lib/models/terrarium';
import { formatMechanicalError } from '$lib/editor/irisHelpers';
import { createDebouncer, createLatest } from '$lib/workflow/brickPreview';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
import { completeCommand, emptyCommand } from './terrariumPlan';

let catalogRequest: Promise<TerrariumCatalog> | null = null;
/** Catalogue, fetched once per session (retry on failure). */
export function loadTerrariumCatalog(): Promise<TerrariumCatalog> {
  catalogRequest ??= api.terrariumCatalog().catch((e) => {
    catalogRequest = null;
    throw e;
  });
  return catalogRequest;
}

/** Unfinished designs, kept while the app is open: changing tool does not lose them. */
const drafts = new Map<string, TerrariumCommand>();

/**
 * The terrarium being designed, shared by the guided path and the builder.
 * Every change asks for the instant plan (front view, cut list, checks) and,
 * a little later, for the exact 3D; the last valid results stay on screen.
 */
export class TerrariumDesign {
  catalog = $state.raw<TerrariumCatalog | null>(null);
  loadError = $state('');
  command = $state<TerrariumCommand | null>(null);
  selectedId = $state('');

  plan = $state.raw<TerrariumPlan | null>(null);
  problem = $state('');
  objects = $state.raw<CadObject[]>([]);
  meshes = $state.raw<Mesh[]>([]);
  busy = $state(false);
  error = $state('');
  job = $state.raw<ProgressJob | null>(null);
  live = $state(true);

  selected = $derived(this.command?.modules.find((m) => m.id === this.selectedId) ?? this.command?.modules[0] ?? null);
  key = $derived(this.command ? JSON.stringify(this.command) : '');
  builtKey = $state('');
  stale = $derived(this.builtKey !== this.key);

  #project: () => Project;
  #draft: string;
  #start: ((c: TerrariumCatalog) => TerrariumCommand) | null = null;
  /** earlier versions, newest last; quick changes (a slider) count as one */
  #past: string[] = [];
  #last = '';
  #lastAt = 0;
  canUndo = $state(false);
  #planSoon = createDebouncer(90);
  #modelSoon = createDebouncer(550);
  #planTicket = 0;
  #latest = createLatest<ProgressJob>((old) => {
    old.abort();
    void api.cancelProgress(old.id).catch(() => {});
  });

  /** `draft` names the design kept when the panel closes; empty = not kept */
  constructor(project: () => Project, draft = '') {
    this.#project = project;
    this.#draft = draft && `${project().id}:${draft}`;
  }

  async load(start: (c: TerrariumCatalog) => TerrariumCommand) {
    this.loadError = '';
    try {
      this.catalog = await loadTerrariumCatalog();
      this.#start = start;
      this.set(completeCommand(this.catalog, drafts.get(this.#draft) ?? start(this.catalog)));
    } catch (e) {
      this.loadError = formatMechanicalError(e);
    }
  }

  set(command: TerrariumCommand) {
    this.command = JSON.parse(JSON.stringify(command)) as TerrariumCommand;
    this.command.bed ??= parseBed(get(printBedDefault).bed) ?? undefined;                 // the printer of the user
    this.selectedId = (this.command.modules.find((m) => m.kind === 'habitat') ?? this.command.modules[0])?.id ?? '';
    this.changed();
  }

  usePreset(id: string) {
    const preset = this.catalog?.presets.find((p) => p.id === id);
    if (!preset || !this.catalog) return;
    const next = emptyCommand(this.catalog, preset.modules);
    this.set(this.command ? { ...next, frame: $state.snapshot(this.command.frame) as TerrariumFrame } : next);
  }

  patch(p: Partial<TerrariumCommand>) {
    if (!this.command) return;
    Object.assign(this.command, p);
    if (!this.command.modules.some((m) => m.id === this.selectedId)) this.selectedId = this.command.modules.at(-1)?.id ?? '';
    this.changed();
  }

  /** Replace the list of modules; `select` picks the one to show. */
  setModules(modules: TerrariumModule[], select?: string) {
    if (select) this.selectedId = select;
    this.patch({ modules });
  }

  patchModule(p: Partial<TerrariumModule>, id = this.selected?.id) {
    const m = this.command?.modules.find((x) => x.id === id);
    if (!m) return;
    Object.assign(m, p);
    this.changed();
  }

  modulesSnapshot(): TerrariumModule[] {
    return this.command ? ($state.snapshot(this.command.modules) as TerrariumModule[]) : [];
  }

  /** Back to the starting design (can be undone). */
  restart() {
    if (this.catalog && this.#start) this.set(this.#start(this.catalog));
  }

  undo() {
    const past = this.#past.pop();
    if (!past) return;
    this.command = JSON.parse(past) as TerrariumCommand;
    this.#last = past;
    this.#lastAt = 0;
    this.canUndo = this.#past.length > 0;
    if (!this.command.modules.some((m) => m.id === this.selectedId)) this.selectedId = this.command.modules[0].id;
    this.#refresh();
  }

  #remember() {
    const now = JSON.stringify(this.command);
    if (now === this.#last) return;
    if (this.#last && Date.now() - this.#lastAt > 700) this.#past = [...this.#past.slice(-39), this.#last];
    this.#last = now;
    this.#lastAt = Date.now();
    this.canUndo = this.#past.length > 0;
  }

  changed() {
    this.#remember();
    this.#refresh();
  }

  #refresh() {
    if (this.#draft && this.command) drafts.set(this.#draft, $state.snapshot(this.command) as TerrariumCommand);
    this.#planSoon.schedule(() => void this.#makePlan());
    if (this.live) this.#modelSoon.schedule(() => void this.build());
  }

  setLive(on: boolean) {
    this.live = on;
    if (on && this.stale) this.changed();
    else if (!on) this.#modelSoon.cancel();
  }

  #snapshot(): TerrariumCommand {
    const c = $state.snapshot(this.command) as TerrariumCommand;
    delete c.replace_group;
    return c;
  }

  async #makePlan() {
    if (!this.command) return;
    const t = ++this.#planTicket;
    try {
      const plan = await api.terrariumPlan(this.#snapshot());
      if (t !== this.#planTicket) return;
      this.plan = plan;
      this.problem = '';
    } catch (e) {
      if (t === this.#planTicket) this.problem = formatMechanicalError(e);
    }
  }

  /** Exact 3D of the current design; null when it failed or was superseded. */
  async build(): Promise<CadObject[] | null> {
    this.#modelSoon.cancel();
    if (!this.command) return null;
    const command = this.#snapshot();
    const key = this.key;
    const job = startJob('terrarium');
    const t = this.#latest.begin(job);
    this.job = job;
    this.busy = true;
    this.error = '';
    try {
      const made = await this.#generate(command, job, [0, 0.8]);
      if (!this.#latest.current(t)) return null;
      const m = await api.mesh(made, false, job.call([0.8, 1]));
      if (!this.#latest.current(t)) return null;
      if (m.errors.length) throw Error(m.errors.join('; '));
      const glass = new Map(made.map((o) => [o.id, o.see_through]));
      this.objects = made;
      this.meshes = m.meshes.filter((x) => glass.has(x.id)).map((x) => ({ ...x, opacity: glass.get(x.id) ?? 1 }));
      this.builtKey = key;
      return made;
    } catch (e) {
      if (this.#latest.current(t)) this.error = isCancelError(e) ? 'Calcolo annullato.' : formatMechanicalError(e);
      return null;
    } finally {
      if (this.#latest.current(t)) {
        this.busy = false;
        this.#latest.finish(t);
      }
    }
  }

  async #generate(command: TerrariumCommand, job: ProgressJob, span: [number, number]): Promise<CadObject[]> {
    // the existing scene is not needed: send it empty
    const r = await api.mechanical({ ...this.#project(), cad_objects: [] }, command, job.call(span));
    const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
    return r.objects.filter((o) => keep.has(o.id));
  }

  /** Parts for the scene: always closed; a new terrarium stands beside what is already there. */
  async parts(scene: Mesh[] = []): Promise<CadObject[] | null> {
    if (!this.command) return null;
    if (this.command.opening) {
      this.command.opening = 0;
      this.changed();
    }
    const made = this.stale || !this.builtKey ? await this.build() : this.objects;
    return made && besideScene(made, unionBox([...meshBoxes(this.meshes).values()]), unionBox([...meshBoxes(scene).values()]));
  }

  /** The design is in the scene: the next one starts afresh. */
  finish() {
    drafts.delete(this.#draft);
    this.#draft = '';
  }

  cancel() {
    this.#modelSoon.cancel();
    this.#latest.cancel();
    this.busy = false;
    this.error = 'Calcolo annullato: modifica qualcosa o premi «Aggiorna 3D».';
  }

  dispose() {
    this.#planSoon.cancel();
    this.#modelSoon.cancel();
    this.#planTicket++;
    this.#latest.cancel();
  }
}
