import type { CatalogPart, RealPart, RobotCatalog, RobotCommand, RobotModel } from '../models/robot';

/** One slider of the panel: where the value lives in the command. */
export interface RobotField { group: 'arm' | 'turntable' | 'walker' | 'drone'; key: string; index?: number; label: string; min: number; max: number; step?: number; unit?: string; zero?: string; hint?: string }

const f = (group: RobotField['group'], key: string, label: string, min: number, max: number, more: Partial<RobotField> = {}): RobotField => ({ group, key, label, min, max, unit: 'mm', ...more });
const pose = (group: 'arm' | 'walker', labels: string[], from: number[] = []): RobotField[] => labels.map((label, index) => ({ group, key: 'pose', index, label, min: from[index] ?? -90, max: 90, unit: '°' }));

export const ROBOT_FIELDS: Record<RobotModel, { shape: RobotField[]; pose: RobotField[] }> = {
  arm: {
    shape: [f('arm', 'upper', 'Braccio', 0, 300), f('arm', 'forearm', 'Avambraccio', 0, 300), f('arm', 'hand', 'Mano', 0, 200), f('arm', 'finger', 'Dita', 20, 200), f('arm', 'payload', 'Peso da sollevare', 0, 1000, { unit: 'g', step: 5, hint: 'Serve solo al controllo della forza' })],
    pose: pose('arm', ['Base', 'Spalla', 'Gomito', 'Polso', 'Pinza'], [-90, -90, -90, -90, 0])
  },
  turntable: {
    shape: [f('turntable', 'diameter', 'Diametro', 0, 300, { zero: 'il minimo' }), f('turntable', 'ball', 'Sfere', 3, 12, { step: 0.5 }), f('turntable', 'thickness', 'Spessore disco', 4, 20, { step: 0.5 }), f('turntable', 'holes', 'Fori M3 sul disco', 0, 12, { unit: '' })],
    pose: [f('turntable', 'angle', 'Rotazione', -180, 180, { unit: '°' })]
  },
  walker: {
    shape: [f('walker', 'femur', 'Femore', 0, 200), f('walker', 'tibia', 'Tibia', 30, 300), f('walker', 'swing', 'Oscillazione per lato', 5, 45, { unit: '°', hint: 'Più è ampia, più il corpo si allarga per non far toccare le zampe' })],
    pose: pose('walker', ['Anca', 'Femore', 'Ginocchio'])
  },
  drone: {
    shape: [f('drone', 'propeller', 'Elica', 0, 400, { zero: 'usuale per il motore' }), f('drone', 'arm_thickness', 'Spessore bracci', 0, 15, { step: 0.5, zero: 'automatico' }), f('drone', 'stack_height', 'Spazio per le schede', 8, 60), f('drone', 'legs', 'Piedini', 0, 80)],
    pose: []
  }
};

export const readField = (c: RobotCommand, d: RobotField): number => {
  const v = (c[d.group] as unknown as Record<string, number | number[]>)[d.key];
  return Array.isArray(v) ? v[d.index ?? 0] : v;
};
export function writeField(c: RobotCommand, d: RobotField, value: number): Partial<RobotCommand> {
  const group = { ...(c[d.group] as unknown as Record<string, unknown>) };
  group[d.key] = d.index === undefined ? value : (group[d.key] as number[]).map((x, i) => (i === d.index ? value : x));
  return { [d.group]: group } as Partial<RobotCommand>;
}

/** The part chosen for a slot, or the default one. */
export const partOf = (cat: RobotCatalog, c: RobotCommand, slot: string): RealPart => c.parts[slot] ?? { model: cat.slots[c.model].find((s) => s.id === slot)?.default ?? '', measures: {} };
export const findPart = (cat: RobotCatalog, id: string): CatalogPart | undefined => cat.parts.find((p) => p.id === id);

/** A measure typed by the user; back to the value of the catalogue it is forgotten. */
export function withMeasure(cat: RobotCatalog, part: RealPart, key: string, value: number): RealPart {
  const measures = { ...part.measures };
  if (!Number.isFinite(value) || value === findPart(cat, part.model)?.measures[key]) delete measures[key];
  else measures[key] = value;
  return { model: part.model, measures };
}
export const firstPreset = (cat: RobotCatalog, model: RobotModel): RobotCommand => (cat.presets.find((p) => p.settings.model === model) ?? cat.presets[0]).settings;
