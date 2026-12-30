import { effectiveFits, type Fits } from '../models/fits';
import { withPrintBed, type PrintBed } from '../models/printBed';
// Guided paths ("percorsi guidati") for the printable kits: tracks, castles and a
// single stone brick. Pure data and validation only (no HTTP, no Svelte) so the
// same rules are unit-tested and shared by QuickStart, the studio menus and the
// step components. Geometry always comes from the backend commands.
import type {
  TrackConnector,
  TrackFamilyId,
  TrackLayoutCommand,
  TrackLayoutItem,
  TrackLayoutMode,
  TrackVehicleCommand
} from '../models/track';
import type {
  CastleBrickCommand,
  CastleBuild,
  CastleCatalogEntry,
  CastleLayoutCommand,
  CastlePlacement,
  CastleServices,
  Masonry,
  MasonryStyle,
  Moat,
  QuickBuild
} from '../models/castle';

export type GuidedPathId = 'track' | 'castle' | 'brick' | 'terrarium';

export interface GuidedStep {
  id: string;
  title: string;
  hint: string;
}

export interface GuidedPath {
  id: GuidedPathId;
  category: string;
  title: string;
  description: string;
  steps: GuidedStep[];
}

export const GUIDED_PATHS: Record<GuidedPathId, GuidedPath> = {
  track: {
    id: 'track',
    category: 'PISTE & BINARI',
    title: 'Crea un circuito passo passo',
    description: 'Montagne russe, trenino, scivolo d’acqua o pista per macchinine: forma, altezze, veicolo e stampa.',
    steps: [
      { id: 'family', title: 'Che cosa costruisci?', hint: 'Scegli il tipo di circuito: ogni famiglia ha pezzi, giunti e veicoli propri.' },
      { id: 'shape', title: 'Forma del circuito', hint: 'Parti da una forma pronta; potrai cambiare i pezzi uno per uno.' },
      { id: 'heights', title: 'Altezze e sostegni', hint: 'Solleva la partenza a multipli del passo e scegli se aggiungere i sostegni.' },
      { id: 'vehicle', title: 'Veicolo', hint: 'Un mezzo di testa con i suoi vagoni o moduli, facoltativo.' },
      { id: 'preview', title: 'Anteprima e chiusura', hint: 'Controlla che il circuito si chiuda e guarda il modello 3D.' },
      { id: 'advanced', title: 'Avanzate: tolleranze (facoltativo)', hint: 'Gioco degli incastri per la tua stampante e il tuo materiale; puoi saltare questo passo.' },
      { id: 'finish', title: 'Aggiungi alla scena', hint: 'Scegli montato o pronto per la stampa e aggiungi tutti i pezzi.' }
    ]
  },
  castle: {
    id: 'castle',
    category: 'CASTELLI',
    title: 'Costruisci un castello passo passo',
    description: 'Stile e misura, perimetro, torri e porta, mattoni, impianti, fossato, decori e stampa.',
    steps: [
      { id: 'style', title: 'Stile e misura', hint: 'Fiabesco, habitat per piccoli animali o classico, e quanto grande deve essere.' },
      { id: 'perimeter', title: 'Disegna il perimetro', hint: 'Scegli una forma o clicca sulla griglia per mettere gli angoli delle mura.' },
      { id: 'towers', title: 'Torri, porta e mastio', hint: 'Tipo di torri, altezze, muro della porta e torre centrale.' },
      { id: 'brick', title: 'Il mattone', hint: 'Usa la pietra standard oppure il mattone che hai disegnato.' },
      { id: 'services', title: 'Interni, impianti e fossato', hint: 'Luci, cavi, acqua, elettronica e il fossato tutto intorno.' },
      { id: 'decor', title: 'Decori', hint: 'Tetti, stendardi, lanterne, prese per i tubi e giardino.' },
      { id: 'advanced', title: 'Avanzate: tolleranze (facoltativo)', hint: 'Gioco degli incastri per la tua stampante e il tuo materiale; puoi saltare questo passo.' },
      { id: 'print', title: 'Anteprima e stampa', hint: 'Monolitico, a sezioni o mattone per mattone: guarda il 3D e aggiungi alla scena.' }
    ]
  },
  brick: {
    id: 'brick',
    category: 'CASTELLI',
    title: 'Disegna un mattone di pietra',
    description: 'Forma, effetti realistici e varianti tutte diverse, pronte da stampare.',
    steps: [
      { id: 'shape', title: 'Forma del mattone', hint: 'Un mattone del catalogo o una sagoma disegnata da te sulla griglia.' },
      { id: 'modifiers', title: 'Effetti realistici', hint: 'Smussi, scheggiature, crepe ed erosione, nell’ordine in cui vengono applicati.' },
      { id: 'variants', title: 'Varianti', hint: 'Quante pietre diverse generare: ognuna ha piccole differenze casuali.' },
      { id: 'advanced', title: 'Avanzate: tolleranze (facoltativo)', hint: 'Gioco degli incastri per la tua stampante e il tuo materiale; puoi saltare questo passo.' },
      { id: 'print', title: 'Stampa', hint: 'Incastro e aggiunta alla scena.' }
    ]
  },
  terrarium: {
    id: 'terrarium',
    category: 'TERRARI',
    title: 'Costruisci un terrario passo passo',
    description: 'Cassettiera, vani, elettronica e coperchio da impilare: telaio e giunti, finestre, luci, sensori e distinta di taglio.',
    steps: [
      { id: 'model', title: 'Da dove parti?', hint: 'Scegli un modello: potrai cambiare ogni pezzo nei passi dopo.' },
      { id: 'frame', title: 'Telaio e giunti', hint: 'Materiale, sezione dei montanti e tipo di giunto, con le sue misure.' },
      { id: 'modules', title: 'Pezzi e piani', hint: 'Aggiungi, sposta e ridimensiona i pezzi, uno sull’altro o affiancati.' },
      { id: 'sides', title: 'Finestre e pareti', hint: 'Vetri fissi, ante singole o doppie, scorrevoli, legno o rete per ogni lato.' },
      { id: 'equipment', title: 'Luci, sensori ed elettronica', hint: 'Neon, LED, sensori e schede sulle pareti, sul fondo o sul soffitto.' },
      { id: 'finish', title: 'Distinta e scena', hint: 'Controlla tagli e ferramenta, poi aggiungi il terrario alla scena.' }
    ]
  }
};

