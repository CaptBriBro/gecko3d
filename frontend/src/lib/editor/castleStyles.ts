// Castle styles on the client: catalogue normalisation and «Cambia stile».
// Same rules as backend cad/castle/styles.py (restyle_payload / resolve_style):
//  - a style changes the LOOK only (masonry look, roofs of towers, crenels, arches,
//    windows, slits, flags, brick modifier preset, colours), never plan, sizes,
//    positions, fits/clearances, outline, variants or interlock;
//  - look values still equal to the previous style (or all of them when the group had
//    no style) take the new style; values the user changed are kept;
//  - brick modifier stacks follow the style when they come from a preset, user-tuned
//    stacks are kept unless the user asks to replace them, locked stacks never change.
import type { CastleStyle, StoneModifierPreset } from '$lib/models/castle';

export const MASONRY_STYLE_KEYS = ['style', 'joint', 'joint_depth', 'bevel', 'roughness', 'size_variation', 'inserts', 'insert_kind', 'two_tone', 'plaster', 'plaster_depth'] as const;
export const STYLE_OPTION_KEYS = ['arch', 'window', 'merlon_style', 'roof_slope', 'slit', 'flag', 'arch_trim', 'roof_cover'] as const;
const NO_STYLE_PREFIX = ['decor_', 'habitat_', 'moat_'];
const NO_MASONRY_PREFIX = ['decor_', 'habitat_'];

type Json = Record<string, unknown>;
type ModLike = { kind?: unknown; amount?: unknown; count?: unknown };

const isObj = (v: unknown): v is Json => !!v && typeof v === 'object' && !Array.isArray(v);
const str = (v: unknown, d = ''): string => (typeof v === 'string' ? v : d);
const num = (v: unknown, d: number): number => (typeof v === 'number' && Number.isFinite(v) ? v : d);

/** Catalogue `styles` -> typed list (unknown or broken entries dropped). */
export function normalizeCastleStyles(raw: unknown): CastleStyle[] {
  if (!Array.isArray(raw)) return [];
  const out: CastleStyle[] = [];
  for (const r of raw) {
    if (!isObj(r) || typeof r.id !== 'string' || !r.id) continue;
    const colors = isObj(r.colors) ? r.colors : {};
    const c = (k: string, d: string) => str(colors[k], d);
    out.push({
      id: r.id,
      label: str(r.label, r.id),
      description: str(r.description),
      masonry: isObj(r.masonry) ? (r.masonry as CastleStyle['masonry']) : {},
      modifier_preset: str(r.modifier_preset, 'fiabesco'),
      roof: r.roof === 'flat' ? 'flat' : 'peaked',
      roof_slope: num(r.roof_slope, 58),
      crenellation: r.crenellation === 'ghibellina' ? 'ghibellina' : 'guelfa',
      arch: r.arch === 'pointed' ? 'pointed' : 'round',
      window: str(r.window, 'arch'),
      slit: str(r.slit, 'cross'),
      decor: r.decor === 'none' || r.decor === 'flags' ? r.decor : 'banners',
      colors: {
        stone: c('stone', '#d9c3a0'),
        stone_dark: c('stone_dark', '#b5a07c'),
        roof: c('roof', '#a8412e'),
        wood: c('wood', '#8a5a2e'),
        cloth: c('cloth', '#8e1f22'),
        metal: c('metal', '#3d3a38'),
        brick: c('brick', '#a9573c'),
        plaster: c('plaster', '#e6dccb'),
        mortar: c('mortar', '#a69c8a')
      },
      options: isObj(r.options) ? (r.options as CastleStyle['options']) : {},
      roofs: isObj(r.roofs) ? (r.roofs as CastleStyle['roofs']) : {},
      preview: Array.isArray(r.preview) ? r.preview.filter((x): x is string => typeof x === 'string') : []
    });
  }
  return out;
}

function fmt(x: number): string {
  return String(Math.round(x * 1000) / 1000);
}

/** Signature of a modifier stack, identical to styles.modifier_signature in Python. */
export function modifierSignature(mods: ModLike[]): string {
  return mods.map((m) => `${str(m.kind)}:${fmt(num(m.amount, 0.6))}:${Math.trunc(num(m.count, 3))}`).join('|');
}

export function modifiersLocked(brick: Json): boolean {
  const v = isObj(brick.options) ? brick.options.lock_modifiers : undefined;
  return v === true || ['1', 'true', 'yes'].includes(String(v ?? '').toLowerCase());
}

/** True when the brick's modifier stack is a style/preset stack (safe to replace on restyle). */
export function modifiersArePreset(brick: Json, presets: StoneModifierPreset[] = []): boolean {
  const mods = brick.modifiers;
  if (mods == null) return true;
  if (!Array.isArray(mods)) return false;
  const sig = modifierSignature(mods as ModLike[]);
  const opts = isObj(brick.options) ? brick.options : {};
  if (typeof opts.modifier_sig === 'string' && opts.modifier_sig === sig) return true;
  return presets.some((p) => modifierSignature(p.modifiers) === sig);
}

/** Every designed brick of a castle command (the brick itself, structure/quick/items bricks). */
export function castleBricksOf(cmd: unknown): Json[] {
  if (!isObj(cmd)) return [];
  if (cmd.kind === 'castle_brick') return [cmd];
  const out: Json[] = [];
  if (isObj(cmd.brick)) out.push(cmd.brick);
  if (isObj(cmd.quick) && isObj(cmd.quick.brick)) out.push(cmd.quick.brick);
  if (Array.isArray(cmd.items))
    for (const it of cmd.items) if (isObj(it) && isObj(it.structure) && isObj(it.structure.brick)) out.push(it.structure.brick);
  return out;
}

