// Types of the terrarium kit (backend: domain/terrarium.py). Defaults, labels and
// limits are not repeated here: they come from GET /api/terrarium/catalog.
export type TerrariumSideId = 'front' | 'back' | 'left' | 'right' | 'top' | 'bottom';
export type TerrariumFill = 'open' | 'glass' | 'acrylic' | 'wood' | 'mesh' | 'slats' | 'door' | 'double_door' | 'sliding';
export type TerrariumModuleKind = 'drawers' | 'habitat' | 'electronics' | 'lid' | 'legs';
export type TerrariumMount = 'ceiling' | 'floor' | 'back' | 'left' | 'right' | 'shelf';
export type TerrariumFeature = 'sides' | 'lip' | 'shelves' | 'drawers' | 'electronics' | 'equipment' | 'bands' | 'tub' | 'low_shelf';
export type TerrariumPane = 'glass' | 'acrylic' | 'wood' | 'mesh';

export interface TerrariumJoint {
  kind: string;
  clearance: number;
  tenon_length: number;
  tenon_thickness: number;
  dowel_diameter: number;
  dowel_length: number;
  screw_diameter: number;
  screw_length: number;
  count: number;
}
export interface TerrariumFrame {
  material: string;
  post: number;
  rail_height: number;
  groove: number;
  panel_clearance: number;
  joint: TerrariumJoint;
}
export interface TerrariumHole {
  shape: 'round' | 'rect';
  x: number;
  y: number;
  width: number;
  height: number;
}
export interface TerrariumSide {
  fill: TerrariumFill;
  thickness: number;
  pane: TerrariumPane;
  hinge: 'left' | 'right';
  framed: boolean;
  leaf_width: number;
  gap: number;
  leaf_panel: 'none' | TerrariumPane;
  leaf_panel_height: number;
  fittings: boolean;
  band: 'none' | 'above' | 'below';
  band_fill: 'open' | TerrariumPane;
  band_height: number;
  slat_width: number;
  slat_gap: number;
  holes: TerrariumHole[];
}
export interface TerrariumShelf {
  height: number;
  width: number;
  depth: number;
  side: 'left' | 'right';
  thickness: number;
}
export interface TerrariumTub {
  guides?: 'rim' | 'floor';
  width: number;
  depth: number;
  height: number;
  rim: number;
  wall: number;
  pull: 'front' | 'back' | 'left' | 'right';
  lift: number;
  play: number;
}
export interface TerrariumDrawers {
  rows: number;
  columns: number;
  joint: string;
  clearance: number;
  finger_width: number;
  front_thickness: number;
  side_thickness: number;
  bottom_thickness: number;
  side_gap: number;
  handle: 'cutout' | 'knob' | 'none';
}
export interface TerrariumElectronics {
  plate: boolean;
  plate_thickness: number;
  standoff: number;
  fans: number;
  fan_size: 40 | 60 | 80 | 92 | 120;
  vents: boolean;
  cable_holes: number;
  cable_diameter: number;
}
export interface TerrariumEquipment {
  type: string;
  label: string;
  mount: TerrariumMount;
  shelf: number;
  x: number;
  y: number;
  turned: boolean;
  length: number;
  width: number;
  height: number;
  cable_hole: boolean;
}
export interface TerrariumModule {
  id: string;
  kind: TerrariumModuleKind;
  label: string;
  width: number;
  depth: number;
  height: number;
  on: string | null;
  align_x: 'left' | 'center' | 'right';
  align_y: 'front' | 'center' | 'back';
  offset_x: number;
  offset_y: number;
  frame: TerrariumFrame | null;
  sides: Record<TerrariumSideId, TerrariumSide>;
  lip_height: number;
  lip_vents: boolean;
  shelves: TerrariumShelf[];
  tub: TerrariumTub | null;
  low_shelf: number;
  feet: 'none' | 'levelling' | 'rubber' | 'caster';
  feet_height: number;
  drawers: TerrariumDrawers;
  electronics: TerrariumElectronics;
  equipment: TerrariumEquipment[];
}
export interface TerrariumStackJoint {
  pins: boolean;
  diameter: number;
  length: number;
  clearance: number;
}
export interface TerrariumCommand {
  kind: 'terrarium';
  replace_group?: string | null;
  frame: TerrariumFrame;
  modules: TerrariumModule[];
  stack: TerrariumStackJoint;
  opening: number;
  layout: 'assembly' | 'print';
  /** printer, mm: printed parts larger than it are divided */
  bed?: number[];
  split?: boolean;
}