export const GUIDED_PATH_IDS = Object.keys(GUIDED_PATHS) as GuidedPathId[];

// ---------------------------------------------------------------- navigation

export interface StepState {
  index: number;
  total: number;
  step: GuidedStep;
  first: boolean;
  last: boolean;
  /** 0..1 */
  progress: number;
}

export function stepState(path: GuidedPathId, index: number): StepState {
  const steps = GUIDED_PATHS[path].steps;
  const i = clampIndex(index, steps.length);
  return { index: i, total: steps.length, step: steps[i], first: i === 0, last: i === steps.length - 1, progress: steps.length > 1 ? i / (steps.length - 1) : 1 };
}

function clampIndex(i: number, n: number): number {
  if (!Number.isFinite(i)) return 0;
  return Math.min(n - 1, Math.max(0, Math.trunc(i)));
}

/** Next index, or the same index when the current step has a blocking issue. */
export function nextIndex(path: GuidedPathId, index: number, issue: string | null): number {
  if (issue) return clampIndex(index, GUIDED_PATHS[path].steps.length);
  return clampIndex(index + 1, GUIDED_PATHS[path].steps.length);
}

export function prevIndex(path: GuidedPathId, index: number): number {
  return clampIndex(index - 1, GUIDED_PATHS[path].steps.length);
}

/** A step can be opened directly only when every earlier step is valid. */
export function reachableIndex(path: GuidedPathId, target: number, issues: (string | null)[]): number {
  const n = GUIDED_PATHS[path].steps.length;
  const t = clampIndex(target, n);
  for (let i = 0; i < t; i++) if (issues[i]) return i;
  return t;
}

// ---------------------------------------------------------------- tracks

export type TrackShapeId = 'oval' | 'eight' | 'levels' | 'free';

