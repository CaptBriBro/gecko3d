// Live single-stone preview for the brick editors (pure helpers, no Svelte/HTTP).
// The 3D comes from the normal castle_brick command; variants are cached per
// index on the server, so variant k is previewed by asking k+1 variants and
// keeping only the last one (earlier ones come from the cache).
import type { CastleBrickCommand } from '../models/castle';

export const PREVIEW_DEBOUNCE_MS = 400;
export const MAX_PREVIEW_VARIANT = 23;

export function clampVariant(variant: number, available = MAX_PREVIEW_VARIANT + 1): number {
  const max = Math.max(0, Math.min(MAX_PREVIEW_VARIANT, Math.floor(available) - 1));
  return Number.isFinite(variant) ? Math.min(max, Math.max(0, Math.floor(variant))) : 0;
}

/** Command for previewing one variant, mounted (assembly), without scene fields. */
export function brickPreviewCommand(brick: CastleBrickCommand, variant = 0): CastleBrickCommand {
  const c: CastleBrickCommand = { ...brick, variants: clampVariant(variant) + 1, layout: 'assembly', options: { ...brick.options } };
  delete c.replace_group;
  return c;
}

/** Stable key: equal keys = same 3D (skips useless recomputations). */
export function brickPreviewKey(brick: CastleBrickCommand, variant = 0): string {
  return JSON.stringify(brickPreviewCommand(brick, variant));
}

/** Objects of variant `variant` (uses castle_variant, else the last stones). */
export function pickVariantObjects<T extends { castle_variant?: number }>(objects: T[], variant: number, perVariant = 0): T[] {
  const tagged = objects.filter((o) => typeof o.castle_variant === 'number');
  if (tagged.length) {
    const hit = tagged.filter((o) => o.castle_variant === variant);
    return hit.length ? hit : tagged.filter((o) => o.castle_variant === Math.max(...tagged.map((t) => t.castle_variant as number)));
  }
  const n = perVariant > 0 ? perVariant : Math.max(1, Math.floor(objects.length / (variant + 1)));
  return objects.slice(-n);
}

export interface Timers {
  set: (fn: () => void, ms: number) => unknown;
  clear: (handle: unknown) => void;
}

const realTimers: Timers = {
  set: (fn, ms) => setTimeout(fn, ms),
  clear: (h) => clearTimeout(h as ReturnType<typeof setTimeout>)
};

/** Trailing debounce: only the last scheduled call runs, `delay` ms after it. */
export function createDebouncer(delay = PREVIEW_DEBOUNCE_MS, timers: Timers = realTimers) {
  let handle: unknown = null;
  return {
    schedule(fn: () => void, ms = delay) {
      if (handle !== null) timers.clear(handle);
      handle = timers.set(() => {
        handle = null;
        fn();
      }, ms);
    },
    cancel() {
      if (handle !== null) timers.clear(handle);
      handle = null;
    },
    pending: () => handle !== null
  };
}

/**
 * Latest-wins job tracking: `begin()` returns a token and cancels the previous
 * job (callback receives the old job, e.g. to abort its request); `current(t)`
 * tells whether an answer still matters.
 */
export function createLatest<J>(onSupersede: (old: J) => void) {
  let token = 0;
  let job: J | null = null;
  return {
    begin(next: J): number {
      if (job !== null) onSupersede(job);
      job = next;
      return ++token;
    },
    current: (t: number) => t === token,
    finish(t: number) {
      if (t === token) job = null;
    },
    cancel() {
      if (job !== null) onSupersede(job);
      job = null;
      token++;
    },
    get job() {
      return job;
    }
  };
}

export type Pt = [number, number];

/** Instant 2D drawing data (mm): plan outline and side profile of the stone. */
export function brickSketch(brick: CastleBrickCommand): { plan: Pt[]; side: Pt[]; width: number; depth: number; height: number } {
  const m = brick.masonry.module;
  const c = brick.masonry.course;
  const L = Math.max(1, brick.length) * m;
  const D = Math.max(1, brick.depth) * m;
  const H = Math.max(1, brick.height) * c;
  let plan: Pt[] =
    brick.shape === 'custom' && brick.outline && brick.outline.length >= 3
      ? brick.outline.map((p) => [p[0], p[1]] as Pt)
      : [
          [0, 0],
          [L, 0],
          [L, D],
          [0, D]
        ];
  if (brick.shape !== 'custom' && brick.radius > 0) {
    // curved stone: outer arc of radius R spanning L, inner arc D closer
    const R = brick.radius;
    const half = Math.min(Math.PI / 2, L / 2 / R);
    const arc = (r: number, rev: boolean): Pt[] => {
      const pts: Pt[] = [];
      for (let i = 0; i <= 12; i++) {
        const a = -half + (2 * half * (rev ? 12 - i : i)) / 12;
        pts.push([r * Math.sin(a) + L / 2, R - r * Math.cos(a)]);
      }
      return pts;
    };
    plan = [...arc(R, false), ...arc(Math.max(1, R - D), true)];
  }
  const xs = plan.map((p) => p[0]);
  const ys = plan.map((p) => p[1]);
  const width = Math.max(...xs) - Math.min(...xs);
  const depth = Math.max(...ys) - Math.min(...ys);
  return {
    plan,
    side: [
      [0, 0],
      [width, 0],
      [width, H],
      [0, H]
    ],
    width,
    depth,
    height: H
  };
}
