// The brick currently designed in the castle brick editor ("Disegna mattone"),
// shared with quick build / structures ("Usa il mio mattone"). Kept for the
// session and in localStorage so a reload does not lose the design.
import { writable } from 'svelte/store';
import type { CastleBrickCommand } from '$lib/models/castle';

const KEY = 'forma:castle-brick:v1';

function read(): CastleBrickCommand | null {
  try {
    if (typeof localStorage === 'undefined') return null;
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const v = JSON.parse(raw) as CastleBrickCommand;
    return v && v.kind === 'castle_brick' ? v : null;
  } catch {
    return null;
  }
}

export const designedBrick = writable<CastleBrickCommand | null>(read());

designedBrick.subscribe((v) => {
  try {
    if (typeof localStorage === 'undefined') return;
    if (v) localStorage.setItem(KEY, JSON.stringify(v));
    else localStorage.removeItem(KEY);
  } catch {
    // storage unavailable: keep in memory only
  }
});

/** Copy of a brick suitable to embed in a structure / quick build (no scene fields). */
export function brickForEmbedding(b: CastleBrickCommand): CastleBrickCommand {
  const c = structuredClone(b);
  delete c.replace_group;
  c.layout = 'print';
  c.variants = Math.max(1, c.variants);
  return c;
}