/**
 * Guide shapes → curated example tags (catalogue `examples`), then fallback preset
 * ids from `buildPresets`. Candidates are tried in the order they are given:
 * pass the curated examples first so they win over the computed presets.
 */
export const TRACK_SHAPES: { id: TrackShapeId; label: string; hint: string; tags: string[]; presets: string[] }[] = [
  { id: 'oval', label: 'Ovale', hint: 'Il classico anello chiuso: due rettilinei e due curve', tags: ['ovale'], presets: ['oval', 'long-oval', 'circle'] },
  { id: 'eight', label: 'Otto', hint: 'Due anelli che si incrociano: un ramo passa sopra l’altro', tags: ['otto'], presets: ['eight', 'figure-eight', 'figure8'] },
  { id: 'levels', label: 'A più livelli', hint: 'Sale in quota con rampe o eliche e ridiscende', tags: ['più livelli'], presets: ['hill-oval', 'explorer'] },
  { id: 'free', label: 'Libero', hint: 'Parti da un tratto aperto e aggiungi i pezzi che vuoi', tags: ['aperto'], presets: ['explorer'] }
];

/** A shape candidate: a computed preset id, or a curated example with its tags. */
export type TrackShapeCandidate = string | { id: string; tags?: string[] };

export interface TrackShapeOption {
  id: TrackShapeId;
  label: string;
  hint: string;
  preset: string | null;
  available: boolean;
}

/** Which guide shapes the family catalogue can actually build ('free' is always possible). */
export function trackShapeOptions(candidates: TrackShapeCandidate[]): TrackShapeOption[] {
  const list = candidates.map((c) => (typeof c === 'string' ? { id: c, tags: [] as string[] } : { id: c.id, tags: c.tags ?? [] }));
  const ids = new Set(list.map((c) => c.id));
  return TRACK_SHAPES.map((s) => {
    const tagged = list.find((c) => c.tags.some((t) => s.tags.includes(t)));
    const preset = tagged?.id ?? s.presets.find((p) => ids.has(p)) ?? null;
    return { id: s.id, label: s.label, hint: s.hint, preset, available: s.id === 'free' || !!preset };
  });
}

export interface TrackGuideDraft {
  family: TrackFamilyId;
  shape: TrackShapeId;
  items: TrackLayoutItem[];
  /** the chosen example is an open course by design (e.g. a waterslide) */
  expectOpen?: boolean;
  elevation: number;
  supports: boolean;
  /** 'full' = also along inclined pieces (default), 'joints' = only under joints */
  support_mode?: 'joints' | 'full';
  support_span?: number | null;
  support_base?: number;
  ties: boolean;
  connector: TrackConnector;
  clearance: number;
  /** fits of the guided circuit (null = project default / Normale) */
  fits?: Fits | null;
  vehicle: boolean;
  vehicleStyle: string;
  modules: number;
  moduleStyle: string;
  layout: TrackLayoutMode;
}

export function trackGuideDefaults(family: TrackFamilyId = 'train'): TrackGuideDraft {
  return {
    family,
    shape: 'oval',
    items: [],
    elevation: 0,
    supports: true,
    ties: true,
    connector: 'auto',
    clearance: 0.25,
    fits: null,
    vehicle: true,
    vehicleStyle: 'auto',
    modules: 2,
    moduleStyle: 'auto',
    layout: 'print'
  };
}

export interface TrackGuideContext {
  /** families offered by the server catalogue */
  families: TrackFamilyId[];
  /** height step of the chosen family (mm) */
  heightStep: number;
  /** lowest start elevation keeping the circuit above the floor (mm) */
  minElevation: number;
  /** the family has at least one lead vehicle */
  hasVehicles: boolean;
  /** server plan: null while unknown */
  closed: boolean | null;
}

