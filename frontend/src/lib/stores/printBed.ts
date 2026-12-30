// The user's printer volume («Piano di stampa»), remembered in localStorage as a
// personal default: the printer belongs to the user, not to one project.
import { writable } from 'svelte/store';
import { defaultPrintBed, sanitizePrintBed, type PrintBed } from '$lib/models/printBed';

const KEY = 'forma:print-bed:v1';

function read(): PrintBed {
  try {
    if (typeof localStorage === 'undefined') return defaultPrintBed();
    const raw = localStorage.getItem(KEY);
    return raw ? sanitizePrintBed(JSON.parse(raw)) : defaultPrintBed();
  } catch {
    return defaultPrintBed();
  }
}

export const printBedDefault = writable<PrintBed>(read());

/** Save the settings as the user's default printer volume. */
export function savePrintBedDefault(pb: PrintBed) {
  const v = sanitizePrintBed(pb);
  printBedDefault.set(v);
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(KEY, JSON.stringify(v));
  } catch {
    // storage unavailable: keep in memory only
  }
}
