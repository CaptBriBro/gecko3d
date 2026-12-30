export type RobotModel = 'arm' | 'turntable' | 'walker' | 'drone';
export interface RealPart { model: string; measures: Record<string, number> }
export interface RobotCommand {
  kind: 'robot';
  replace_group?: string | null;
  model: RobotModel;
  parts: Record<string, RealPart>;
  boards: RealPart[] | null;
  arm: { upper: number; forearm: number; hand: number; finger: number; payload: number; pose: number[] };
  turntable: { diameter: number; ball: number; thickness: number; holes: number; angle: number };
  walker: { legs: 4 | 6 | 8; joints: 2 | 3; femur: number; tibia: number; swing: number; pose: number[] };
  drone: { motors: 4 | 6; propeller: number; arm_thickness: number; stack_height: number; legs: number; split_arms: 'auto' | 'yes' | 'no' };
  clearance: number;
  hole_extra: number;
  wall: number;
  bed: number;
  split: boolean;
  show_bought: boolean;
  layout: 'assembly' | 'print' | 'coupon';
}
export interface CatalogPart { id: string; kind: string; label: string; hint: string; measures: Record<string, number>; nominal: string[]; sources: string[] }
export interface RobotSlot { id: string; label: string; kinds: string[]; default: string }
export interface RobotCatalog {
  parts: CatalogPart[];
  fields: Record<string, string>;
  slots: Record<RobotModel, RobotSlot[]>;
  boards: Record<RobotModel, string[]>;
  presets: { id: string; label: string; hint: string; settings: RobotCommand }[];
}
export interface RobotPlan {
  size: { width: number; depth: number; height: number };
  weight: number;
  printed_weight: number;
  part_count: number;
  printed: { name: string; role: string; grams: number; size: number[] }[];
  buy: { name: string; count: number }[];
  checks: { label: string; value: number; limit: number; unit: string; ok: boolean; hint: string }[];
  notes: string[];
  steps: string[];
}
export const isRobotCommand = (c: { kind?: string } | null | undefined): c is RobotCommand => c?.kind === 'robot';