export function trackStepIssue(stepId: string, d: TrackGuideDraft, ctx: TrackGuideContext): string | null {
  switch (stepId) {
    case 'family':
      return ctx.families.includes(d.family) ? null : 'Questa famiglia non è ancora disponibile sul server: scegline un’altra.';
    case 'shape':
      if (!d.items.length) return 'Scegli una forma: il circuito deve avere almeno un pezzo.';
      if (d.items.length > 40) return 'Massimo 40 pezzi per circuito.';
      return null;
    case 'heights': {
      if (!Number.isFinite(d.elevation) || d.elevation < 0) return 'L’altezza di partenza non può essere negativa.';
      if (ctx.heightStep > 0 && Math.abs(d.elevation / ctx.heightStep - Math.round(d.elevation / ctx.heightStep)) > 1e-3) return `L’altezza deve essere un multiplo di ${ctx.heightStep} mm.`;
      if (d.elevation + 1e-6 < ctx.minElevation) return `Con questa forma il circuito scende sotto il pavimento: alza la partenza ad almeno ${ctx.minElevation} mm.`;
      return null;
    }
    case 'vehicle':
      if (d.vehicle && !ctx.hasVehicles) return 'Questa famiglia non ha ancora veicoli: togli la spunta per continuare.';
      if (!Number.isInteger(d.modules) || d.modules < 0 || d.modules > 12) return 'I moduli trainati vanno da 0 a 12.';
      return null;
    default:
      return null;
  }
}

/** Non-blocking advice shown on the preview step. */
export function trackClosureNote(d: TrackGuideDraft, closed: boolean | null): string {
  if (closed === null) return 'Sto controllando se il circuito si chiude…';
  if (closed) return 'Il circuito si chiude: il veicolo può girare all’infinito.';
  return d.shape === 'free' || d.expectOpen
    ? 'Il circuito è aperto: va bene per un percorso con partenza e arrivo.'
    : 'Il circuito non si chiude: torna alla forma e scegline una pronta, oppure correggi i pezzi.';
}

/** Commands to send: the circuit and, if chosen, the vehicle (two separate scene groups). */
export function trackGuideCommands(d: TrackGuideDraft, projectFits: Fits | null = null, bed: string | null = null): { layout: TrackLayoutCommand; vehicle: TrackVehicleCommand | null } {
  const fits = effectiveFits(d.fits, projectFits);
  const layout: TrackLayoutCommand = {
    kind: 'track_layout',
    family: d.family,
    items: d.items.map((i) => ({ ...i, options: { ...i.options } })),
    elevation: d.elevation,
    connector: d.connector,
    clearance: d.clearance,
    fits,
    ties: d.ties,
    supports: d.supports,
    ...(d.support_mode ? { support_mode: d.support_mode } : {}),
    ...(d.support_span ? { support_span: d.support_span } : {}),
    ...(d.support_base ? { support_base: d.support_base } : {}),
    vehicle: false,
    layout: d.layout,
    ...(bed ? { bed } : {})
  };
  const vehicle: TrackVehicleCommand | null = d.vehicle
    ? { kind: 'track_vehicle', family: d.family, style: d.vehicleStyle, modules: d.modules, module_style: d.moduleStyle, clearance: d.clearance, fits: { ...fits }, options: {}, layout: d.layout }
    : null;
  return { layout, vehicle };
}

// ---------------------------------------------------------------- castles

export type CastleStyleId = 'fiabesco' | 'habitat' | 'classico';
export type CastleSizeId = 'small' | 'medium' | 'large' | 'habitat';

export const CASTLE_STYLES: { id: CastleStyleId; label: string; hint: string }[] = [
  { id: 'fiabesco', label: 'Fiabesco', hint: 'Torri tonde con tetti rossi a punta, bandiere e lanterne' },
  { id: 'habitat', label: 'Habitat', hint: 'Per criceti e piccoli animali: grandi stanze, tubi e passerelle (verifica sempre sicurezza e materiali)' },
  { id: 'classico', label: 'Classico', hint: 'Fortezza medievale in pietra con merli e fossato' }
];

/** Plan size in mm (width × depth). */
export const CASTLE_SIZES: { id: CastleSizeId; label: string; hint: string; width: number; depth: number }[] = [
  { id: 'small', label: 'Piccolo', hint: '24 × 18 cm: si stampa in poche ore', width: 240, depth: 180 },
  { id: 'medium', label: 'Medio', hint: '40 × 30 cm', width: 400, depth: 300 },
  { id: 'large', label: 'Grande', hint: '60 × 40 cm', width: 600, depth: 400 },
  { id: 'habitat', label: 'Habitat 120 × 50 cm', hint: 'Per una teca da 120 × 50 cm (misura interna da verificare)', width: 1200, depth: 500 }
];

