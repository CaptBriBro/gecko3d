import type { Fits } from './fits';
// Printable castle kit: stone bricks, castle structures and whole castles.
// Mirrors backend/forma/domain/castle.py and GET /api/castle/catalog.
// Units in mm, Z up. Everything sits on one modular grid:
//   module = plan unit (brick length, wall thickness, layout grid)
//   course = height of one stone course

export type MasonryStyle = 'ashlar' | 'rubble' | 'brick' | 'rusticated' | 'smooth' | 'fieldstone' | 'drystone' | 'worn';
export type CastleInterlock = 'none' | 'pins' | 'studs' | 'tongue';
export type CastleLayoutMode = 'assembly' | 'print' | 'exploded';
export type CastleRoof = 'none' | 'cone' | 'pyramid' | 'flat';
export type CastleBuild = 'monolithic' | 'sections' | 'bricks';
export type CastleConnector = 'none' | 'dovetail' | 'pins';
export type CastleStairs = 'none' | 'spiral' | 'straight';
export type CastleLights = 'none' | 'windows' | 'torches' | 'all';
export type CastleBattery = 'none' | 'coin_cr2032' | 'aa_2' | 'aa_3' | 'li_18650';
export type MoatBank = 'stone' | 'earth' | 'plain';
export type MoatSeal = 'groove' | 'overlap' | 'none';
export type MoatFlow = 'loop' | 'cascade' | 'still';
export type CastleOptionValue = number | boolean | string;
export type CastleOptions = Record<string, CastleOptionValue>;

export interface Masonry {
  style: MasonryStyle;
  module: number;
  course: number;
  joint: number;
  joint_depth: number;
  bevel: number;
  roughness: number;
  size_variation: number;
  seed: number;
  /** share of stones replaced by bricks or by stones of another colour */
  inserts: number;
  insert_kind: 'brick' | 'stone';
  /** mortar, stones and some darker stones as separate colours */
  two_tone: boolean;
  /** share of the wall still covered by plaster (0 = bare stone) */
  plaster: number;
  plaster_depth: number;
}

export const DEFAULT_MASONRY: Masonry = {
  style: 'ashlar',
  module: 8,
  course: 6,
  joint: 0.6,
  joint_depth: 0.5,
  bevel: 0.6,
  roughness: 0.5,
  size_variation: 0.35,
  seed: 1,
  inserts: 0,
  insert_kind: 'brick',
  two_tone: false,
  plaster: 0,
  plaster_depth: 0.8
};

type Limit = { min: number; max: number; step: number };

/** Backend validation limits of the numeric Masonry fields. */
export const MASONRY_LIMITS: Record<Exclude<keyof Masonry, 'style' | 'insert_kind' | 'two_tone'>, Limit> = {
  module: { min: 3, max: 40, step: 0.5 },
  course: { min: 2, max: 30, step: 0.5 },
  joint: { min: 0, max: 3, step: 0.1 },
  joint_depth: { min: 0, max: 3, step: 0.1 },
  bevel: { min: 0, max: 4, step: 0.1 },
  roughness: { min: 0, max: 1, step: 0.05 },
  size_variation: { min: 0, max: 1, step: 0.05 },
  seed: { min: 0, max: 1_000_000, step: 1 },
  inserts: { min: 0, max: 0.6, step: 0.02 },
  plaster: { min: 0, max: 1, step: 0.05 },
  plaster_depth: { min: 0.4, max: 3, step: 0.1 }
};

/** Interiors and utilities routed through structures (CastleServices). */
export interface CastleServices {
  interior: boolean;
  floors: number;
  stairs: CastleStairs;
  roof_access: boolean;
  cable_shaft: boolean;
  raceway: boolean;
  cable_diameter: number;
  min_bend_radius: number;
  lights: CastleLights;
  led_diameter: number;
  light_pipes: boolean;
  water: boolean;
  tube_diameter: number;
  electronics_bay: boolean;
  bay_size: [number, number, number];
  battery: CastleBattery;
  usb_port: boolean;
}

export const DEFAULT_SERVICES: CastleServices = {
  interior: false,
  floors: 0,
  stairs: 'none',
  roof_access: false,
  cable_shaft: false,
  raceway: false,
  cable_diameter: 6,
  min_bend_radius: 8,
  lights: 'none',
  led_diameter: 5,
  light_pipes: false,
  water: false,
  tube_diameter: 6,
  electronics_bay: false,
  bay_size: [40, 25, 12],
  battery: 'none',
  usb_port: false
};

