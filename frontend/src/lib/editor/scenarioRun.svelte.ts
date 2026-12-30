import type { CadObject } from '$lib/models/project';
import type { Scenario } from '$lib/models/scenery';
import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
import { api } from '$lib/services/api';
import { formatMechanicalError } from './irisHelpers';
import { getGroupKey } from './groupHelpers';
import { mousePlacing, randomSeed, sceneryCatalog, sceneTracks } from './mousePlacing.svelte';
import { scenarioArea, scenarioLayout, scenarioOrders, type Want } from './scenarioLayout';
import { sceneryBuild, type Built } from './sceneryBuild';
import { busyPlots, placeParts } from './scenePlacing';
import { MAX_SCENE_OBJECTS } from '$lib/models/limits';
import { meshBoxes, unionBox } from './surfaceSnap';

const TOGETHER = 3;           // designs calculated at the same time
export interface ScenarioWish { rich: number; margin: number; width: number; depth: number }

/** Makes a ready scenario: designs the pieces, finds their places, puts everything in the scene in one step. */
class ScenarioRun {
  busy = $state(false);
  done = $state(0);
  total = $state(0);
  said = $state('');
  error = $state('');
  /** groups of the last scenario made, to swap them with another version */
  last = $state.raw<string[]>([]);
  #jobs = new Set<ProgressJob>();
  #ticket = 0;

  async make(s: Scenario, wish: ScenarioWish, instead: boolean) {
    const desk = mousePlacing.desk;
    if (!desk || this.busy) return;
    const t = ++this.#ticket, seed = randomSeed(), project = desk.project();
    this.busy = true;
    this.error = this.said = '';
    this.done = this.total = 0;
    try {
      const cat = await sceneryCatalog();
      const drop = instead ? new Set(this.last) : new Set<string>();
      const runs = (await sceneTracks(project)).filter((r) => !drop.has(r.group));
      const orders = scenarioOrders(cat, s, runs, seed, wish.rich);
      this.total = orders.length;
      const built: (Built | null)[] = orders.map(() => null), wrong: string[] = [];
      let next = 0;
      const work = async () => {
        while (next < orders.length && t === this.#ticket) {
          const i = next++, job = startJob('scenery');
          this.#jobs.add(job);
          try {
            built[i] = await sceneryBuild(project, orders[i].command, job);
          } catch (e) {
            if (isCancelError(e)) return;
            wrong.push(formatMechanicalError(e));             // one piece less, the scenario goes on
          } finally {
            this.#jobs.delete(job);
          }
          if (t === this.#ticket) this.done++;
        }
      };
      await Promise.all(Array.from({ length: TOGETHER }, work));
      if (t !== this.#ticket) return;
      const wants: (Want & { built: Built })[] = orders.flatMap((o, i) => {
        const b = built[i], box = b && unionBox([...meshBoxes(b.meshes).values()]);
        return b && box ? Array.from({ length: o.copies }, () => ({ role: o.role, gap: o.gap, box, built: b })) : [];
      });
      // the scene may have changed while the pieces were calculated
      const now = desk.project(), skip = new Set([...drop, ...runs.map((r) => r.group)]);
      const busyNow = busyPlots(now.cad_objects, desk.meshes(), skip);
      const ground = runs.length ? Math.min(...runs.map((r) => r.ground)) : 0;
      const spots = scenarioLayout(wants, runs, busyNow, scenarioArea(runs, wish.margin, wish.width, wish.depth, busyNow), seed, ground);
      const parts: CadObject[] = [], groups: string[] = [];
      const kept = now.cad_objects.filter((o) => !drop.has(getGroupKey(o) ?? o.id)).length;
      let put = 0, full = false;
      wants.forEach((w, i) => {
        const at = spots[i];
        if (!at) return;
        if (kept + parts.length + w.built.objects.length > MAX_SCENE_OBJECTS) { full = true; return; }
        const id = crypto.randomUUID(), names = new Map(w.built.objects.map((o) => [o.id, crypto.randomUUID()]));
        const from = [(w.box.min[0] + w.box.max[0]) / 2, (w.box.min[1] + w.box.max[1]) / 2, w.box.min[2]] as [number, number, number];
        parts.push(...placeParts(w.built.objects, from, at.to, at.turn).map((o) => ({ ...o, id: names.get(o.id) as string, cuts: o.cuts.map((c) => names.get(c) ?? c), mechanical_group: id })));
        groups.push(id);
        put++;
      });
      if (!parts.length) throw Error(wrong[0] ?? 'Non c’è posto: aumenta lo spazio intorno.');
      const before = new Set(now.cad_objects.map((o) => getGroupKey(o) ?? o.id));
      const problem = desk.add(parts, [...drop]);
      if (problem) throw Error(problem);
      this.last = [...new Set(desk.project().cad_objects.map((o) => getGroupKey(o) ?? o.id))].filter((k) => !before.has(k));
      const out = wants.length - put;
      this.said = [`${s.label}: ${put} pezzi nella scena.`, out && !full ? `${out} non ci stavano: aumenta lo spazio intorno.` : '', full ? 'Ho raggiunto il massimo di pezzi per una scena.' : '', wrong.length ? `${wrong.length} non si possono fare con queste misure: ${wrong[0]}` : ''].filter(Boolean).join(' ');
    } catch (e) {
      if (t === this.#ticket) this.error = formatMechanicalError(e);
    } finally {
      if (t === this.#ticket) this.busy = false;
    }
  }

  cancel() {
    this.#ticket++;
    for (const j of this.#jobs) { j.abort(); void api.cancelProgress(j.id).catch(() => {}); }
    this.#jobs.clear();
    this.busy = false;
    this.said = 'Annullato: la scena non è cambiata.';
  }
}
export const scenarioRun = new ScenarioRun();