/** Decor groups offered by the guide, in display order. */
export const CASTLE_DECOR_CHOICES: { id: string; label: string; hint: string }[] = [
  { id: 'roof', label: 'Tetti a punta', hint: 'Un tetto sopra ogni torre d’angolo' },
  { id: 'heraldry', label: 'Stendardi', hint: 'Uno al centro di ogni muro, tranne quello della porta' },
  { id: 'light', label: 'Lanterne', hint: 'Due ai lati della porta, con la sede per un LED' },
  { id: 'habitat', label: 'Prese per tubi', hint: 'Sul muro di fronte alla porta, per tunnel trasparenti' },
  { id: 'wood', label: 'Legno e balconi', hint: 'Una passerella sul muro posteriore' },
  { id: 'garden', label: 'Giardino e irrigazione', hint: 'Fioriera o vasca sul muro posteriore' }
];

export interface CastleGuideDraft {
  style: CastleStyleId;
  size: CastleSizeId;
  layout: CastleLayoutCommand & { quick: QuickBuild };
  build: CastleBuild;
  /** decor kinds the user wants placed automatically */
  decor: string[];
  /** fits of the guided castle (null = project default / Normale) */
  fits?: Fits | null;
}

/**
 * Thinner corner towers make the backend roof union fail today
 * («Tetto conico: unione con colmo non riuscita» at radius ≤ 24 mm).
 */
export const MIN_TOWER_RADIUS = 28;

const snapTo = (v: number, step: number) => Math.round(Math.round(v / step) * step * 1000) / 1000 || 0;

/** Rectangle perimeter of a given size, centred, snapped to the module, gate on edge 0 (front). */
export function sizedPerimeter(width: number, depth: number, module: number): [number, number][] {
  const w = snapTo(width / 2, module);
  const d = snapTo(depth / 2, module);
  return [
    [-w, -d],
    [w, -d],
    [w, d],
    [-w, d]
  ];
}

export function castleMasonryFor(style: CastleStyleId, base: Masonry): Masonry {
  const look: Record<CastleStyleId, MasonryStyle> = { fiabesco: 'ashlar', habitat: 'ashlar', classico: 'rubble' };
  return { ...base, style: look[style], roughness: style === 'classico' ? 0.65 : 0.45 };
}

export function castleServicesFor(style: CastleStyleId, base: CastleServices): CastleServices {
  if (style === 'habitat') return { ...base, interior: true, floors: 1, roof_access: true };
  if (style === 'fiabesco') return { ...base, lights: 'windows', interior: true };
  return { ...base };
}

/** Decor kinds proposed by each style (keys of DECOR groups in castlePlan). */
export const CASTLE_DECOR_DEFAULTS: Record<CastleStyleId, string[]> = {
  fiabesco: ['roof', 'heraldry', 'light'],
  habitat: ['habitat', 'wood', 'light'],
  classico: ['heraldry']
};

/**
 * Draft for a style and size. Towers scale with the castle; the habitat size
 * also adds intermediate towers on the long walls.
 */