/** Bricks whose user-tuned modifiers a restyle would keep (the UI asks before replacing them). */
export function tunedBricks(cmd: unknown, presets: StoneModifierPreset[] = []): number {
  return castleBricksOf(cmd).filter((b) => !modifiersLocked(b) && !modifiersArePreset(b, presets)).length;
}

export interface RestyleOptions {
  /** also replace user-tuned modifier stacks («sostituisci anche gli effetti») */
  replaceModifiers?: boolean;
  /** 'drop': remove look values so the backend fills them (recipe for replace_group);
   *  'fill': write the new style values (drafts shown in the builder panels) */
  mode?: 'drop' | 'fill';
}

/**
 * Castle command (or recipe JSON) restyled with `style`; `prev` = style of the group
 * (looked up from `cmd.style` by the caller), null when it had none. Returns a copy.
 */
export function restyleCommand<T>(cmd: T, style: CastleStyle, prev: CastleStyle | null | undefined, opts: RestyleOptions = {}): T {
  const out = structuredClone(cmd) as unknown as Json;
  const fill = opts.mode === 'fill';
  const same = (v: unknown, ref: unknown) => !prev || v === undefined || v === ref;

  const masonry = (d: Json) => {
    if (!isObj(d.masonry)) {
      if (fill) d.masonry = {};
      else return;
    }
    const m = d.masonry as Json;
    for (const k of MASONRY_STYLE_KEYS) {
      if (!(k in m) && !fill) continue;
      if (!same(m[k], prev?.masonry[k])) continue;
      if (fill && style.masonry[k] !== undefined) m[k] = style.masonry[k];
      else if (!fill || k in m) delete m[k];
    }
  };

  const brick = (b: unknown) => {
    if (!isObj(b)) return;
    masonry(b);
    delete b.style;
    if (modifiersLocked(b)) return;
    if (modifiersArePreset(b) || opts.replaceModifiers) {
      b.modifiers = null;
      const o = isObj(b.options) ? b.options : (b.options = {});
      delete (o as Json).modifier_preset;
      delete (o as Json).modifier_sig;
    }
  };

  const structure = (st: Json, nested: boolean) => {
    const sid = str(st.structure);
    if (!NO_MASONRY_PREFIX.some((p) => sid.startsWith(p))) masonry(st);
    if (!NO_STYLE_PREFIX.some((p) => sid.startsWith(p))) {
      if (sid in style.roofs && same(st.roof, prev?.roofs[sid])) {
        if (fill) st.roof = style.roofs[sid];
        else delete st.roof;
      }
      const o = isObj(st.options) ? st.options : (st.options = {});
      for (const k of STYLE_OPTION_KEYS) {
        if (!(k in o) && !fill) continue;
        if (!same((o as Json)[k], prev?.options[k])) continue;
        if (fill && style.options[k] !== undefined) (o as Json)[k] = style.options[k];
        else delete (o as Json)[k];
      }
    }
    brick(st.brick);
    if (nested) delete st.style;
  };

  if (out.kind === 'castle_brick') {
    brick(out);
  } else if (out.kind === 'castle_structure') {
    structure(out, false);
  } else {
    masonry(out);
    if (Array.isArray(out.items)) for (const it of out.items) if (isObj(it) && isObj(it.structure)) structure(it.structure, true);
    if (isObj(out.quick)) brick(out.quick.brick);
  }
  out.style = style.id;
  return out as unknown as T;
}

/** Shared masonry of the builder with the style's look (values the user changed are kept). */
export function styledMasonry<M extends object>(masonry: M, style: CastleStyle, prev: CastleStyle | null | undefined): M {
  return restyleCommand({ kind: 'castle_layout', masonry }, style, prev, { mode: 'fill' }).masonry;
}

/** Brick look from a plain modifier preset (fiabesco, squadrato, bugnato, rustico, mattone, liscio). */
export function withModifierPreset<T>(brick: T, presetId: string): T {
  const b = structuredClone(brick) as unknown as Json;
  b.modifiers = null;
  const o = isObj(b.options) ? { ...b.options } : {};
  delete o.modifier_sig;
  delete o.lock_modifiers;
  o.modifier_preset = presetId;
  b.options = o;
  return b as unknown as T;
}

/** Recipe of a castle group for a restyle: the explicit fields when known (as the backend rebuilds). */
export function restyleRecipe(object: { track_recipe?: unknown; mechanical_recipe?: unknown } | null | undefined): Json | null {
  const tr = isObj(object?.track_recipe) ? object!.track_recipe : null;
  const full = isObj(tr?.command) ? tr!.command : isObj(object?.mechanical_recipe) ? (object!.mechanical_recipe as Json) : null;
  if (!full || !str(full.kind).startsWith('castle_')) return null;
  const explicit = isObj(tr?.explicit) ? { ...(tr!.explicit as Json), kind: full.kind } : null;
  return structuredClone(explicit ?? full);
}

export function styleById(styles: CastleStyle[], id: unknown): CastleStyle | null {
  return typeof id === 'string' ? styles.find((s) => s.id === id) ?? null : null;
}
