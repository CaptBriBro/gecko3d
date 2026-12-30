import type { Fits } from './fits';
// Modular printable track systems (roller coaster, toy train, waterslide, car track).
// Mirrors backend/forma/domain/track.py and the JSON shapes of /api/tracks/*.
// All dimensions in mm, Z up; every piece starts at the origin heading +X.

export type TrackFamilyId = 'coaster' | 'train' | 'waterslide' | 'car' | 'aquatic';
export type TrackLayoutMode = 'assembly' | 'print';
export type TrackConnector = 'auto' | 'dovetail' | 'peg' | 'puzzle';
export type TrackOptionValue = number | boolean | string;
export type TrackOptions = Record<string, TrackOptionValue>;

export const TRACK_FAMILY_IDS: TrackFamilyId[] = ['coaster', 'train', 'waterslide', 'car', 'aquatic'];

/** Centreline of one piece in its local frame (see TrackPath in the backend). */
export interface TrackPath {
  length: number;
  turn: number;
  radius: number;
  rise: number;
  offset: number;
  ease: number;
  /** hump (+) or dip (-) height mid piece, mm; the ends stay level */
  wave: number;
  bank: number;
  twist: number;
  loop: number;
  loop_radius: number;
  samples: number;
}

export const DEFAULT_TRACK_PATH: TrackPath = {
  length: 120,
  turn: 0,
  radius: 150,
  rise: 0,
  offset: 0,
  ease: 0.5,
  wave: 0,
  bank: 0,
  twist: 0,
  loop: 0,
  loop_radius: 80,
  samples: 0
};

/** Backend validation limits of every TrackPath field. */
export const TRACK_PATH_LIMITS: Record<keyof TrackPath, { min: number; max: number; step: number }> = {
  length: { min: 10, max: 800, step: 5 },
  turn: { min: -360, max: 360, step: 15 },
  radius: { min: 20, max: 1500, step: 5 },
  rise: { min: -600, max: 600, step: 5 },
  offset: { min: -400, max: 400, step: 5 },
  ease: { min: 0.05, max: 0.5, step: 0.05 },
  wave: { min: -300, max: 300, step: 5 },
  bank: { min: -80, max: 80, step: 5 },
  twist: { min: -720, max: 720, step: 360 },
  loop: { min: 0, max: 360, step: 360 },
  loop_radius: { min: 25, max: 500, step: 5 },
  samples: { min: 0, max: 200, step: 1 }
};

export type TrackSupportMode = 'joints' | 'full';

export interface TrackPieceCommand {
  kind: 'modular_track';
  family: TrackFamilyId;
  piece: string;
  path?: TrackPath | null;
  connector: TrackConnector;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance; the builders send the project default). */
  fits?: Fits | null;
  ties: boolean;
  elevation: number;
  supports: boolean;
  /** 'full' (default) = also mid-span supports along inclined / long pieces; 'joints' = only under joints */
  support_mode?: TrackSupportMode;
  /** max distance between mid-span supports, mm (null = family default) */
  support_span?: number | null;
  /** common plinth ("soglia comune"): every support foot starts at this height, mm */
  support_base?: number;
  options: TrackOptions;
  layout: TrackLayoutMode;
  /** print volume «XxYxZ» (or one number): oversized pieces are split into segments with pins; null = whole pieces */
  bed?: string | null;
  replace_group?: string | null;
}

export interface TrackSupportCommand {
  kind: 'track_support';
  family: TrackFamilyId;
  levels: number;
  style: string;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance; the builders send the project default). */
  fits?: Fits | null;
  options: TrackOptions;
  layout: TrackLayoutMode;
  replace_group?: string | null;
}

export interface TrackVehicleCommand {
  kind: 'track_vehicle';
  family: TrackFamilyId;
  style: string;
  modules: number;
  module_style: string;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance; the builders send the project default). */
  fits?: Fits | null;
  options: TrackOptions;
  layout: TrackLayoutMode;
  replace_group?: string | null;
}

export interface TrackLayoutItem {
  piece: string;
  path?: TrackPath | null;
  options: TrackOptions;
}

export interface TrackLayoutCommand {
  kind: 'track_layout';
  family: TrackFamilyId;
  items: TrackLayoutItem[];
  elevation: number;
  connector: TrackConnector;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance; the builders send the project default). */
  fits?: Fits | null;
  ties: boolean;
  supports: boolean;
  support_mode?: TrackSupportMode;
  support_span?: number | null;
  support_base?: number;
  /** stretches that lie on a hill, without supports; written by the scene */
  resting?: [number, number][];
  vehicle: boolean;
  layout: TrackLayoutMode;
  /** print volume «XxYxZ» for every piece (an item's options.bed overrides it); null = whole pieces */
  bed?: string | null;
  replace_group?: string | null;
}

export type TrackCommand = TrackPieceCommand | TrackSupportCommand | TrackVehicleCommand | TrackLayoutCommand;
export type TrackCommandKind = TrackCommand['kind'];
export const TRACK_COMMAND_KINDS: TrackCommandKind[] = ['modular_track', 'track_support', 'track_vehicle', 'track_layout'];

