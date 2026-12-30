// Tracks and ground of the scene that suit each other: what to ask the backend (POST /api/scenery/adapt) and
// how the regenerated groups go back to their place. Pure functions; the work is in sceneRails.svelte.ts.
import type { CadObject, Project, Vec3 } from '../models/project';
import type { AdaptRequest, RailWho, SceneryCommand } from '../models/scenery';
import type { TrackLayoutCommand } from '../models/track';
import { getGroupKey } from './groupHelpers';
import { around, placeParts } from './scenePlacing';

type Pose = [number, number, number, number];
/** themed rocks that are dug out around a track (backend: cad/scenery/adapt.py) */
export const ROCKS = ['rocks', 'islet', 'frozen', 'lavarocks'];
export const adaptsToRails = (c: SceneryCommand | null | undefined): boolean =>
  c?.kind === 'scenery' && c.rail?.who !== 'none' && (c.element === 'hill' || (c.element === 'prop' && ROCKS.includes(c.prop.piece)));

/** Where the origin of the recipe is in the scene: x, y, z, degrees. */
export function recipePose(first: CadObject, from: Vec3): Pose {
  const turn = (first.rotation[2] * 180) / Math.PI, [x, y] = around(from[0], from[1], turn);
  const tidy = (v: number) => Math.round(v * 1000) / 1000;
  return [tidy(first.position[0] - x), tidy(first.position[1] - y), tidy(first.position[2] - from[2]), tidy(turn)];
}

/** The hills, rocks and tracks of the scene; null when there is nothing that could change. */
export function railsRequest(project: Project): AdaptRequest | null {
  const groups = new Map<string, CadObject[]>();
  for (const o of project.cad_objects) {
    const key = getGroupKey(o);
    if (key) groups.set(key, [...(groups.get(key) ?? []), o]);
  }
  const out: AdaptRequest = { grounds: [], tracks: [] };
  for (const [group, parts] of groups) {
    const r = parts[0].mechanical_recipe as (Partial<SceneryCommand> & Partial<TrackLayoutCommand> & { piece?: string }) | undefined;
    if (r?.layout !== 'assembly') continue;
    if (r.kind === 'scenery' && (r.element === 'hill' || (r.element === 'prop' && ROCKS.includes(r.prop?.piece ?? '')))) {
      const first = parts.find((p) => p.mechanical_role === 'scenery_ground') ?? parts[0];
      const v = (r.prop?.values ?? {}) as Record<string, number>;
      out.grounds.push({ group, command: r as SceneryCommand, at: recipePose(first, (first.recipe_position ?? [0, 0, 0]) as Vec3), reach: r.element === 'hill' ? 0 : Math.hypot(v.width ?? 200, v.depth ?? 200) / 2 });
    } else if ((r.kind === 'track_layout' && r.items?.length) || (r.kind === 'modular_track' && r.piece)) {
      const { piece, path, options, ...rest } = r as Record<string, unknown>;
      const command = (r.kind === 'track_layout' ? r : { ...rest, kind: 'track_layout', items: [{ piece, path: path ?? null, options: options ?? {} }] }) as TrackLayoutCommand;
      const elevation = Number(command.elevation ?? 0);
      out.tracks.push({ group, command, at: recipePose(parts[0], [0, 0, elevation]) });
    }
  }
  const before = out.grounds.some((g) => g.command.rails?.length) || out.tracks.some((t) => t.command.resting?.length);
  return (out.grounds.length && out.tracks.length) || before ? out : null;
}

/** Same grounds with another choice about who adapts. */
export const withWho = (r: AdaptRequest, who: RailWho, groups: string[]): AdaptRequest => ({
  ...r, grounds: r.grounds.map((g) => (groups.includes(g.group) ? { ...g, changed: true, command: { ...g.command, rail: { ...g.command.rail, who } } } : g))
});

/** Regenerated parts at the place of the old group. */
export const atPose = (parts: CadObject[], at: Pose): CadObject[] => placeParts(parts, [0, 0, 0], [at[0], at[1], at[2]], at[3]);

/** The scene with some groups regenerated, each one in the place of the old one. */
export function swapGroups(objects: CadObject[], fresh: Map<string, CadObject[]>, id: () => string): CadObject[] {
  const done = new Set<string>();
  return objects.flatMap((o) => {
    const key = getGroupKey(o), parts = key ? fresh.get(key) : undefined;
    if (!key || !parts) return [o];
    if (done.has(key)) return [];
    done.add(key);
    const names = new Map(parts.map((p) => [p.id, id()]));
    return parts.map((p) => ({ ...p, id: names.get(p.id) as string, cuts: p.cuts.map((c) => names.get(c) ?? c), mechanical_group: o.mechanical_group }));
  });
}
