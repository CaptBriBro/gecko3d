import { api } from '$lib/services/api';
import type { CadObject, Project } from '$lib/models/project';
import type { AdaptRequest, RailWho } from '$lib/models/scenery';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
import { createDebouncer } from '$lib/workflow/brickPreview';
import { formatMechanicalError } from './irisHelpers';
import { atPose, railsRequest, withWho } from './sceneRails';

/** Watches the scene: when a track and a hill (or a rock) meet, move or part, it regenerates the ones that must change. */
class SceneRails {
  busy = $state(false);
  said = $state('');
  error = $state('');
  who = $state<RailWho>('ground');
  /** hills and rocks that meet a track now */
  met = $state.raw<string[]>([]);
  #project = '';
  #seen = '';
  #soon = createDebouncer(500);
  #job: ProgressJob | null = null;
  #ticket = 0;
  #now: () => Project = () => ({ cad_objects: [] }) as unknown as Project;
  #put: (fresh: Map<string, CadObject[]>, step: boolean) => string = () => '';

  /** `put` replaces groups; `step`: a choice of the user, with its own undo */
  attach(now: () => Project, put: (fresh: Map<string, CadObject[]>, step: boolean) => string) {
    this.#now = now;
    this.#put = put;
    return () => { this.#soon.cancel(); this.#drop(); this.#project = ''; };
  }

  /** The scene changed. A project just opened is left as it is. */
  look(project: Project) {
    const r = railsRequest(project), key = r ? JSON.stringify(r) : '';
    this.met = r?.grounds.filter((g) => g.command.rails?.length || (g.command.rail?.who === 'none' && this.met.includes(g.group))).map((g) => g.group) ?? [];
    const own = r?.grounds.find((g) => this.met.includes(g.group));
    if (own) this.who = own.command.rail?.who ?? 'ground';
    if (project.id !== this.#project) {
      this.#project = project.id;
      this.#seen = key;
      this.said = this.error = '';
      return;
    }
    if (key === this.#seen) return;
    this.#seen = key;
    this.#drop();
    if (r) this.#soon.schedule(() => void this.#adapt(r));
    else this.#soon.cancel();
  }

  choose(who: RailWho) {
    const r = railsRequest(this.#now());
    this.who = who;
    if (r) void this.#adapt(withWho(r, who, this.met), who);
  }

  async #adapt(request: AdaptRequest, chosen?: RailWho) {
    this.#drop();
    const t = ++this.#ticket;
    this.error = this.said = '';
    try {
      const todo = await api.sceneryAdapt(request);
      if (t !== this.#ticket) return;
      this.error = todo.problems.join(' ');
      const list = [...todo.grounds, ...todo.tracks];
      if (!list.length) return;
      this.busy = true;
      const at = new Map([...request.grounds, ...request.tracks].map((g) => [g.group, g.at]));
      const fresh = new Map<string, CadObject[]>(), project = this.#now();
      for (const [i, q] of list.entries()) {
        const job = (this.#job = startJob('scenery'));
        const r = await api.mechanical({ ...project, cad_objects: [] }, { ...q.command, replace_group: undefined }, job.call([i / list.length, (i + 1) / list.length]));
        if (t !== this.#ticket) return;
        const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
        fresh.set(q.group, atPose(r.objects.filter((o) => keep.has(o.id)), at.get(q.group) as [number, number, number, number]));
      }
      const problem = this.#put(fresh, !!chosen);
      if (problem) { this.error = problem; return; }
      this.#seen = JSON.stringify(railsRequest(this.#now()));
      const moved = todo.tracks.some((q) => { const old = request.tracks.find((x) => x.group === q.group)?.command; return JSON.stringify([old?.items, old?.elevation]) !== JSON.stringify([q.command.items, q.command.elevation]); });
      this.said = chosen === 'none' ? 'Il terreno è tornato intero.' : chosen === 'track' && !moved ? 'Qui i binari non possono salire di più: il terreno fa il resto.' : todo.grounds.length && todo.tracks.length ? 'Terreno e binari adattati.' : todo.grounds.length ? 'Terreno adattato ai binari.' : 'Binari adattati al terreno.';
    } catch (e) {
      if (t === this.#ticket && !isCancelError(e)) this.error = formatMechanicalError(e);
    } finally {
      if (t === this.#ticket) { this.busy = false; this.#job = null; }
    }
  }

  /** The scene stays as it is until the next change. */
  cancel() {
    this.#drop();
    this.said = 'Adattamento annullato.';
  }

  #drop() {
    this.#ticket++;
    this.busy = false;
    const job = this.#job;
    this.#job = null;
    if (!job) return;
    job.abort();
    void api.cancelProgress(job.id).catch(() => {});
  }
}
export const sceneRails = new SceneRails();