interface Entry {
  id: string;
  label: string;
  hint: string;
}
export interface TerrariumDevice extends Entry {
  group: string;
  size: [number, number, number];
  color: string;
  mounts: TerrariumMount[];
  tube: boolean;
  spot: boolean;
  port: boolean;
  rim: number;
}
export interface TerrariumModuleDef extends Entry {
  id: TerrariumModuleKind;
  features: TerrariumFeature[];
  rails: string[];
  defaults: TerrariumModule;
}
export interface TerrariumPreset extends Entry {
  modules: TerrariumModule[];
}
export interface TerrariumCatalog {
  materials: (Entry & { color: string; joints: string[]; slotted: boolean })[];
  joints: (Entry & { fields: (keyof TerrariumJoint)[] })[];
  drawer_joints: Entry[];
  fills: (Entry & { id: TerrariumFill; fields: string[]; horizontal: boolean })[];
  devices: TerrariumDevice[];
  modules: TerrariumModuleDef[];
  presets: TerrariumPreset[];
  defaults: { frame: TerrariumFrame; stack: TerrariumStackJoint; side: TerrariumSide; shelf: TerrariumShelf; tub: TerrariumTub };
  limits: { modules: number; parts: number };
}

/** One machining (or several equal ones in a row) of a piece to cut. */
export interface CutWork {
  letter: string;
  count: number;
  what: string;
  /** it sticks out (tenon) instead of being cut away */
  add: boolean;
  face: string;
  measure: string;
  place: string;
  mates: string[];
}
export interface CutView {
  face: string;
  width: number;
  height: number;
  /** x, y, width, height of the main block; y upwards */
  body: number[];
  round: boolean;
  items: { letter: string; add: boolean; hidden: boolean; x: number; y: number; w: number; h: number; circle?: boolean; points?: number[][] }[];
  marks: number[][];
}
/** Pieces of one line of the list that are worked in the same way. */
export interface CutVariant {
  count: number;
  parts: { module: string; name: string }[];
  mirror_of: number | null;
  size: number[];
  round: boolean;
  ends: string[];
  works: CutWork[];
  views: CutView[];
}
export interface CutRow {
  stock: string;
  stock_label: string;
  material: string;
  name: string;
  length: number;
  width: number;
  thickness: number;
  count: number;
  /** only in the workshop list */
  variants?: CutVariant[];
}
export type TerrariumWorkshop = Pick<TerrariumPlan, 'size' | 'weight' | 'cut_list' | 'hardware' | 'notes'>;

export interface TerrariumPlan {
  size: { width: number; depth: number; height: number };
  weight: number;
  part_count: number;
  modules: { id: string; kind: TerrariumModuleKind; label: string; kind_label: string; x: number; y: number; z: number; width: number; depth: number; height: number }[];
  cut_list: CutRow[];
  hardware: { name: string; count: number }[];
  elevation: { module: string; role: string; x: number; z: number; w: number; h: number; color: string; opacity: number }[];
  notes: string[];
}

export const TERRARIUM_SIDES: Record<TerrariumSideId, string> = {
  front: 'Davanti',
  back: 'Dietro',
  left: 'Sinistra',
  right: 'Destra',
  top: 'Sopra',
  bottom: 'Sotto'
};
export const TERRARIUM_MOUNTS: Record<TerrariumMount, string> = {
  ceiling: 'Soffitto',
  floor: 'Fondo',
  back: 'Parete dietro',
  left: 'Parete sinistra',
  right: 'Parete destra',
  shelf: 'Piano interno'
};

export function isTerrariumCommand(c: { kind?: string } | null | undefined): c is TerrariumCommand {
  return c?.kind === 'terrarium';
}
