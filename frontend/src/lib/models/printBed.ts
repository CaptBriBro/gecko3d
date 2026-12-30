// Print volume («Piano di stampa») of the user's printer, sent to the castle
// generator as options.fit_bed / options.bed. Same rules as the backend
// parse_bed: a cube edge or «XxYxZ», every side 50–2000 mm, default 220×220×250.

export type BedDims = [number, number, number];

export interface PrintBed {
  /** split the parts that do not fit the volume (options.fit_bed) */
  fit: boolean;
  /** volume as «XxYxZ» in mm (options.bed) */
  bed: string;
}

export const DEFAULT_BED = '220x220x250';
export const BED_MIN = 50;
export const BED_MAX = 2000;

export interface BedPreset {
  id: string;
  label: string;
  hint: string;
}

export const BED_PRESETS: BedPreset[] = [
  { id: '180x180x180', label: '180 × 180 × 180', hint: 'Stampanti compatte (es. Bambu A1 mini, Prusa Mini)' },
  { id: '220x220x250', label: '220 × 220 × 250', hint: 'Il più comune (es. Ender 3, Prusa MK3/MK4) · predefinito' },
  { id: '256x256x256', label: '256 × 256 × 256', hint: 'Es. Bambu X1, P1S, A1' },
  { id: '350x350x350', label: '350 × 350 × 350', hint: 'Stampanti grandi (es. Voron 350)' }
];

export function defaultPrintBed(): PrintBed {
  return { fit: false, bed: DEFAULT_BED };
}

/** «220x220x250», «220×220×250», «256» (cube) → dims, or null when not valid. */
export function parseBed(value: string | number | null | undefined): BedDims | null {
  if (value === null || value === undefined || value === '') return null;
  const parts = typeof value === 'number' ? [value] : String(value).toLowerCase().replace(/[×*]/g, 'x').split('x').map((t) => t.trim());
  const nums = parts.map((t) => (typeof t === 'number' ? t : t === '' ? NaN : Number(t)));
  const dims = nums.length === 1 ? [nums[0], nums[0], nums[0]] : nums;
  if (dims.length !== 3 || dims.some((d) => !Number.isFinite(d) || d < BED_MIN || d > BED_MAX)) return null;
  return [dims[0], dims[1], dims[2]];
}

const fmt = (n: number) => String(Math.round(n * 10) / 10);

/** dims → «XxYxZ» (the backend format). */
export function formatBed(d: BedDims): string {
  return d.map(fmt).join('x');
}

/** «220x220x250» → «220 × 220 × 250 mm». */
export function bedLabel(value: string): string {
  const d = parseBed(value);
  return d ? `${d.map(fmt).join(' × ')} mm` : `${value.replace(/x/g, ' × ')} mm (non valido)`;
}

/** Italian error for an invalid volume, '' when fine. */
export function bedError(value: string): string {
  return parseBed(value) ? '' : `Ogni lato del piano di stampa va da ${BED_MIN} a ${BED_MAX} mm.`;
}

/** Id of the matching preset, or 'custom'. */
export function bedPresetId(value: string): string {
  const d = parseBed(value);
  if (!d) return 'custom';
  const f = formatBed(d);
  return BED_PRESETS.find((p) => p.id === f)?.id ?? 'custom';
}

/** Normalised, always valid settings (bad volume → default). */
export function sanitizePrintBed(v: unknown): PrintBed {
  const o = (v && typeof v === 'object' ? v : {}) as Partial<PrintBed>;
  const d = parseBed(typeof o.bed === 'string' || typeof o.bed === 'number' ? o.bed : null);
  return { fit: o.fit === true, bed: d ? formatBed(d) : DEFAULT_BED };
}

/**
 * Castle options with the print volume: fit_bed is always explicit (so the
 * habitat castle can also be kept in big pieces), bed only when valid.
 */
