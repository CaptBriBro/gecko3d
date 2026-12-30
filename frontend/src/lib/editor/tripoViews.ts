/** Helper puri per il pannello Tripo: viste, riepilogo delle opzioni, errori di host, avanzamento. */
import type {TripoPlan, TripoTask, TripoView} from '../models/tripo';

export const VIEW_ORDER: TripoView[] = ['front', 'left', 'back', 'right'];
export const VIEW_LABELS: Record<TripoView, string> = {front: 'Fronte', left: 'Sinistra', back: 'Retro', right: 'Destra'};
export const MAX_PHOTO_BYTES = 20 * 1024 * 1024 - 1;
const IMAGE_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp']);

export type ViewFiles = Partial<Record<TripoView, {name: string; size: number; type: string}>>;

/** Messaggio da mostrare se le foto scelte non bastano, altrimenti null. */
export function viewsProblem(views: ViewFiles): string | null {
  const chosen = VIEW_ORDER.filter((v) => views[v]);
  if (!chosen.length) return 'Aggiungi almeno la foto frontale.';
  if (!views.front) return 'La foto frontale è obbligatoria: le altre viste sono facoltative.';
  for (const v of chosen) {
    const f = views[v]!;
    if (!IMAGE_TYPES.has(f.type)) return `${VIEW_LABELS[v]}: usa una foto PNG, JPEG o WebP.`;
    if (f.size > MAX_PHOTO_BYTES) return `${VIEW_LABELS[v]}: la foto supera 20 MB.`;
  }
  return null;
}

export function generationMode(views: ViewFiles): 'una foto' | 'più viste' | null {
  const n = VIEW_ORDER.filter((v) => views[v]).length;
  return n === 0 ? null : n === 1 ? 'una foto' : 'più viste';
}

const OPTION_LABELS: Record<string, string> = {
  model: 'Versione modello', model_version: 'Versione modello', texture: 'Texture', pbr: 'Materiali PBR',
  texture_quality: 'Qualità texture', geometry_quality: 'Qualità geometria', face_limit: 'Limite facce', quad: 'Quad (FBX)',
  orientation: 'Orientamento', format: 'Formato'
};
const SETTING_LABELS: Record<string, string> = {
  versione_modello: 'versione modello', texture: 'texture', pbr: 'materiali PBR', qualita_texture: 'qualità texture',
  qualita_geometria: 'qualità geometria', limite_facce: 'limite facce', quad: 'quad', orientamento: 'orientamento'
};

function show(v: unknown): string {
  if (typeof v === 'boolean') return v ? 'sì' : 'no';
  return String(v);
}

/** Righe leggibili del piano: solo le opzioni che verranno davvero inviate (niente id interni). */
export function planLines(plan: TripoPlan): string[] {
  const lines = Object.entries(plan.opzioni)
    .filter(([k]) => k in OPTION_LABELS)
    .map(([k, v]) => `${OPTION_LABELS[k]}: ${show(v)}`);
  if (plan.viste.length) lines.unshift(`Foto: ${plan.viste.map((v) => VIEW_LABELS[v]).join(', ')}`);
  return lines;
}

export function ignoredText(plan: TripoPlan): string {
  return plan.ignorate.length ? 'Non previste dal server collegato, quindi non inviate: ' + plan.ignorate.map((k) => SETTING_LABELS[k] ?? k).join(', ') + '.' : '';
}

/** Host di storage da approvare se l'errore viene dalla guardia degli host (HTTP 409 code=host_storage). */
export function storageHostFromError(e: unknown): string | null {
  const body = (e as {body?: {code?: string; host?: unknown}})?.body;
  return body?.code === 'host_storage' && typeof body.host === 'string' ? body.host : null;
}

export function taskLabel(t: TripoTask): string {
  if (t.pronto) return 'Pronto';
  if (t.in_attesa) return t.avanzamento != null ? `In lavorazione ${Math.round(t.avanzamento)}%` : 'In coda';
  if (t.stato === 'failed' || t.stato === 'cancelled') return t.errore ? `Non riuscito: ${t.errore}` : 'Non riuscito';
  if (t.stato === 'success') return 'Completato (file non più disponibili?)';
  return 'Stato sconosciuto';
}

export function isFinished(t: TripoTask): boolean {
  return !t.in_attesa;
}