export const SERVICES_LIMITS = {
  floors: { min: 0, max: 12, step: 1 },
  cable_diameter: { min: 2, max: 20, step: 0.5 },
  min_bend_radius: { min: 0, max: 60, step: 1 },
  led_diameter: { min: 3, max: 10, step: 1 },
  tube_diameter: { min: 3, max: 16, step: 0.5 },
  bay: { min: 5, max: 200, step: 1 }
} satisfies Record<string, Limit>;

/** Water moat segments and plumbing (Moat). */
export interface Moat {
  width: number;
  depth: number;
  floor: number;
  bank: MoatBank;
  seal: MoatSeal;
  tube_diameter: number;
  flow: MoatFlow;
}

export const DEFAULT_MOAT: Moat = {
  width: 40,
  depth: 12,
  floor: 2.4,
  bank: 'stone',
  seal: 'groove',
  tube_diameter: 6,
  flow: 'loop'
};

export const MOAT_LIMITS = {
  width: { min: 10, max: 400, step: 1 },
  depth: { min: 3, max: 120, step: 1 },
  floor: { min: 1.2, max: 10, step: 0.2 },
  tube_diameter: { min: 3, max: 16, step: 0.5 }
} satisfies Record<string, Limit>;

export interface CastleBrickCommand {
  kind: 'castle_brick';
  shape: string;
  length: number;
  depth: number;
  height: number;
  radius: number;
  variants: number;
  /** shape 'custom': plan outline in mm ([x, y] points, counter-clockwise). */
  outline?: [number, number][] | null;
  outline_radius?: number;
  /** null = style defaults from masonry. */
  modifiers?: StoneModifier[] | null;
  interlock: CastleInterlock;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance). */
  fits?: Fits | null;
  masonry: Masonry;
  options: CastleOptions;
  layout: CastleLayoutMode;
  /** castle style id (catalogue `styles`): the backend fills the look fields not set explicitly. */
  style?: string | null;
  replace_group?: string | null;
}

export type StoneModifierKind =
  | 'bevel'
  | 'round_edges'
  | 'chip_corners'
  | 'chip_edges'
  | 'bossage'
  | 'erode'
  | 'crack'
  | 'tool_marks'
  | 'pits'
  | 'taper'
  | 'warp'
  | 'size_jitter';
export type StoneModifierFaces = 'visible' | 'front' | 'top' | 'all';

/** One step of the modifier stack applied to a brick, in order. */
export interface StoneModifier {
  kind: StoneModifierKind;
  enabled: boolean;
  amount: number;
  randomness: number;
  count: number;
  faces: StoneModifierFaces;
  seed_offset: number;
}

/** Catalogue description of a modifier kind (GET /api/castle/catalog → modifiers). */
export interface StoneModifierDef {
  kind: string;
  label: string;
  description: string;
  amount: { min: number; max: number; step: number; unit: string; default?: number };
  count: boolean;
}

export const MODIFIER_LIMITS = {
  amount: { min: 0, max: 10, step: 0.1 },
  randomness: { min: 0, max: 1, step: 0.05 },
  count: { min: 0, max: 40, step: 1 },
  seed_offset: { min: 0, max: 100000, step: 1 },
  stack: 16
};

