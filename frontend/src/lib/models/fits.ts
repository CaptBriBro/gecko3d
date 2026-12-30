/**
 * Printing fits / tolerances shared by every kit (tracks, castle, decor, moat…).
 * Mirror of backend/forma/domain/fits.py: keep PRESETS / MATERIAL_MOD / NOZZLE_MOD / FIT_INFO
 * identical (tests/test_fits.py compares them).
 *
 * A fit is the clearance PER SIDE in mm between two printed parts that mate.
 */

export type FitKind = 'sliding' | 'press' | 'loose' | 'snap' | 'stacking' | 'seat';
export type FitPreset = 'stretto' | 'normale' | 'largo';
export type FitMaterial = 'PLA' | 'PETG' | 'ASA' | 'TPU';

export const FIT_KINDS: FitKind[] = ['sliding', 'press', 'loose', 'snap', 'stacking', 'seat'];

export interface Fits {
  preset: FitPreset;
  material: FitMaterial;
  nozzle: number;
  sliding?: number | null;
  press?: number | null;
  loose?: number | null;
  snap?: number | null;
  stacking?: number | null;
  seat?: number | null;
  gasket?: number | null;
}

export type ResolvedFits = Record<FitKind, number> & { gasket: number };

export interface FitInfo {
  label: string;
  short: string;
  help: string;
  range: [number, number];
}

export const FIT_INFO: Record<FitKind, FitInfo> = {
  sliding: {
    label: 'Incastro scorrevole',
    short: 'SC',
    range: [0, 1],
    help: 'Giunti a puzzle e a coda di rondine dei binari, code di rondine del castello, innesti di tunnel e tubi: si infilano a mano e restano allineati.'
  },
  press: {
    label: 'Incastro a pressione',
    short: 'PR',
    range: [-0.1, 0.6],
    help: 'Perni, spine, pioli e tasselli (anche spezzoni di filamento): entrano spingendo e restano fermi.'
  },
  loose: {
    label: 'Gioco rotante',
    short: 'RO',
    range: [0.05, 1.2],
    help: 'Assi nei fori, ruote sugli assi, cerniere, ponte levatoio, porte: devono girare liberi.'
  },
  snap: {
    label: 'Aggancio a scatto',
    short: 'CL',
    range: [0, 0.8],
    help: 'Ganci a sfera dei vagoni, clip, nervature a scatto: entrano con un clic e si staccano a mano.'
  },
  stacking: {
    label: 'Impilamento',
    short: 'IM',
    range: [0, 0.8],
    help: 'Tenoni e sedi dei sostegni, bottoncini/lingue/fori dei mattoni, pioli di centraggio delle sezioni.'
  },
  seat: {
    label: 'Sedi e alloggiamenti',
    short: 'SE',
    range: [0, 0.8],
    help: 'Sedi di LED, porte e innesti dei tubi, tasche dei magneti, pannelli e guarnizioni, cuscinetti.'
  }
};

export const GASKET_INFO = {
  label: 'Compressione guarnizioni',
  range: [5, 45] as [number, number],
  help: 'Quanto viene schiacciato un O-ring o una guarnizione nella sua gola (percentuale dello spessore).'
};

export const PRESETS: Record<FitPreset, ResolvedFits> = {
  stretto: { sliding: 0.15, press: 0.05, loose: 0.2, snap: 0.12, stacking: 0.12, seat: 0.12, gasket: 25 },
  normale: { sliding: 0.25, press: 0.1, loose: 0.3, snap: 0.2, stacking: 0.2, seat: 0.2, gasket: 25 },
  largo: { sliding: 0.35, press: 0.18, loose: 0.45, snap: 0.3, stacking: 0.3, seat: 0.3, gasket: 20 }
};

export const PRESET_INFO: Record<FitPreset, { label: string; help: string }> = {
  stretto: { label: 'Stretto', help: 'Stampante ben tarata: incastri precisi, poco gioco.' },
  normale: { label: 'Normale', help: 'Valori consigliati per la maggior parte delle stampanti.' },
  largo: { label: 'Largo', help: 'Prime stampe, PETG che fa fili, stampanti poco tarate.' }
};

export const MATERIAL_MOD: Record<FitMaterial, Partial<Record<FitKind, number>>> = {
  PLA: {},
  PETG: { sliding: 0.05, press: 0.05, loose: 0.05, snap: 0.05, stacking: 0.05, seat: 0.05 },
  ASA: { sliding: 0.05, press: 0.03, loose: 0.05, snap: 0.03, stacking: 0.05, seat: 0.05 },
  TPU: { sliding: 0.1, press: -0.05, loose: 0.1, snap: -0.05, stacking: 0.05, seat: 0 }
};