/** Recipe stored on every scene object of type 'track_part'. */
export interface TrackRecipe {
  command: TrackCommand;
  index: number;
}

/** [x, y, z, yaw°] */
export type TrackPose = [number, number, number, number];
export type TrackPoint = [number, number, number];

export interface TrackPieceDef {
  id: string;
  label: string;
  group: string;
  description: string;
  ends: string[];
  path: TrackPath;
  end: TrackPose;
  length: number;
  points: TrackPoint[];
  options: TrackOptions;
}

export interface TrackVehicleDef {
  id: string;
  label: string;
  description: string;
  role: 'lead' | 'module';
}

export interface TrackFamilyCatalog {
  id: TrackFamilyId;
  label: string;
  description: string;
  height_step: number;
  gauge: number;
  deck_width: number;
  color: string;
  support_style: string;
  pieces: TrackPieceDef[];
  vehicles: TrackVehicleDef[];
  /** curated example layouts (backend families/<family>_examples.py); may be absent on old servers */
  examples?: TrackExample[];
}

/** A curated, verified example layout served by the catalogue. */
export interface TrackExample {
  id: string;
  label: string;
  description: string;
  items: TrackLayoutItem[];
  elevation: number;
  supports: boolean;
  vehicle: boolean;
  closed: boolean;
  tags: string[];
  /** default convoy for the run simulator (e.g. single cars only on loops) */
  train?: { style: string; modules: number; module_style: string; options: Record<string, number | boolean | string> } | null;
}

export interface TrackPlanPiece {
  piece: string;
  label: string;
  start: TrackPose;
  end: TrackPose;
  points: TrackPoint[];
}

export interface TrackPlan {
  pieces: TrackPlanPiece[];
  closed: boolean;
  closure_gap: number;
  closure_yaw: number;
}

/** Static Italian copy per family, used before (or without) the catalogue. */
export const TRACK_FAMILY_META: Record<TrackFamilyId, { label: string; short: string; tagline: string; color: string }> = {
  coaster: { label: 'Montagne russe', short: 'Coaster', tagline: 'Rotaie tubolari, giri della morte e avvitamenti', color: '#c94f4f' },
  train: { label: 'Binari trenino', short: 'Trenino', tagline: 'Binari con traversine, curve e scambi per locomotive', color: '#4f7fc9' },
  waterslide: { label: 'Scivoli d’acqua', short: 'Scivoli', tagline: 'Canali aperti, tubi chiusi e vasche per biglie e gommoni', color: '#3aa7c4' },
  car: { label: 'Piste macchinine', short: 'Macchinine', tagline: 'Corsie con cordoli, curve paraboliche e rampe', color: '#d39a2f' },
  aquatic: { label: 'Percorso acquatico', short: 'Acquatico', tagline: 'Canale d’acqua vero con copertura trasparente, flange stagne e pompa', color: '#2f8fd3' }
};

export const TRACK_CONNECTOR_LABELS: Record<TrackConnector, { label: string; hint: string }> = {
  auto: { label: 'Automatico', hint: 'Il giunto consigliato per questa famiglia' },
  puzzle: { label: 'Puzzle', hint: 'Incastro a pressione dall’alto, come i binari in legno' },
  dovetail: { label: 'Coda di rondine', hint: 'Scorre dall’alto e non si sfila in orizzontale' },
  peg: { label: 'Perni', hint: 'Due perni cilindrici in fori, molto preciso' }
};

export function isTrackFamily(value: unknown): value is TrackFamilyId {
  return typeof value === 'string' && (TRACK_FAMILY_IDS as string[]).includes(value);
}

export function isTrackCommand(value: unknown): value is TrackCommand {
  const kind = (value as { kind?: unknown } | null | undefined)?.kind;
  return typeof kind === 'string' && (TRACK_COMMAND_KINDS as string[]).includes(kind);
}

export function defaultPieceCommand(family: TrackFamilyId, piece = ''): TrackPieceCommand {
  return {
    kind: 'modular_track',
    family,
    piece,
    path: null,
    connector: 'auto',
    clearance: 0.25,
    ties: true,
    elevation: 0,
    supports: true,
    support_mode: 'full',
    options: {},
    layout: 'assembly'
  };
}

export function defaultSupportCommand(family: TrackFamilyId): TrackSupportCommand {
  return { kind: 'track_support', family, levels: 2, style: 'auto', clearance: 0.25, options: {}, layout: 'assembly' };
}

export function defaultVehicleCommand(family: TrackFamilyId): TrackVehicleCommand {
  return {
    kind: 'track_vehicle',
    family,
    style: 'auto',
    modules: 2,
    module_style: 'auto',
    clearance: 0.25,
    options: {},
    layout: 'assembly'
  };
}

export function defaultLayoutCommand(family: TrackFamilyId, items: TrackLayoutItem[] = []): TrackLayoutCommand {
  return {
    kind: 'track_layout',
    family,
    items,
    elevation: 0,
    connector: 'auto',
    clearance: 0.25,
    ties: true,
    supports: true,
    support_mode: 'full',
    vehicle: false,
    layout: 'assembly'
  };
}
