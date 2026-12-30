import { api } from '$lib/services/api';
import type { CadObject, Mesh, Project } from '$lib/models/project';
import type { SceneryCatalog, SceneryCommand, SceneryPlan } from '$lib/models/scenery';
import { formatMechanicalError } from '$lib/editor/irisHelpers';
import { createDebouncer, createLatest } from '$lib/workflow/brickPreview';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
import { get } from 'svelte/store';
import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';
import { complete, forPrinter, sampleOf, settle, writePath } from './sceneryFields';
import { sceneryBuild, sceneryObjects } from './sceneryBuild';
import { besideScene, meshBoxes, unionBox } from './surfaceSnap';

const drafts = new Map<string, SceneryCommand>();
/** The panel of this element opens on this design. */
export const keepDraft = (projectId: string, c: SceneryCommand) => drafts.set(`${projectId}:scenery-${c.element}`, c);

/** The scenery being designed: instant plan at every change, exact 3D a moment later. */
export class SceneryDesign {
  catalog = $state.raw<SceneryCatalog | null>(null);
  command = $state<SceneryCommand | null>(null);
  plan = $state.raw<SceneryPlan | null>(null);
  meshes = $state.raw<Mesh[]>([]);
  /** which parts were divided for the printer */
  divided = $state.raw<string[]>([]);
  loadError = $state('');
  problem = $state('');
  error = $state('');
  busy = $state(false);
  job = $state.raw<ProgressJob | null>(null);
  #objects: CadObject[] = [];
  #built = $state('');
  /** the 3D on screen is older than the design */
  stale = $derived(this.#built !== JSON.stringify(this.command));
  #project: () => Project;
  #draft: string;
  #planSoon = createDebouncer(90);
  #modelSoon = createDebouncer(500);
  #ticket = 0;
  #past: string[] = [];
  #rememberedAt = 0;
  canUndo = $state(false);
  #latest = createLatest<ProgressJob>((old) => {
    old.abort();
    void api.cancelProgress(old.id).catch(() => {});
  });

  constructor(project: () => Project, draft = '') {
    this.#project = project;
    this.#draft = draft && `${project().id}:${draft}`;
  }

  async load(start: (c: SceneryCatalog) => SceneryCommand) {
    this.loadError = '';
    try {
      this.catalog = forPrinter(await api.sceneryCatalog(), get(printBedDefault).bed);
      // designs saved before a setting existed get its default
      this.set({ ...this.catalog.defaults, ...complete(this.catalog, drafts.get(this.#draft) ?? start(this.catalog)) });
    } catch (e) {
      this.loadError = formatMechanicalError(e);
    }
  }

  set(c: SceneryCommand) {
    this.#remember();
    this.command = JSON.parse(JSON.stringify(c)) as SceneryCommand;
    this.#changed();
  }

  /** Change one value, keeping the others compatible with it. */
  write(path: string, value: unknown) {
    if (!this.command || !this.catalog) return;
    const now = this.#snapshot();
    this.set(settle(this.catalog, now, writePath(now, path, value)));
    const { bed_x, bed_y, bed_z } = this.command;
    if (path.startsWith('bed_')) savePrintBedDefault({ ...get(printBedDefault), bed: `${bed_x}x${bed_y}x${bed_z}` });      // the printer is the same for the next pieces
  }

  undo() {
    const past = this.#past.pop();
    if (!past) return;
    this.canUndo = this.#past.length > 0;
    this.#rememberedAt = 0;
    this.command = JSON.parse(past) as SceneryCommand;
    this.#changed();
  }

  /** Quick changes, like dragging a slider, count as one. */
  #remember() {
    if (!this.command) return;
    if (Date.now() - this.#rememberedAt > 700) this.#past = [...this.#past.slice(-39), JSON.stringify(this.#snapshot())];
    this.#rememberedAt = Date.now();
    this.canUndo = this.#past.length > 0;
  }

  #snapshot(): SceneryCommand {
    const c = $state.snapshot(this.command) as SceneryCommand;
    delete c.replace_group;
    return c;
  }

  #changed() {
    if (this.#draft) drafts.set(this.#draft, this.#snapshot());
    this.#planSoon.schedule(() => void this.#makePlan());
    this.#modelSoon.schedule(() => void this.build());
  }

  async #makePlan() {
    const t = ++this.#ticket;
    try {
      const plan = await api.sceneryPlan(this.#snapshot());
      if (t !== this.#ticket) return;
      this.plan = plan;
      this.problem = '';
    } catch (e) {
      if (t === this.#ticket) this.problem = formatMechanicalError(e);
    }
  }

  async build(): Promise<CadObject[] | null> {
    this.#modelSoon.cancel();
    const command = this.#snapshot();
    const key = JSON.stringify(command);
    if (key === this.#built) return this.#objects;
    const job = startJob('scenery');
    const t = this.#latest.begin(job);
    this.job = job;
    this.busy = true;
    this.error = '';
    try {
      const made = await sceneryBuild(this.#project(), command, job);
      if (!this.#latest.current(t)) return null;
      this.#objects = made.objects;
      this.meshes = made.meshes;
      this.divided = made.divided;
      this.#built = key;
      return made.objects;
    } catch (e) {
      if (this.#latest.current(t)) this.error = isCancelError(e) ? 'Calcolo annullato: modifica qualcosa per ripartire.' : formatMechanicalError(e);
      return null;
    } finally {
      if (this.#latest.current(t)) {
        this.busy = false;
        this.#latest.finish(t);
      }
    }
  }

  /** Test piece with the clearance chosen now, beside the scene. */
  async sample(scene: Mesh[]): Promise<CadObject[]> {
    if (!this.command || !this.catalog) return [];
    const job = startJob('scenery');
    const { objects: made } = await sceneryObjects(this.#project(), sampleOf(this.catalog, this.command.clearance), job, [0, 0.8]);
    const m = await api.mesh(made, false, job.call([0.8, 1]));
    return besideScene(made, unionBox([...meshBoxes(m.meshes).values()]), unionBox([...meshBoxes(scene).values()]));
  }

  /** Parts for the scene; a new piece stands beside what is already there. */
  async parts(scene: Mesh[]): Promise<CadObject[] | null> {
    const made = await this.build();
    return made && besideScene(made, unionBox([...meshBoxes(this.meshes).values()]), unionBox([...meshBoxes(scene).values()]));
  }

  finish() {
    drafts.delete(this.#draft);
    this.#draft = '';
  }

  cancel() {
    this.#latest.cancel();
    this.busy = false;
    this.error = 'Calcolo annullato: modifica qualcosa per ripartire.';
  }

  dispose() {
    this.#planSoon.cancel();
    this.#modelSoon.cancel();
    this.#ticket++;
    this.#latest.cancel();
  }
}
