import { api } from '$lib/services/api';
import type { CadObject, Mesh, Project, Vec3 } from '$lib/models/project';
import type { SceneryCatalog, SceneryCommand } from '$lib/models/scenery';
import type { TrackPlan } from '$lib/models/track';
import { formatMechanicalError } from './irisHelpers';
import { sceneryBuild, type Built } from './sceneryBuild';
import { get } from 'svelte/store';
import { printBedDefault } from '$lib/stores/printBed';
import { forPrinter, readPath, SEEDS, writePath } from './sceneryFields';
import { adaptsToRails } from './sceneRails';
import { holdPoint, placeParts, trackRuns, type Held, type Target, type TrackRun } from './scenePlacing';
import { meshBoxes, unionBox } from './surfaceSnap';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';

/** What the studio does for the mouse: `add` puts new groups in the scene, `swap` moves parts already there. Both answer with a problem or ''. */
export interface Desk { project: () => Project; meshes: () => Mesh[]; add: (parts: CadObject[], drop?: string[]) => string; swap: (parts: CadObject[]) => void }
interface InHand extends Held { label: string; built: Built; command: SceneryCommand | null; moving: Set<string> }

const plans = new Map<string, Promise<TrackPlan>>();
let known: Promise<SceneryCatalog> | null = null;
export const sceneryCatalog = async () => forPrinter(await (known ??= api.sceneryCatalog().catch((e) => { known = null; throw e; })), get(printBedDefault).bed);
/** Tracks of the scene, with the centreline asked once for each design. */
export async function sceneTracks(project: Project): Promise<TrackRun[]> {
  const { props } = await sceneryCatalog();
  return trackRuns(project, props.vehicles, (family, items, elevation) => {
    const key = JSON.stringify([family, items, elevation]);
    if (!plans.has(key)) plans.set(key, api.trackPlan(family, items, elevation).catch((e) => { plans.delete(key); throw e; }));
    return plans.get(key) as Promise<TrackPlan>;
  });
}
export const randomSeed = () => 1 + Math.floor(Math.random() * 99998);

/** The piece held by the mouse: it follows the pointer, a click leaves it there and the next one is ready. */
class MousePlacing {
  hand = $state.raw<InHand | null>(null);
  label = $state('');
  busy = $state(false);
  error = $state('');
  /** degrees */
  turn = $state(0);
  /** grid, mm; 0 = free */
  step = $state(0);
  /** a different piece at every click */
  vary = $state(true);
  placed = $state(0);
  desk: Desk | null = null;
  #job: ProgressJob | null = null;
  #ticket = 0;

  get active() { return !!this.label; }
  get seeded() { return !!this.hand?.command && !!SEEDS[this.hand.command.element]; }

  attach(desk: Desk) {
    this.desk = desk;
    return () => { if (this.desk === desk) { this.stop(); this.desk = null; } };
  }

  async take(label: string, command: SceneryCommand) {
    this.stop();
    this.label = label;
    this.placed = 0;
    await this.#hold({ ...(JSON.parse(JSON.stringify(command)) as SceneryCommand), layout: 'assembly', replace_group: undefined });
  }

  /** Parts already in the scene, to move them. */
  pickUp(ids: string[], label: string) {
    if (!this.desk) return;
    this.stop();
    const all = new Set(ids), objects = this.desk.project().cad_objects.filter((o) => all.has(o.id));
    const meshes = this.desk.meshes().filter((m) => all.has(m.id.split('::')[0]));
    const box = unionBox([...meshBoxes(meshes).values()]);
    if (!objects.length || !box) return;
    this.label = label;
    this.turn = 0;
    this.hand = { label, built: { objects, meshes, divided: [] }, command: null, moving: all, box, from: holdPoint(box), gate: false, pegs: false, adapts: adaptsToRails(objects[0].mechanical_recipe as unknown as SceneryCommand) };
  }

  async #hold(command: SceneryCommand) {
    const desk = this.desk, t = ++this.#ticket;
    if (!desk) return;
    this.#drop();
    const job = (this.#job = startJob('scenery'));
    this.busy = true;
    this.error = '';
    try {
      const built = await sceneryBuild(desk.project(), command, job);
      if (t !== this.#ticket) return;
      const box = unionBox([...meshBoxes(built.meshes).values()]);
      if (!box) throw Error('Il pezzo è vuoto.');
      this.hand = { label: this.label, built, command, moving: new Set(), box, from: [0, 0, 0], gate: command.element === 'prop' && 'fits_for' in command.prop.values, pegs: command.element === 'prop' && command.prop.mount === 'peg', adapts: adaptsToRails(command) };
    } catch (e) {
      if (t === this.#ticket) this.error = isCancelError(e) ? '' : formatMechanicalError(e);
    } finally {
      if (t === this.#ticket) { this.busy = false; this.#job = null; }
    }
  }

  /** Another shape of the same piece. */
  another() {
    const c = this.hand?.command, path = c && SEEDS[c.element];
    if (c && path) void this.#hold(writePath(c, path, randomSeed()));
  }

  /** A gate over a track takes the passage of its vehicles. */
  fit(run: TrackRun | null) {
    const c = this.hand?.command;
    if (!run || this.busy || !c || readPath(c, 'prop.values.fits_for') === run.family) return;
    if (this.error) return;                       // that size cannot be built: keep the one in hand
    void this.#hold(writePath(c, 'prop.values.fits_for', run.family));
  }

  rotate(by: number) { this.turn = (((this.turn + by) % 360) + 360) % 360; }

  place(at: Target) {
    const h = this.hand;
    if (!h || !this.desk) return;
    const parts = placeParts(h.built.objects, h.from, at.to as Vec3, at.turn);
    if (h.moving.size) {
      this.desk.swap(parts);
      this.stop();
      return;
    }
    const problem = this.desk.add(parts);
    this.error = problem;
    if (problem) return;
    this.placed++;
    if (this.vary && this.seeded) this.another();
  }

  #drop() {
    if (!this.#job) return;
    this.#job.abort();
    void api.cancelProgress(this.#job.id).catch(() => {});
    this.#job = null;
  }

  stop() {
    this.#ticket++;
    this.#drop();
    this.hand = null;
    this.label = '';
    this.busy = false;
    this.error = '';
  }
}
export const mousePlacing = new MousePlacing();
