// Types of the scenery kit (backend: domain/scenery.py, domain/village.py). Defaults, presets and
// labels come from GET /api/scenery/catalog.
import type { TrackVehicles } from '../editor/scenePlacing';
import type { TrackLayoutCommand } from './track';

export type SceneryElement = 'hill' | 'cave' | 'tree' | 'paving' | 'bench' | 'lamp' | 'fountain' | 'village' | 'sample' | 'prop';
export type TreeKind = 'broadleaf' | 'conifer' | 'cypress' | 'palm' | 'bare' | 'bush';
/** one crown, a tuft on every branch, or only trunk and branches */
export type TreeLeaves = 'one' | 'tufts' | 'none';
export interface SceneryPad { x: number; y: number; shape: 'round' | 'rect'; width: number; depth: number; height: number; turn: number }
type Values = Record<string, unknown>;
/** who changes when a track and the ground meet */
export type RailWho = 'ground' | 'track' | 'none';
export interface RailRule { who: RailWho; tunnel: boolean; portal: boolean; fill: number }
export interface AdaptRequest {
  grounds: { group: string; command: SceneryCommand; at: [number, number, number, number]; reach: number; changed?: boolean }[];
  tracks: { group: string; command: TrackLayoutCommand; at: [number, number, number, number] }[];
}
export interface AdaptAnswer { grounds: { group: string; command: SceneryCommand }[]; tracks: { group: string; command: TrackLayoutCommand }[]; problems: string[] }
export type PropValue = boolean | number | string;

export interface SceneryCommand {
  kind: 'scenery';
  element: SceneryElement;
  /** height of a person in the scene, mm */
  person: number;
  hill: Values & { seed: number; pads: SceneryPad[]; path: Values };
  cave: Values & { enabled: boolean };
  grove: Values & { count: number; kinds: TreeKind[]; leaves: TreeLeaves };
  tree: Values & { kind: TreeKind; height: number; seed: number; leaves: TreeLeaves; custom: boolean; wood: Values };
  paving: Values & { seed: number };
  bench: Values;
  lamp: Values;
  fountain: Values;
  village: Values & { seed: number };
  /** one piece of the themed scenarios; its controls come from the catalogue */
  prop: { piece: string; values: Record<string, PropValue>; mount: 'flat' | 'peg'; seed: number };
  bed_x: number;
  bed_y: number;
  bed_z: number;
  split: boolean;
  rail: RailRule;
  /** tracks over this ground, written by the scene */
  rails: { group: string; track: TrackLayoutCommand; at: [number, number, number, number] }[];
  /** empty space on each side of every joint, mm */
  clearance: number;
  layout: 'assembly' | 'print';
  replace_group?: string | null;
}
interface PropFieldBase { id: string; label: string; hint?: string; when?: Record<string, PropValue[]> }
export type PropField = PropFieldBase & (
  | { type: 'slider'; min: number; max: number; step: number; unit: 'mm' | '°' | '%' | ''; zero?: string }
  | { type: 'pick'; options: { id: string; label: string }[] }
  | { type: 'check' }
);
export interface PropPiece { id: string; label: string; theme: string; hint: string; seeded: boolean; fields: PropField[]; values: Record<string, PropValue> }
/** gate = over the track, hero = the big one, near = along the track, scatter = here and there */
export type ScenarioRole = 'gate' | 'hero' | 'near' | 'scatter';
export interface ScenarioItem { role: ScenarioRole; count: [number, number]; variants: number; gap: number; command: Record<string, unknown>; /** paths with the values to draw from */ choices: Record<string, unknown[]> }
export interface Scenario { theme: string; label: string; hint: string; items: ScenarioItem[] }
export interface PropCatalog { themes: { id: string; label: string }[]; pieces: PropPiece[]; vehicles: TrackVehicles; scenarios: Scenario[] }
export interface SceneryPreset { id: string; label: string; hint: string; command: SceneryCommand }
export interface SceneryCatalog {
  defaults: SceneryCommand;
  trees: { id: TreeKind; label: string; hint: string; width: number; defaults: SceneryCommand['tree']; woods: Record<TreeLeaves, Values> }[];
  vehicles: { id: string; label: string; width: number; height: number }[];
  styles: Record<'patterns' | 'shapes' | 'benches' | 'lamps' | 'fountains', { id: string; label: string }[]>;
  presets: SceneryPreset[];
  props: PropCatalog;
}
type Line = [number, number][];
/** The design seen from above, mm; X to the right, Y away from the viewer. */
export interface SceneryMap {
  outline: Line;
  levels?: { z: number; lines: Line[] }[];
  pads?: { label: string; z: number; line: Line }[];
  path?: { line: Line; width: number } | null;
  cave?: Line | null;
  rails?: { line: Line; width: number; tunnel: boolean }[];
  trees?: { x: number; y: number; r: number; kind: TreeKind }[];
  seams?: { x: number[]; y: number[] };
  pieces?: { kind: string; line: Line }[];
}
export interface SceneryPlan {
  /** null: known only from the finished 3D */
  size: { width: number; depth: number; height: number } | null;
  pieces: Record<string, number> | null;
  notes: string[];
  /** «Come si monta» */
  steps: string[];
  map: SceneryMap | null;
}
export const isSceneryCommand = (c: { kind?: string } | null | undefined): c is SceneryCommand => c?.kind === 'scenery';