export function castleGuideDefaults(style: CastleStyleId, size: CastleSizeId, base: CastleLayoutCommand, tower: string): CastleGuideDraft {
  const s = CASTLE_SIZES.find((x) => x.id === size) ?? CASTLE_SIZES[0];
  const masonry = castleMasonryFor(style, base.masonry);
  const m = masonry.module;
  const minSide = Math.min(s.width, s.depth);
  const quick: QuickBuild = {
    perimeter: sizedPerimeter(s.width, s.depth, m),
    closed: true,
    tower,
    tower_radius: Math.min(400, Math.max(32, snapTo(minSide / 8, m / 2))),
    tower_extra_courses: style === 'classico' ? 3 : 5,
    // towers (walls + extra courses) stay below one 180 mm print section: taller
    // sections currently fail to split in the backend
    wall_height: Math.max(8, Math.min(80, Math.round(minSide / 3 / masonry.course), Math.floor(170 / masonry.course) - (style === 'classico' ? 3 : 5))),
    wall_thickness: 2,
    gate_edge: 0,
    keep: style !== 'habitat' && minSide >= 240,
    long_wall_tower_every: s.width >= 800 ? snapTo(s.width / 3, m) : 0,
    brick: null
  };
  return {
    style,
    size: s.id,
    build: s.width > 400 ? 'sections' : 'monolithic',
    decor: [...CASTLE_DECOR_DEFAULTS[style]],
    layout: {
      ...base,
      preset: 'quick',
      size: Math.max(s.width, s.depth),
      quick,
      items: [],
      masonry,
      services: castleServicesFor(style, base.services),
      moat: style === 'classico',
      moat_settings: { ...base.moat_settings, width: Math.max(20, snapTo(minSide / 8, m)) },
      options: { ...base.options }
    }
  };
}

function crosses(p: [number, number][]): boolean {
  const n = p.length;
  const cr = (a: [number, number], b: [number, number], c: [number, number]) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  for (let i = 0; i < n; i++) {
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      const a = p[i];
      const b = p[(i + 1) % n];
      const c = p[j];
      const d = p[(j + 1) % n];
      if (cr(a, b, c) * cr(a, b, d) < 0 && cr(c, d, a) * cr(c, d, b) < 0) return true;
    }
  }
  return false;
}

export function castleStepIssue(stepId: string, d: CastleGuideDraft): string | null {
  const q = d.layout.quick;
  const m = d.layout.masonry.module;
  switch (stepId) {
    case 'style':
      return CASTLE_SIZES.some((s) => s.id === d.size) && CASTLE_STYLES.some((s) => s.id === d.style) ? null : 'Scegli uno stile e una misura.';
    case 'perimeter': {
      if (q.perimeter.length < 2) return 'Clicca almeno due angoli sulla griglia.';
      if (q.perimeter.length > 24) return 'Massimo 24 angoli.';
      if (q.closed && q.perimeter.length < 3) return 'Per chiudere le mura servono almeno 3 angoli.';
      const n = q.perimeter.length;
      for (let i = 0; i < (q.closed ? n : n - 1); i++) {
        const a = q.perimeter[i];
        const b = q.perimeter[(i + 1) % n];
        if (Math.hypot(b[0] - a[0], b[1] - a[1]) < m) return `Il muro ${i + 1} è più corto di un modulo: allontana i due angoli.`;
      }
      if (q.closed && crosses(q.perimeter)) return 'Le mura si incrociano: sposta un angolo.';
      return null;
    }
    case 'towers': {
      const edges = q.closed ? q.perimeter.length : q.perimeter.length - 1;
      if (q.gate_edge >= edges) return 'La porta è su un muro che non esiste più: sceglila di nuovo.';
      if (q.wall_height < 2 || q.wall_height > 200) return 'Altezza delle mura fuori dai limiti (2–200 corsi).';
      if (q.tower !== 'none' && q.tower_radius < MIN_TOWER_RADIUS) return `Torri troppo sottili: usa almeno ${MIN_TOWER_RADIUS} mm di raggio.`;
      return null;
    }
    case 'print':
      return d.layout.items.length > 40 ? 'Massimo 40 decori.' : null;
    default:
      return null;
  }
}

/**
 * Decor items placed automatically: banners/roofs on tower corners, lanterns on
 * both sides of the gate, tube ports on the back wall. `entries` is the
 * catalogue (only decor ids are used); `kindOf` maps an entry to its decor kind.
 */