/** Static Italian copy, used when the catalogue does not describe modifiers. */
export const STONE_MODIFIER_FALLBACK: StoneModifierDef[] = [
  { kind: 'bevel', label: 'Smusso', description: 'Taglia gli spigoli a 45°: la pietra sembra squadrata a mano', amount: { min: 0, max: 3, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'round_edges', label: 'Spigoli arrotondati', description: 'Arrotonda gli spigoli come una pietra consumata', amount: { min: 0, max: 3, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'chip_corners', label: 'Angoli scheggiati', description: 'Rompe qualche angolo: dimensione della scheggia e quante per pietra', amount: { min: 0, max: 4, step: 0.1, unit: 'mm' }, count: true },
  { kind: 'chip_edges', label: 'Spigoli intaccati', description: 'Piccole tacche lungo gli spigoli', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: true },
  { kind: 'bossage', label: 'Bugna', description: 'Faccia a vista bombata e sporgente (bugnato)', amount: { min: 0, max: 3, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'erode', label: 'Erosione', description: 'Ammorbidisce e rovina la sagoma delle facce a vista', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'crack', label: 'Crepe', description: 'Sottili crepe sulla faccia: profondità e numero', amount: { min: 0, max: 1.5, step: 0.1, unit: 'mm' }, count: true },
  { kind: 'tool_marks', label: 'Segni di scalpello', description: 'Righe lasciate dagli attrezzi dello scalpellino', amount: { min: 0, max: 1, step: 0.05, unit: 'mm' }, count: true },
  { kind: 'pits', label: 'Buchini', description: 'Piccoli fori e porosità nella pietra: diametro e numero', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: true },
  { kind: 'taper', label: 'Rastremazione', description: 'Pietra leggermente trapezoidale (mm per lato)', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'warp', label: 'Faccia irregolare', description: 'La faccia a vista non è perfettamente piana né parallela', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: false },
  { kind: 'size_jitter', label: 'Misura variabile', description: 'Cambia di poco la misura della sola faccia a vista', amount: { min: 0, max: 2, step: 0.1, unit: 'mm' }, count: false }
];

export const MODIFIER_FACES_META: Record<StoneModifierFaces, { label: string; hint: string }> = {
  visible: { label: 'A vista', hint: 'Solo le facce che si vedono: le facce di appoggio restano piane e combaciano' },
  front: { label: 'Fronte', hint: 'Solo la faccia anteriore' },
  top: { label: 'Sopra', hint: 'Solo la faccia superiore' },
  all: { label: 'Tutte', hint: 'Anche le facce di contatto: i mattoni potrebbero non combaciare perfettamente' }
};

export function defaultModifier(def: Pick<StoneModifierDef, 'kind' | 'amount' | 'count'>): StoneModifier {
  const span = def.amount.max - def.amount.min;
  const preferred = def.amount.default ?? def.amount.min + span * 0.3;
  const amount = Math.min(MODIFIER_LIMITS.amount.max, Math.max(0, Number(preferred.toFixed(2))));
  return { kind: def.kind as StoneModifierKind, enabled: true, amount, randomness: 0.5, count: def.count ? 3 : 0, faces: 'visible', seed_offset: 0 };
}

export const BRICK_LIMITS = {
  length: { min: 1, max: 12, step: 1 },
  depth: { min: 1, max: 6, step: 1 },
  height: { min: 1, max: 8, step: 1 },
  radius: { min: 0, max: 1000, step: 1 },
  variants: { min: 1, max: 24, step: 1 },
  outline_radius: { min: 0, max: 20, step: 0.1 },
  outline_points: { min: 3, max: 64, step: 1 },
  clearance: { min: 0, max: 1, step: 0.05 }
} satisfies Record<string, Limit>;

export interface CastleStructureCommand {
  kind: 'castle_structure';
  structure: string;
  length: number;
  width: number;
  radius: number;
  height: number;
  thickness: number;
  crenellations: boolean;
  arrow_slits: number;
  windows: number;
  door: boolean;
  roof: CastleRoof;
  machicolations: boolean;
  walkway: boolean;
  build: CastleBuild;
  connector: CastleConnector;
  clearance: number;
  /** per-connector fits (null/absent = legacy single clearance). */
  fits?: Fits | null;
  masonry: Masonry;
  services: CastleServices;
  moat: Moat;
  /** designed brick used for build 'bricks' and the masonry look. */
  brick?: CastleBrickCommand | null;
  options: CastleOptions;
  layout: CastleLayoutMode;
  /** castle style id (catalogue `styles`): the backend fills the look fields not set explicitly. */
  style?: string | null;
  replace_group?: string | null;
}

export const STRUCTURE_LIMITS = {
  length: { min: 10, max: 1200, step: 1 },
  width: { min: 10, max: 800, step: 1 },
  radius: { min: 8, max: 400, step: 1 },
  height: { min: 2, max: 200, step: 1 },
  thickness: { min: 1, max: 12, step: 1 },
  arrow_slits: { min: 0, max: 24, step: 1 },
  windows: { min: 0, max: 24, step: 1 },
  clearance: { min: 0, max: 1, step: 0.05 }
} satisfies Record<string, Limit>;

export interface CastlePlacement {
  structure: CastleStructureCommand;
  x: number;
  y: number;
  rotation: number;
}

export const PLACEMENT_LIMITS = { xy: { min: -5000, max: 5000, step: 1 }, rotation: { min: -360, max: 360, step: 15 } };
export const LAYOUT_LIMITS = { size: { min: 60, max: 2000, step: 1 }, items: 40 };

/** Fast castle from a drawn perimeter (layout preset 'quick'). */
export interface QuickBuild {
  perimeter: [number, number][];
  closed: boolean;
  tower: string;
  tower_radius: number;
  tower_extra_courses: number;
  wall_height: number;
  wall_thickness: number;
  gate_edge: number;
  keep: boolean;
  long_wall_tower_every: number;
  brick?: CastleBrickCommand | null;
}

export const QUICK_LIMITS = {
  points: { min: 2, max: 24 },
  tower_radius: { min: 8, max: 400, step: 1 },
  tower_extra_courses: { min: 0, max: 60, step: 1 },
  wall_height: { min: 2, max: 200, step: 1 },
  wall_thickness: { min: 1, max: 12, step: 1 },
  gate_edge: { min: -1, max: 23 },
  long_wall_tower_every: { min: 0, max: 2000, step: 8 }
};

export function defaultQuickBuild(): QuickBuild {
  return {
    perimeter: [
      [-96, -72],
      [96, -72],
      [96, 72],
      [-96, 72]
    ],
    closed: true,
    tower: 'round_tower',
    tower_radius: 32,
    tower_extra_courses: 4,
    wall_height: 16,
    wall_thickness: 2,
    gate_edge: 0,
    keep: false,
    long_wall_tower_every: 0,
    brick: null
  };
}

export interface CastleLayoutCommand {
  kind: 'castle_layout';
  preset: string;
  size: number;
  quick?: QuickBuild | null;
  items: CastlePlacement[];
  masonry: Masonry;
  services: CastleServices;
  moat: boolean;
  moat_settings: Moat;
  /** castle-wide fits, propagated to every structure without its own. */
  fits?: Fits | null;
  options: CastleOptions;
  layout: CastleLayoutMode;
  /** castle style id (catalogue `styles`): the backend fills the look fields not set explicitly. */
  style?: string | null;
  replace_group?: string | null;
}

export type CastleCommand = CastleBrickCommand | CastleStructureCommand | CastleLayoutCommand;
export type CastleCommandKind = CastleCommand['kind'];
export const CASTLE_COMMAND_KINDS: CastleCommandKind[] = ['castle_brick', 'castle_structure', 'castle_layout'];

/** Footprint used by the 2D plan (optional catalogue hint, otherwise guessed from the id). */
export type CastleFootprint = 'round' | 'square' | 'linear';

/** One entry of GET /api/castle/catalog (bricks, structures or presets). */
export interface CastleCatalogEntry {
  id: string;
  label: string;
  group: string;
  description: string;
  defaults: Record<string, unknown>;
  footprint?: CastleFootprint;
  /** bricks: id of the modifier preset the backend uses while `modifiers` is null */
  preset?: string | null;
}

/** Ready-made modifier stack (catalog → modifier_presets). */
export interface StoneModifierPreset {
  id: string;
  label: string;
  description: string;
  modifiers: StoneModifier[];
}

/** Coordinated set of stones (catalog → brick_sets); `brick` is the shape that generates it. */
export interface CastleBrickSet {
  id: string;
  brick: string;
  label: string;
  description: string;
  color: string;
  preset: string | null;
  items: { shape: string; length?: number; height?: number; radius?: number }[];
}

export interface CastleCatalog {
  bricks: CastleCatalogEntry[];
  structures: CastleCatalogEntry[];
  presets: CastleCatalogEntry[];
  modifiers: StoneModifierDef[];
  modifier_presets: StoneModifierPreset[];
  brick_sets: CastleBrickSet[];
  /** castle styles (backend cad/castle/styles.py): look only, never the plan. */
  styles?: CastleStyle[];
}

export type CastleStyleRole = 'stone' | 'stone_dark' | 'roof' | 'wood' | 'cloth' | 'metal' | 'brick' | 'plaster' | 'mortar';

/** One castle style: masonry look, brick modifier preset, roofs, crenels, arches, decor, colours. */
export interface CastleStyle {
  id: string;
  label: string;
  description: string;
  masonry: Partial<Omit<Masonry, 'module' | 'course' | 'seed'>>;
  modifier_preset: string;
  roof: 'peaked' | 'flat';
  roof_slope: number;
  crenellation: 'guelfa' | 'ghibellina';
  arch: 'round' | 'pointed';
  window: string;
  slit: string;
  decor: 'banners' | 'flags' | 'none';
  colors: Record<CastleStyleRole, string>;
  /** structure options filled by the style */
  options: CastleOptions;
  /** roof per roofed structure id */
  roofs: Record<string, CastleRoof>;
  /** stone, dark stone, roof, cloth */
  preview: string[];
}

/** Per-shape brick options (`options` of castle_brick), with Italian labels. */
export type BrickOptionMeta =
  | { type: 'number'; label: string; min: number; max: number; step: number; unit?: string; hint?: string }
  | { type: 'bool'; label: string; hint?: string }
  | { type: 'choice'; label: string; choices: Record<string, { label: string; hint: string }> };

export const BRICK_OPTION_META: Record<string, BrickOptionMeta> = {
  braccio: { type: 'number', label: 'Lunghezza del braccio', min: 1, max: 12, step: 1, unit: 'moduli', hint: 'Il secondo lato del cantonale' },
  scanalature: { type: 'number', label: 'Scanalature', min: 0, max: 24, step: 1, hint: '0 = rocchio liscio' },
  forma: {
    type: 'choice',
    label: 'Forma del tetto',
    choices: { cono: { label: 'Cono', hint: 'Tetto a punta conico' }, piatto: { label: 'Piatto', hint: 'Cappello basso e piatto' } }
  },
  altezza: { type: 'number', label: 'Altezza del cono', min: 0.5, max: 3, step: 0.1, unit: '× raggio' },
  conci: { type: 'number', label: 'Conci dell’arco', min: 3, max: 41, step: 2, hint: 'Quante pietre compongono l’arco intero' },
  cima: {
    type: 'choice',
    label: 'Cima del merlo',
    choices: {
      smussata: { label: 'Smussata', hint: 'Spigoli superiori smussati' },
      guelfa: { label: 'Guelfa', hint: 'Cima piatta e squadrata' },
      ghibellina: { label: 'Ghibellina', hint: 'A coda di rondine' }
    }
  },
  feritoia: { type: 'bool', label: 'Feritoia nel merlo' },
  sporto: { type: 'number', label: 'Sporgenza', min: 0.5, max: 4, step: 0.1, unit: 'moduli' },
  croce: { type: 'bool', label: 'Feritoia a croce' },
  oculi: { type: 'bool', label: 'Oculi alle estremità' },
  arco: { type: 'bool', label: 'Arco di scarico' },
  pendenza: { type: 'number', label: 'Pendenza della scarpa', min: 3, max: 35, step: 1, unit: '°' },
  toro: { type: 'bool', label: 'Cordolo (toro) in cima' },
  bugna: {
    type: 'choice',
    label: 'Tipo di bugna',
    choices: {
      cuscino: { label: 'A cuscino', hint: 'Faccia bombata e morbida' },
      diamante: { label: 'A diamante', hint: 'Faccia a punta di diamante' },
      rustico: { label: 'Rustica', hint: 'Faccia grezza e spaccata' }
    }
  },
  spessore: { type: 'number', label: 'Spessore', min: 1.2, max: 12, step: 0.2, unit: 'mm' }
};

/** Meta for an option key, guessed from the value when the key is unknown. */
export function brickOptionMeta(key: string, value: number | boolean | string): BrickOptionMeta | null {
  const m = BRICK_OPTION_META[key];
  if (m) return m;
  const label = key.replace(/[_-]+/g, ' ').replace(/^./, (c) => c.toUpperCase());
  if (typeof value === 'boolean') return { type: 'bool', label };
  if (typeof value === 'number') {
    const max = Math.max(1, Math.abs(value) * 3);
    return { type: 'number', label, min: 0, max, step: Number.isInteger(value) ? 1 : 0.1 };
  }
  return null;
}

// ---------------------------------------------------------------- Italian copy

export const MASONRY_STYLE_META: Record<MasonryStyle, { label: string; hint: string }> = {
  ashlar: { label: 'Conci squadrati', hint: 'Pietre tagliate a blocchi regolari, il classico muro di castello' },
  rubble: { label: 'Pietrame', hint: 'Sassi irregolari di forme diverse, aspetto rustico e antico' },
  brick: { label: 'Mattoni', hint: 'Mattoni piccoli e regolari, come le mura in cotto' },
  rusticated: { label: 'Bugnato', hint: 'Blocchi con la faccia sporgente e grezza, molto scenografico' },
  fieldstone: { label: 'Sassi tondi', hint: 'Sassi arrotondati di misure diverse, incastrati senza file: il muro di campagna e di borgo' },
  worn: { label: 'Pietra consumata', hint: 'Blocchi irregolari mangiati dal tempo, su file appena accennate: rocche e case da presepe' },
  drystone: { label: 'Pietra a secco', hint: 'Pietre piatte posate una sull’altra senza malta: muretti e recinti' },
  smooth: { label: 'Liscio', hint: 'Superficie quasi piana con fughe leggere: si stampa più in fretta' }
};

/** Masonry styles whose stones do not follow courses (no single-stone build). */
export const LOOSE_MASONRY: MasonryStyle[] = ['fieldstone', 'worn', 'drystone'];

export const INSERT_META: Record<Masonry['insert_kind'], { label: string; hint: string }> = {
  brick: { label: 'Mattoni', hint: 'Al posto di alcune pietre ci sono due o tre file di mattoni' },
  stone: { label: 'Pietre scure', hint: 'Alcune pietre hanno un altro colore' }
};

/** Finishes of a structure (`options` of castle_structure). */
export const ARCH_TRIM_META = {
  none: { label: 'Nessuno', hint: 'L’arco segue la muratura' },
  brick: { label: 'Mattoni', hint: 'Una fila di mattoni intorno ad archi, porte e finestre ad arco' },
  stone: { label: 'Conci', hint: 'Una fila di pietre squadrate intorno agli archi' }
};
export const ROOF_COVER_META = {
  tiles: { label: 'Tegole', hint: 'File di tegole sfalsate' },
  slabs: { label: 'Lastre di pietra', hint: 'Lastre grandi e irregolari, come i tetti di montagna' }
};
export const COPING_META = {
  stones: { label: 'Sassi in cima', hint: 'Una fila di sassi chiude il muretto' },
  flat: { label: 'Piana', hint: 'La cima resta liscia' }
};

export const INTERLOCK_META: Record<CastleInterlock, { label: string; hint: string }> = {
  none: { label: 'Nessuno', hint: 'Mattoni lisci da incollare' },
  pins: { label: 'Perni', hint: 'Fori sopra e sotto per perni di filamento o stuzzicadenti' },
  studs: { label: 'Bottoni', hint: 'Bottoni sopra e incavi sotto, come i mattoncini da costruzione' },
  tongue: { label: 'Maschio-femmina', hint: 'Una nervatura entra nella scanalatura del mattone sopra' }
};

export const ROOF_META: Record<CastleRoof, { label: string; hint: string }> = {
  none: { label: 'Nessuno', hint: 'Terrazza aperta (con merli se attivi)' },
  cone: { label: 'Cono', hint: 'Tetto a punta per torri tonde' },
  pyramid: { label: 'Piramide', hint: 'Tetto a quattro falde per torri quadrate' },
  flat: { label: 'Piano', hint: 'Copertura piatta' }
};

export const BUILD_META: Record<CastleBuild, { label: string; hint: string }> = {
  monolithic: { label: 'Monolitico', hint: 'Un solo pezzo per struttura: il più rapido da stampare' },
  sections: { label: 'A sezioni', hint: 'Divisa in tronchi impilabili che entrano nella stampante' },
  bricks: { label: 'Mattone per mattone', hint: 'Ogni pietra è un pezzo: lento ma realistico (molte parti)' }
};

export const CONNECTOR_META: Record<CastleConnector, { label: string; hint: string }> = {
  none: { label: 'Nessuno', hint: 'Facce piane da accostare o incollare' },
  dovetail: { label: 'Coda di rondine', hint: 'Si infila dall’alto e non si sfila di lato' },
  pins: { label: 'Perni', hint: 'Fori allineati per perni di filamento' }
};

export const STAIRS_META: Record<CastleStairs, { label: string; hint: string }> = {
  none: { label: 'Nessuna', hint: 'Niente scale interne' },
  spiral: { label: 'A chiocciola', hint: 'Scala a spirale attorno a un pilastro: ideale nelle torri tonde' },
  straight: { label: 'Dritta', hint: 'Rampe dritte lungo le pareti: per torri quadrate e mastio' }
};

export const LIGHTS_META: Record<CastleLights, { label: string; hint: string }> = {
  none: { label: 'Nessuna', hint: 'Nessuna sede per LED' },
  windows: { label: 'Finestre', hint: 'Un LED dietro ogni finestra illumina l’interno' },
  torches: { label: 'Torce', hint: 'Sedi per LED a forma di torcia sulle pareti esterne' },
  all: { label: 'Tutte', hint: 'Finestre e torce insieme' }
};

export const BATTERY_META: Record<CastleBattery, { label: string; hint: string }> = {
  none: { label: 'Nessuna', hint: 'Alimentazione dall’esterno (USB o cavo)' },
  coin_cr2032: { label: 'Bottone CR2032', hint: '3 V, piccola: qualche LED per poche ore' },
  aa_2: { label: '2 × AA', hint: '3 V, per LED e piccoli circuiti' },
  aa_3: { label: '3 × AA', hint: '4,5 V, per schede tipo Arduino a basso consumo' },
  li_18650: { label: 'Litio 18650', hint: '3,7 V ricaricabile: serve un circuito di protezione e ricarica' }
};

export const MOAT_BANK_META: Record<MoatBank, { label: string; hint: string }> = {
  stone: { label: 'Pietra', hint: 'Sponde in muratura come il resto del castello' },
  earth: { label: 'Terra', hint: 'Argini irregolari in terra battuta' },
  plain: { label: 'Liscia', hint: 'Sponde semplici, da dipingere o decorare' }
};

export const MOAT_SEAL_META: Record<MoatSeal, { label: string; hint: string }> = {
  groove: { label: 'Scanalatura', hint: 'Una gola tra i pezzi da riempire con silicone o guarnizione' },
  overlap: { label: 'Sovrapposizione', hint: 'Un labbro del pezzo copre la giunta del vicino' },
  none: { label: 'Nessuna', hint: 'Giunte semplici: il fossato non terrà l’acqua senza sigillante' }
};

export const MOAT_FLOW_META: Record<MoatFlow, { label: string; hint: string }> = {
  loop: { label: 'Circolare', hint: 'L’acqua gira tutto intorno spinta da una piccola pompa' },
  cascade: { label: 'A cascata', hint: 'I tratti scendono a gradini e l’acqua torna su con un tubo' },
  still: { label: 'Ferma', hint: 'Acqua stagnante, senza pompa né tubi' }
};

export const LAYOUT_MODE_LABELS: Record<CastleLayoutMode, string> = {
  assembly: 'Montato',
  print: 'Per la stampa',
  exploded: 'Esploso'
};

// ---------------------------------------------------------------- guards & defaults

export function isCastleCommand(value: unknown): value is CastleCommand {
  const kind = (value as { kind?: unknown } | null | undefined)?.kind;
  return typeof kind === 'string' && (CASTLE_COMMAND_KINDS as string[]).includes(kind);
}

export function defaultBrickCommand(shape = '', masonry: Masonry = DEFAULT_MASONRY): CastleBrickCommand {
  return {
    kind: 'castle_brick',
    shape,
    length: 2,
    depth: 1,
    height: 1,
    radius: 0,
    variants: 1,
    outline: null,
    outline_radius: 0,
    modifiers: null,
    interlock: 'pins',
    clearance: 0.2,
    masonry: { ...masonry },
    options: {},
    layout: 'print'
  };
}

export function defaultStructureCommand(structure = '', masonry: Masonry = DEFAULT_MASONRY): CastleStructureCommand {
  return {
    kind: 'castle_structure',
    structure,
    length: 120,
    width: 60,
    radius: 30,
    height: 16,
    thickness: 2,
    crenellations: true,
    arrow_slits: 2,
    windows: 0,
    door: false,
    roof: 'none',
    machicolations: false,
    walkway: true,
    build: 'monolithic',
    connector: 'dovetail',
    clearance: 0.2,
    masonry: { ...masonry },
    services: structuredClone(DEFAULT_SERVICES),
    moat: { ...DEFAULT_MOAT },
    options: {},
    layout: 'assembly'
  };
}

export function defaultLayoutCommand(masonry: Masonry = DEFAULT_MASONRY): CastleLayoutCommand {
  return {
    kind: 'castle_layout',
    preset: 'custom',
    size: 240,
    quick: null,
    items: [],
    masonry: { ...masonry },
    services: structuredClone(DEFAULT_SERVICES),
    moat: false,
    moat_settings: { ...DEFAULT_MOAT },
    options: {},
    layout: 'assembly'
  };
}
