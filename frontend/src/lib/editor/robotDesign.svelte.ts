import { api } from '$lib/services/api';
import type { CadObject, Mesh, Project } from '$lib/models/project';
import type { RobotCatalog, RobotCommand, RobotPlan } from '$lib/models/robot';
import { formatMechanicalError } from '$lib/editor/irisHelpers';
import { createDebouncer, createLatest } from '$lib/workflow/brickPreview';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
import { besideScene, meshBoxes, unionBox } from './surfaceSnap';

const drafts = new Map<string, RobotCommand>();

/** The robot being designed: instant plan at every change, exact 3D a moment later. */
export class RobotDesign {
  catalog = $state.raw<RobotCatalog | null>(null);
  command = $state<RobotCommand | null>(null);
  plan = $state.raw<RobotPlan | null>(null);
  meshes = $state.raw<Mesh[]>([]);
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
  #latest = createLatest<ProgressJob>((old) => {
    old.abort();
    void api.cancelProgress(old.id).catch(() => {});
  });

  constructor(project: () => Project, draft = '') {
    this.#project = project;
    this.#draft = draft && `${project().id}:${draft}`;
  }

  async load(start: (c: RobotCatalog) => RobotCommand) {
    this.loadError = '';
    try {
      this.catalog = await api.robotCatalog();
      this.set(drafts.get(this.#draft) ?? start(this.catalog));
    } catch (e) {
      this.loadError = formatMechanicalError(e);
    }
  }

  set(c: RobotCommand) {
    this.command = JSON.parse(JSON.stringify(c)) as RobotCommand;
    this.#changed();
  }

  patch(p: Partial<RobotCommand>) {
    if (this.command) this.set({ ...this.#snapshot(), ...p });
  }

  #snapshot(): RobotCommand {
    const c = $state.snapshot(this.command) as RobotCommand;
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
      const plan = await api.robotPlan(this.#snapshot());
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
    const job = startJob('robot');
    const t = this.#latest.begin(job);
    this.job = job;
    this.busy = true;
    this.error = '';
    try {
      const r = await api.mechanical({ ...this.#project(), cad_objects: [] }, command, job.call([0, 0.8]));
      if (!this.#latest.current(t)) return null;
      const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
      const made = r.objects.filter((o) => keep.has(o.id));
      const m = await api.mesh(made, false, job.call([0.8, 1]));
      if (!this.#latest.current(t)) return null;
      if (m.errors.length) throw Error(m.errors.join('; '));
      const clear = new Map(made.map((o) => [o.id, o.see_through]));
      this.#objects = made;
      this.meshes = m.meshes.filter((x) => clear.has(x.id)).map((x) => ({ ...x, opacity: clear.get(x.id) ?? 1 }));
      this.#built = key;
      return made;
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

  /** Parts for the scene; a new robot stands beside what is already there. */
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