export const NOZZLE_MOD: Record<string, number> = { '0.4': 0, '0.6': 0.05 };
export const NOZZLES = [0.4, 0.6];
export const MATERIALS: FitMaterial[] = ['PLA', 'PETG', 'ASA', 'TPU'];

const round4 = (v: number) => Math.round(v * 10000) / 10000;

export function defaultFits(): Fits {
  return { preset: 'normale', material: 'PLA', nozzle: 0.4 };
}

function nozzleMod(n: number): number {
  let best = NOZZLES[0];
  for (const x of NOZZLES) if (Math.abs(x - n) < Math.abs(best - n)) best = x;
  return NOZZLE_MOD[best.toFixed(1)] ?? 0;
}

/** Preset + material + nozzle value of ``kind`` (no override), clamped to its range. */
export function baseFit(f: Fits, kind: FitKind): number {
  const [lo, hi] = FIT_INFO[kind].range;
  const v = PRESETS[f.preset][kind] + (MATERIAL_MOD[f.material][kind] ?? 0) + nozzleMod(f.nozzle);
  return round4(Math.min(hi, Math.max(lo, v)));
}

export function fitValue(f: Fits, kind: FitKind): number {
  const v = f[kind];
  return v === null || v === undefined ? baseFit(f, kind) : v;
}

export function gasketValue(f: Fits): number {
  return f.gasket ?? PRESETS[f.preset].gasket;
}

/** Every fit resolved like the backend ``Fits.resolved()``. */
export function resolveFits(f: Fits | null | undefined): ResolvedFits {
  const fits = f ?? defaultFits();
  const out = { gasket: gasketValue(fits) } as ResolvedFits;
  for (const k of FIT_KINDS) out[k] = fitValue(fits, k);
  return out;
}

/** True when some per-connector value overrides the preset. */
export function hasOverrides(f: Fits): boolean {
  return FIT_KINDS.some((k) => f[k] !== null && f[k] !== undefined) || (f.gasket !== null && f.gasket !== undefined);
}

/** Copy without per-connector overrides (keeps preset, material and nozzle). */
export function clearOverrides(f: Fits): Fits {
  return { preset: f.preset, material: f.material, nozzle: f.nozzle };
}

/** Set one fit; a value equal to the preset base removes the override. */
export function withFit(f: Fits, kind: FitKind, value: number): Fits {
  const v = round4(value);
  const next: Fits = { ...f };
  if (Math.abs(v - baseFit(f, kind)) < 1e-6) delete next[kind];
  else next[kind] = v;
  return next;
}

/** Equal fits (same preset, modifiers and resolved values). */
export function sameFits(a: Fits | null | undefined, b: Fits | null | undefined): boolean {
  if (!a || !b) return !a && !b;
  const ra = resolveFits(a);
  const rb = resolveFits(b);
  return a.preset === b.preset && a.material === b.material && a.nozzle === b.nozzle &&
    FIT_KINDS.every((k) => Math.abs(ra[k] - rb[k]) < 1e-6) && Math.abs(ra.gasket - rb.gasket) < 1e-6;
}

/** The fits a command will use: its own, else the project default, else Normale. */
export function effectiveFits(own: Fits | null | undefined, projectDefault: Fits | null | undefined): Fits {
  return structuredCloneSafe(own ?? projectDefault ?? defaultFits());
}

function structuredCloneSafe(f: Fits): Fits {
  return JSON.parse(JSON.stringify(f)) as Fits;
}

/** mm with 2 decimals, Italian comma. */
export function formatFit(v: number): string {
  return `${v.toFixed(2).replace('.', ',')} mm`;
}

/** Clearances printed on the coupon around the current value (same rule as the backend). */
export function couponValues(f: Fits, kind: FitKind, steps = [-0.1, -0.05, 0, 0.05, 0.1]): number[] {
  const [lo, hi] = FIT_INFO[kind].range;
  const base = fitValue(f, kind);
  return steps.map((d) => Math.round(Math.min(hi, Math.max(lo, base + d)) * 1000) / 1000);
}

export type CouponKit = 'general' | 'track' | 'castle';

export interface FitCouponCommand {
  kind: 'fit_coupon';
  kit: CouponKit;
  family: string;
  connectors?: FitKind[] | null;
  steps: number[];
  fits: Fits | null;
  bed: number;
  layout: 'print' | 'assembly';
  replace_group?: string | null;
}

export function couponCommand(kit: CouponKit, fits: Fits | null, family = 'train'): FitCouponCommand {
  return { kind: 'fit_coupon', kit, family, connectors: null, steps: [-0.1, -0.05, 0, 0.05, 0.1], fits, bed: 180, layout: 'print' };
}
