// Percent loader logic for long CAD requests (pure: polled snapshots in,
// display state out). The backend registry is forma/cad/progress.py; requests
// carry X-Progress-Id / X-Progress-Span and GET /api/progress/{id} is polled.

export interface ProgressSnapshot {
  id: string;
  fraction: number;
  label: string;
  started_at: number;
  updated_at: number;
  elapsed: number;
  idle_seconds: number;
  done: boolean;
  error: string | null;
  cancelled?: boolean;
}

/** Extra options for a tracked request (api.mechanical / api.mesh). */
export interface TrackedCall {
  progressId?: string;
  /** part of the overall bar filled by this request, e.g. [0, 0.85] */
  span?: [number, number];
  signal?: AbortSignal;
}

export const POLL_MS = 700;
export const STALL_SECONDS = 45;
/** ETA only once the estimate is meaningful */
export const ETA_MIN_FRACTION = 0.05;
export const ETA_MIN_SECONDS = 3;

let counter = 0;
/** Client-side id for one job (unique enough per tab). */
export function newProgressId(prefix = 'job'): string {
  counter = (counter + 1) % 1e6;
  return `${prefix}-${Date.now().toString(36)}-${counter.toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Remaining seconds from a linear extrapolation, or null when not yet reliable. */
export function etaSeconds(fraction: number, elapsed: number): number | null {
  if (!Number.isFinite(fraction) || !Number.isFinite(elapsed)) return null;
  if (fraction < ETA_MIN_FRACTION || elapsed < ETA_MIN_SECONDS || fraction >= 1) return null;
  return Math.max(0, (elapsed * (1 - fraction)) / fraction);
}

/** "8 s", "1 min 05 s", "1 h 02 min". */
export function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;
  return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, '0')} min`;
}

export interface LoaderState {
  /** 0–100, integer */
  percent: number;
  /** false until the server knows the job (only elapsed is shown) */
  known: boolean;
  label: string;
  elapsed: number;
  eta: number | null;
  /** seconds without any progress update (server heartbeat) */
  idle: number;
  stalled: boolean;
}

/**
 * Display state from the last snapshot. `localElapsed` is the client's own
 * timer (used before the first snapshot and to keep ticking between polls);
 * `sinceSnapshot` is how long ago the snapshot was received, added to the
 * server idle time so a dead connection also counts as a stall.
 * `stallAfter` is moved forward by "Continua ad aspettare".
 */
export function loaderState(snap: ProgressSnapshot | null, localElapsed: number, sinceSnapshot = 0, stallAfter = STALL_SECONDS): LoaderState {
  if (!snap) {
    return { percent: 0, known: false, label: '', elapsed: localElapsed, eta: null, idle: localElapsed, stalled: localElapsed > stallAfter };
  }
  const fraction = Math.max(0, Math.min(1, snap.fraction));
  const elapsed = Math.max(snap.elapsed + sinceSnapshot, localElapsed);
  const idle = Math.max(0, snap.idle_seconds + sinceSnapshot);
  return {
    percent: Math.floor(fraction * 100),
    known: true,
    label: snap.label,
    elapsed,
    eta: etaSeconds(fraction, elapsed),
    idle,
    stalled: !snap.done && !snap.error && idle > stallAfter
  };
}

/** New stall threshold after "Continua ad aspettare": wait another full period from now. */
export function extendStall(currentIdle: number, period = STALL_SECONDS): number {
  return Math.max(period, currentIdle + period);
}

/** True for errors caused by our own abort / server-side cancel. */
export function isCancelError(e: unknown): boolean {
  if (!e || typeof e !== 'object') return false;
  const o = e as { name?: string; status?: number; body?: { cancelled?: boolean } };
  return o.name === 'AbortError' || (o.status === 409 && !!o.body?.cancelled);
}

/** One tracked job: shared progress id + abort signal for all its requests. */
export interface ProgressJob {
  id: string;
  signal: AbortSignal;
  /** options for the request filling `span` of the bar */
  call(span: [number, number]): TrackedCall;
  abort(): void;
}

export function startJob(prefix = 'job'): ProgressJob {
  const id = newProgressId(prefix);
  const ctrl = new AbortController();
  return {
    id,
    signal: ctrl.signal,
    call: (span) => ({ progressId: id, span, signal: ctrl.signal }),
    abort: () => ctrl.abort()
  };
}

/**
 * Spans for `n` generation requests followed by one meshing request:
 * generation shares 0–`split`, meshing gets `split`–1.
 */
export function jobSpans(n: number, split = 0.85): { generate: [number, number][]; mesh: [number, number] } {
  const k = Math.max(1, Math.floor(n));
  const step = split / k;
  const r = (v: number) => Math.round(v * 1e4) / 1e4;
  return { generate: Array.from({ length: k }, (_, i) => [r(i * step), r((i + 1) * step)] as [number, number]), mesh: [split, 1] };
}