export function autoDecor(
  quick: QuickBuild,
  kinds: string[],
  entries: CastleCatalogEntry[],
  kindOf: (e: CastleCatalogEntry) => string | null,
  make: (entry: CastleCatalogEntry, x: number, y: number, rotation: number) => CastlePlacement,
  module: number
): CastlePlacement[] {
  const pts = quick.perimeter;
  if (pts.length < 2) return [];
  const pick = (k: string) => entries.find((e) => kindOf(e) === k);
  const out: CastlePlacement[] = [];
  const n = pts.length;
  const edgeCount = quick.closed && n >= 3 ? n : n - 1;
  const mid = (i: number, t = 0.5): [number, number, number] => {
    const a = pts[i];
    const b = pts[(i + 1) % n];
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI];
  };
  const along: Record<string, number> = { habitat: 0.5, wood: 0.3, garden: 0.7 };
  const s = (v: number) => snapTo(v, module);
  for (const k of kinds) {
    const e = pick(k);
    if (!e) continue;
    if (k === 'roof') {
      if (quick.tower !== 'none') for (const p of pts) out.push(make(e, s(p[0]), s(p[1]), 0));
    } else if (k === 'heraldry') {
      for (let i = 0; i < edgeCount; i++) {
        if (i === quick.gate_edge) continue;
        const [x, y, a] = mid(i);
        out.push(make(e, s(x), s(y), a));
      }
    } else if (k === 'light' && quick.gate_edge >= 0 && quick.gate_edge < edgeCount) {
      const [x, y, a] = mid(quick.gate_edge);
      const r = (a * Math.PI) / 180;
      const off = Math.max(3 * module, quick.wall_thickness * module * 2);
      out.push(make(e, s(x - Math.cos(r) * off), s(y - Math.sin(r) * off), a), make(e, s(x + Math.cos(r) * off), s(y + Math.sin(r) * off), a));
    } else if (edgeCount > 0) {
      const i = Math.min(edgeCount - 1, Math.max(0, quick.gate_edge >= 0 ? (quick.gate_edge + Math.floor(edgeCount / 2)) % edgeCount : 0));
      const [x, y, a] = mid(i, along[k] ?? 0.5);
      out.push(make(e, s(x), s(y), a));
    }
  }
  return out.slice(0, 40);
}

/** Final castle command: quick build + build mode (in `options.build`, see report) + embedded brick. */
export function castleGuideCommand(d: CastleGuideDraft, projectFits: Fits | null = null, printBed: PrintBed | null = null): CastleLayoutCommand {
  const l = d.layout;
  const options = { ...l.options, build: d.build };
  return {
    ...l,
    fits: effectiveFits(d.fits, projectFits),
    preset: 'quick',
    quick: { ...l.quick, perimeter: l.quick.perimeter.map((p) => [p[0], p[1]] as [number, number]) },
    items: l.items.map((i) => ({ ...i, structure: { ...i.structure, masonry: { ...l.masonry }, build: d.build } })),
    options: printBed ? withPrintBed(options, printBed) : options
  };
}

export function moatPatch(on: boolean, moat: Moat): Pick<CastleLayoutCommand, 'moat' | 'moat_settings'> {
  return { moat: on, moat_settings: { ...moat } };
}

// ---------------------------------------------------------------- brick

export function brickStepIssue(stepId: string, b: CastleBrickCommand, catalogIds: string[]): string | null {
  switch (stepId) {
    case 'shape':
      if (b.shape === 'custom') {
        if (!b.outline || b.outline.length < 3) return 'Disegna una sagoma con almeno 3 angoli.';
        if (b.outline.length > 64) return 'Massimo 64 punti nella sagoma.';
        return null;
      }
      return catalogIds.includes(b.shape) ? null : 'Scegli un mattone dal catalogo o disegnane uno.';
    case 'modifiers':
      return b.modifiers && b.modifiers.length > 16 ? 'Massimo 16 effetti.' : null;
    case 'variants':
      return Number.isInteger(b.variants) && b.variants >= 1 && b.variants <= 24 ? null : 'Le varianti vanno da 1 a 24.';
    default:
      return null;
  }
}

/** Piece-count summary for the final steps (from the generated objects). */
export function pieceSummary(names: string[]): { total: number; groups: { label: string; count: number }[] } {
  const groups = new Map<string, number>();
  for (const n of names) {
    const label = (n.split(' · ')[1] ?? n).replace(/\s*\d+$/, '').trim() || n;
    groups.set(label, (groups.get(label) ?? 0) + 1);
  }
  return { total: names.length, groups: [...groups].map(([label, count]) => ({ label, count })).sort((a, b) => b.count - a.count) };
}
