// Commands of a robot with legs: which ones it has, how they reach the program on the ESP32, what is wrong in the table.
// The program is written by backend/forma/firmware/commands.py.
import type { RobotCommand, RobotControls } from '../models/firmware';
import type { Project } from '../models/project';

/** How a command travels to the program: typed in the terminal, asked to its Wi-Fi page, with a push button. */
export type Way = 'serial' | 'wifi' | 'button';
export const WAYS: Record<Way, string> = { serial: 'Terminale', wifi: 'Wi-Fi', button: 'Pulsanti' };
export const MOVES = new Set(['avanti', 'indietro', 'sinistra', 'destra']);
export const ARROWS: Record<string, string> = { ArrowUp: 'avanti', ArrowDown: 'indietro', ArrowLeft: 'sinistra', ArrowRight: 'destra', ' ': 'fermo' };
const SIGNS: Record<string, string> = { avanti: '▲', indietro: '▼', sinistra: '⟲', destra: '⟳', fermo: '■', veloce: '+', lento: '−' };
export const sign = (c: RobotCommand) => SIGNS[c.action] ?? '';

/** The robot with legs that the program moves. */
export function commandedRobot(project: Project): string | null {
  const driven = new Set(Object.values(project.firmware?.devices ?? {}).flatMap((b) => (b.drives ? [b.drives.group] : [])));
  const groups = [...new Set(project.cad_objects.flatMap((o) =>
    o.robot_rig && o.mechanical_group && driven.has(o.mechanical_group) && (o.mechanical_recipe as { model?: string } | undefined)?.model === 'walker' ? [o.mechanical_group] : []))];
  const chosen = project.firmware?.controls?.group;
  return groups.find((g) => g === chosen) ?? groups.at(-1) ?? null;
}
/** Does the open program read the commands? Comments do not count. */
export function readsCommands(project: Project): boolean {
  return (project.firmware?.files ?? []).some((f) => {
    if (!f.name.endsWith('.ino')) return false;
    const code = f.content.replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
    return /\bleggiComandi\s*\(/.test(code) && /#include\s*"comandi\.h"/.test(code);
  });
}
/** Ways that really reach the program, the most immediate first. */
export function waysOf(controls: RobotControls): Way[] {
  return [...(controls.serial && controls.commands.some((c) => c.word) ? ['serial' as const] : []), ...(controls.wifi !== 'off' ? ['wifi' as const] : []), ...(controls.commands.some((c) => c.button) ? ['button' as const] : [])];
}
export const reaches = (c: RobotCommand, way: Way) => (way === 'serial' ? !!c.word : way === 'button' ? !!c.button : true);
/** The command of a key: an arrow, or a word made of that single letter. */
export function commandOfKey(controls: RobotControls, key: string): RobotCommand | null {
  return controls.commands.find((c) => c.action === ARROWS[key]) ?? controls.commands.find((c) => c.word.length === 1 && c.word.toLowerCase() === key.toLowerCase()) ?? null;
}
/** Name of the function for a new command: letters and numbers only, never one already used. */
export function actionName(label: string, taken: string[]): string {
  const base = (label.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^[_0-9]+|_+$/g, '') || 'comando').slice(0, 20);
  let name = base;
  for (let n = 2; taken.includes(name); n++) name = `${base}_${n}`;
  return name;
}
/** What must be corrected before the program can be written, '' when all is fine. */
export function controlsProblem(c: RobotControls): string {
  const words = new Map<string, string>(), buttons = new Map<string, string>();
  for (const k of c.commands) {
    if (!k.label.trim()) return 'Dai un nome a ogni comando.';
    if (/[<>&"\\]/.test(k.label)) return `«${k.label}»: il nome non può contenere < > & " \\`;
    if (k.word && !/^[!#-;=?-[\]-~]{1,20}$/.test(k.word)) return `«${k.label}»: per il terminale usa una parola sola, senza spazi né lettere accentate.`;
    const w = k.word.toLowerCase();
    if (w && words.has(w)) return `«${words.get(w)}» e «${k.label}» hanno la stessa parola: cambiane una.`;
    if (w) words.set(w, k.label);
    if (k.button && k.button !== 'new') {
      if (buttons.has(k.button)) return `«${buttons.get(k.button)}» e «${k.label}» usano lo stesso pulsante.`;
      buttons.set(k.button, k.label);
    }
  }
  return waysOf(c).length ? '' : 'Così nessun comando arriva al robot: accendi il terminale o il Wi-Fi, oppure metti un pulsante.';
}