export function withPrintBed<T extends Record<string, unknown>>(options: T | null | undefined, pb: PrintBed): T & { fit_bed: boolean; bed?: string } {
  const out = { ...(options ?? {}) } as Record<string, unknown>;
  out.fit_bed = pb.fit;
  const d = parseBed(pb.bed);
  if (d) out.bed = formatBed(d);
  else delete out.bed;
  return out as T & { fit_bed: boolean; bed?: string };
}

/** Print settings already stored in a command's options (reopened group), or null. */
export function printBedFromOptions(options: Record<string, unknown> | null | undefined): PrintBed | null {
  if (!options || !('fit_bed' in options || 'bed' in options)) return null;
  const f = options.fit_bed;
  const fit = typeof f === 'boolean' ? f : ['1', 'true', 'si', 'sì', 'yes'].includes(String(f).toLowerCase());
  const b = options.bed;
  const d = parseBed(typeof b === 'string' || typeof b === 'number' ? b : null);
  return { fit, bed: d ? formatBed(d) : DEFAULT_BED };
}

/** Notes of the generator about the print volume (split pieces, parts too big). */
export function isBedNote(note: string): boolean {
  return /piano di stampa|piatto|tessere|tratti|chiavi a farfalla|spine|perni di centraggio|fit_bed/i.test(note);
}

/** Split the generator notes into print-volume notes and the others (order kept). */
export function splitBedNotes(notes: string[]): { bed: string[]; other: string[] } {
  const bed: string[] = [];
  const other: string[] = [];
  for (const n of notes) (isBedNote(n) ? bed : other).push(n);
  return { bed, other };
}

/**
 * Settings actually sent: some castles split by default (the habitat castle is
 * 1200 mm long) until the user ticks or unticks the box (`touched`).
 */
export function effectivePrintBed(pb: PrintBed, touched: boolean, autoOn: boolean): PrintBed {
  return touched || !autoOn ? pb : { ...pb, fit: true };
}

/** Structures the generator never splits (moat, decor, habitat modules). */
export function bedSplitApplies(structureId: string): boolean {
  return !/^(moat_|decor_|habitat_)/.test(structureId);
}

// ---------------------------------------------------------------- tracks
// Track commands take one field `bed` (string | null): a volume splits the
// oversized pieces into segments with pins, null keeps them whole.

/** `bed` of a track command: the volume when the box is ticked and valid, else null. */
export function trackBed(pb: PrintBed): string | null {
  const d = pb.fit ? parseBed(pb.bed) : null;
  return d ? formatBed(d) : null;
}

/** Print settings of a reopened track command; the box follows its `bed`. */
export function printBedFromTrack(bed: string | null | undefined, fallback: PrintBed): PrintBed {
  const d = parseBed(bed ?? null);
  return d ? { fit: true, bed: formatBed(d) } : { ...fallback, fit: false };
}

/** Families that already cut their modules to the bed with their own option (aquatic channel). */
export function trackFamilySplitsItself(family: string): boolean {
  return family === 'aquatic';
}

/**
 * Parts with role 'reference' (e.g. pieces of filament used as pins) are cut from
 * the spool, not printed: flag them so the scene does not export them as STL.
 */
export function markSpoolReferences<T extends { mechanical_role?: string; manufacturing_reference?: boolean }>(objects: T[]): T[] {
  return objects.map((o) => (o.mechanical_role === 'reference' && !o.manufacturing_reference ? { ...o, manufacturing_reference: true } : o));
}

/** Texts of the «Piano di stampa» panel for tracks. */
export const TRACK_BED_TEXT = {
  checkLabel: 'Dividi i pezzi troppo grandi',
  onHint: 'I pezzi che non entrano nel piano vengono tagliati in tratti lungo il binario, con spine di allineamento: incolla le facce di taglio, il piano di corsa resta continuo.',
  offHint: 'I pezzi restano interi: una nota ti avvisa se qualcuno supera un piatto da 256 mm.'
};
