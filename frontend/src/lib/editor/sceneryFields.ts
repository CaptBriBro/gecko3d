// The panel of the scenery kit as data: which controls each element shows and where they write.
import { parseBed } from '../models/printBed';
import { ROCKS } from './sceneRails';
import type { PropPiece, SceneryCatalog, SceneryCommand, SceneryElement, SceneryPad, TreeKind } from '../models/scenery';

interface Base { path: string; label: string; hint?: string; when?: (c: SceneryCommand) => boolean }
export interface SliderField extends Base { type: 'slider'; min: number; max: number; step: number; unit: 'mm' | '°' | '%' | ''; zero?: string }
export interface PickField extends Base { type: 'pick'; options: { id: string; label: string }[] }
export interface CheckField extends Base { type: 'check' }
export type SceneryField = SliderField | PickField | CheckField;
export interface ScenerySection { title: string; open?: boolean; pads?: boolean; kinds?: boolean; when?: (c: SceneryCommand) => boolean; fields: SceneryField[] }

type More = Partial<Omit<SliderField, 'type' | 'path' | 'label'>>;
const mm = (path: string, label: string, min: number, max: number, more: More = {}): SliderField => ({ type: 'slider', path, label, min, max, step: 1, unit: 'mm', ...more });
const pct = (path: string, label: string, hint = '', more: More = {}): SliderField => ({ type: 'slider', path, label, min: 0, max: 1, step: 0.05, unit: '%', hint, ...more });
const count = (path: string, label: string, min: number, max: number, more: More = {}): SliderField => ({ type: 'slider', path, label, min, max, step: 1, unit: '', ...more });
const pick = (path: string, label: string, options: { id: string; label: string }[], more: Partial<Base> = {}): PickField => ({ type: 'pick', path, label, options, ...more });
const check = (path: string, label: string, more: Partial<Base> = {}): CheckField => ({ type: 'check', path, label, ...more });
const o = (...pairs: [string, string][]) => pairs.map(([id, label]) => ({ id, label }));
const LED = o(['none', 'Nessuno'], ['3', 'LED da 3 mm'], ['5', 'LED da 5 mm']);

/** Value at a dotted path ("hill.pads.0.x"). */
export function readPath(c: SceneryCommand, path: string): unknown {
  return path.split('.').reduce<unknown>((v, k) => (v as Record<string, unknown> | undefined)?.[k], c);
}
/** A copy of the design with one value changed. */
export function writePath(c: SceneryCommand, path: string, value: unknown): SceneryCommand {
  const next = JSON.parse(JSON.stringify(c)) as SceneryCommand;
  const keys = path.split('.');
  const last = keys.pop() as string;
  const holder = keys.length ? readPath(next, keys.join('.')) : next;
  (holder as Record<string, unknown>)[last] = value;
  return next;
}

/** Keeps the choices compatible with each other, so a click never ends in an error about another control. */
export function settle(cat: SceneryCatalog, prev: SceneryCommand, next: SceneryCommand): SceneryCommand {
  const c = JSON.parse(JSON.stringify(next)) as SceneryCommand;
  const cave = c.cave as SceneryCommand['cave'] & { smooth: boolean; fits_for: string; stalagmites: number; stalactites: number; chamber: number };
  if (cave.smooth || cave.fits_for !== 'none') cave.stalagmites = cave.stalactites = 0;
  if (cave.fits_for !== 'none') cave.chamber = 0;
  if (c.village.plaza === 'round') c.village.roads = 0;
  if (c.element === 'tree' && c.tree.kind !== prev.tree.kind && (c.tree.kind === 'bush') !== (prev.tree.kind === 'bush'))
    c.tree.height = cat.trees.find((t) => t.id === c.tree.kind)?.defaults.height ?? c.tree.height;
  // the numbers of the trunk start from those natural for the kind, then stay as drawn
  const t = c.tree, was = prev.tree;
  if (t.custom && (!was.custom || t.kind !== was.kind || t.leaves !== was.leaves) && JSON.stringify(t.wood) === JSON.stringify(was.wood)) {
    const natural = (x: SceneryCommand['tree']) => cat.trees.find((k) => k.id === x.kind)?.woods[x.leaves];
    if (!was.custom || JSON.stringify(was.wood) === JSON.stringify(natural(was))) t.wood = { ...(natural(t) ?? t.wood) };
  }
  return c;
}

const caveOn = (c: SceneryCommand) => c.element === 'cave' || c.cave.enabled;
const free = (c: SceneryCommand) => c.cave.fits_for === 'none';
const kerbed = (c: SceneryCommand) => !!c.paving.kerb;
const road = (c: SceneryCommand) => !['square', 'round'].includes(String(c.paving.shape));

function caveFields(cat: SceneryCatalog): SceneryField[] {
  return [
    check('cave.enabled', 'Aggiungi una grotta o una galleria', { when: (c) => c.element === 'hill' }),
    pick('cave.fits_for', 'Chi deve passarci', [{ id: 'none', label: 'Misure libere' }, ...cat.vehicles.map((v) => ({ id: v.id, label: `${v.label} (${v.width} × ${v.height} mm)` }))], { when: caveOn, hint: 'Misure prese dai kit delle piste, con aria intorno' }),
    mm('cave.width', 'Larghezza ingresso', 8, 300, { when: (c) => caveOn(c) && free(c) }),
    mm('cave.height', 'Altezza ingresso', 8, 250, { when: (c) => caveOn(c) && free(c) }),
    check('cave.through', 'Passa da parte a parte', { when: caveOn }),
    mm('cave.depth', 'Profondità', 10, 600, { when: (c) => caveOn(c) && (!c.cave.through || c.element === 'cave') }),
    mm('cave.chamber', 'Camera interna', 0, 400, { zero: 'nessuna', when: (c) => caveOn(c) && free(c) }),
    { ...mm('cave.angle', 'Lato dell’ingresso', 0, 360, { when: (c) => c.element === 'hill' && caveOn(c), hint: '270° = davanti' }), unit: '°', step: 5 },
    mm('cave.offset', 'Spostamento di lato', -200, 200, { when: (c) => c.element === 'hill' && caveOn(c) }),
    mm('cave.floor', 'Spessore del pavimento', 0, 60, { step: 0.5, zero: 'aperta sotto', when: caveOn, hint: 'Aperta sotto: si appoggia sopra il binario' }),
    pick('cave.vault', 'Soffitto', o(['pointed', 'A punta, senza supporti'], ['round', 'Tondo']), { when: caveOn }),
    check('cave.smooth', 'Liscia dentro, per animali', { when: caveOn }),
    check('cave.lid', 'Tetto che si toglie per pulire', { when: caveOn }),
    pct('cave.rockiness', 'Rocce all’ingresso', '', { when: caveOn }),
    mm('cave.wall', 'Spessore minimo della roccia', 2, 40, { step: 0.5, when: caveOn }),
    count('cave.stalagmites', 'Stalagmiti', 0, 24, { when: (c) => caveOn(c) && free(c) && !c.cave.smooth }),
    count('cave.stalactites', 'Stalattiti', 0, 24, { hint: 'Pendono: servono supporti', when: (c) => caveOn(c) && free(c) && !c.cave.smooth })
  ];
}

const SURFACE = o(['grass', 'Erba liscia'], ['rock', 'Roccia'], ['terraces', 'Terrazze']);
const benchFields = (cat: SceneryCatalog): SceneryField[] => [pick('bench.style', 'Panchina', cat.styles.benches), mm('bench.length', 'Lunghezza', 0, 300, { zero: 'naturale' })];
const lampFields = (cat: SceneryCatalog, inVillage = false): SceneryField[] => [
  pick('lamp.style', 'Lampione', inVillage ? cat.styles.lamps.filter((l) => l.id !== 'wall') : cat.styles.lamps),
  pick('lamp.led', 'Luce', LED, { hint: 'Il palo è cavo: i fili escono sotto la base' }),
  mm('lamp.height', 'Altezza', 0, 400, { zero: 'naturale', hint: 'Per quello da muro: quanto sporge' }),
  mm('lamp.lantern', 'Larghezza della lanterna', 0, 60, { zero: 'naturale' })
];
const fountainFields = (cat: SceneryCatalog, inVillage = false): SceneryField[] => [
  pick('fountain.style', 'Fontana', inVillage ? cat.styles.fountains.filter((l) => l.id !== 'wall') : cat.styles.fountains),
  mm('fountain.width', 'Larghezza', 0, 400, { zero: 'naturale' }),
  pick('fountain.sides', 'Forma della vasca', o(['0', 'Tonda'], ['6', '6 lati'], ['8', '8 lati'], ['12', '12 lati'])),
  count('fountain.tiers', 'Piani', 1, 3, { when: (c) => c.fountain.style === 'tiered' }),
  mm('fountain.tube', 'Tubo della pompa (esterno)', 0, 20, { step: 0.5, zero: 'nessuno' }),
  pick('fountain.led', 'Luce sotto la vasca', LED),
  check('fountain.water', 'Acqua come pezzo a parte')
];

export const pieceOf = (cat: SceneryCatalog, id: string): PropPiece | undefined => cat.props.pieces.find((p) => p.id === id);
/** A design of another themed piece, with its own values; clearance, scale and mounting stay. */
export function pickPiece(cat: SceneryCatalog, c: SceneryCommand, id: string): SceneryCommand {
  return { ...c, element: 'prop', prop: { ...c.prop, piece: id, values: { ...(pieceOf(cat, id)?.values ?? {}) } } };
}
/** The controls declared by a themed piece in the backend. */
function pieceFields(cat: SceneryCatalog, id: string): SceneryField[] {
  return (pieceOf(cat, id)?.fields ?? []).map((f) => {
    const { id: name, when, ...rest } = f;
    return { ...rest, path: `prop.values.${name}`, when: when && ((c: SceneryCommand) => Object.entries(when).every(([k, ok]) => ok.includes(c.prop.values[k]))) } as SceneryField;
  });
}

const BUNCH: TreeKind[] = ['broadleaf', 'conifer', 'bush'];
/** What the wood of a tree carries; the grove asks for all its kinds at once. */
const leavesFields = (at: 'tree' | 'grove'): SceneryField[] => {
  const all = o(['one', 'Una chioma'], ['tufts', 'Ciuffi in punta ai rami'], ['none', 'Senza: solo tronco e rami']);
  if (at === 'grove') return [pick('grove.leaves', 'Chioma', all, { hint: 'Palme e cipressi non hanno ciuffi: tengono la loro chioma', when: (c) => !!c.grove.count })];
  return [
    pick('tree.leaves', 'Chioma', all, { when: (c) => BUNCH.includes(c.tree.kind) }),
    pick('tree.leaves', 'Chioma', all.filter((x) => x.id !== 'tufts'), { when: (c) => !BUNCH.includes(c.tree.kind) && c.tree.kind !== 'bare' })
  ];
};
const tuftFields: SceneryField[] = [
  mm('tree.tuft', 'Larghezza dei ciuffi', 0, 200, { zero: 'quanto ci sta', when: (c) => tufted(c) }),
  pct('tree.tuft_flat', 'Ciuffi piatti', 'Da palla a nuvola', { when: (c) => tufted(c) })
];
const tufted = (c: SceneryCommand) => c.tree.leaves === 'tufts' && BUNCH.includes(c.tree.kind);
/** Trunk and branches by numbers. ``branchy``: whether branches are seen at all. */
function woodFields(on: (c: SceneryCommand) => boolean, branchy: (c: SceneryCommand) => boolean, bare: (c: SceneryCommand) => boolean): SceneryField[] {
  const w = (c: SceneryCommand) => c.tree.wood as Record<string, number | string | boolean>;
  const b = (c: SceneryCommand) => on(c) && branchy(c);
  const some = (c: SceneryCommand) => b(c) && Number(w(c).levels) > 0;
  return [
    pct('tree.wood.clear', 'Tronco senza rami', 'Quanta altezza resta libera sotto rami o chioma', { min: 0.03, max: 0.9, step: 0.01, when: on }),
    pct('tree.wood.taper', 'Si assottiglia', '', { max: 0.85, when: on }),
    pct('tree.wood.bend', 'Pende da un lato', '', { when: on }),
    pct('tree.wood.twist', 'Contorto', 'Tronco che gira, con le costole sulla corteccia', { when: on }),
    pct('tree.wood.roots', 'Radici', '', { when: on }),
    count('tree.wood.stems', 'Tronchi dallo stesso piede', 1, 5, { when: b }),
    pick('tree.wood.habit', 'Come crescono i rami', o(['fork', 'Il tronco si divide'], ['leader', 'Tutto intorno, fino in cima']), { when: some }),
    count('tree.wood.levels', 'Quante volte si dividono', 0, 4, { zero: 'solo tronco', when: b }),
    count('tree.wood.forks', 'Rami a ogni divisione', 2, 6, { when: some }),
    { ...count('tree.wood.angle', 'Quanto si aprono', 10, 80, { when: some }), unit: '°' },
    pct('tree.wood.length', 'Lunghezza dei rami nuovi', 'Rispetto a quello da cui partono', { min: 0.35, max: 1.2, when: some }),
    pct('tree.wood.thin', 'Spessore dei rami nuovi', 'Rispetto a quello da cui partono', { min: 0.4, max: 0.95, when: some }),
    pct('tree.wood.lift', 'Punte verso l’alto o il basso', 'Sotto zero scendono', { min: -1, max: 1, when: some }),
    pct('tree.wood.wild', 'Irregolare', '', { when: b }),
    check('tree.wood.printable', 'Rami stampabili senza supporti', { hint: 'Mai più piatti di 45°. Togli la spunta per rami piatti o che pendono', when: (c) => some(c) && bare(c) })
  ];
}

const bareWood = (c: SceneryCommand) => c.tree.kind === 'bare' || c.tree.leaves === 'none';
const trunked = (c: SceneryCommand) => !(c.tree.kind === 'bush' && c.tree.leaves === 'one');
const ownWood: SceneryField[] = [
  check('tree.custom', 'Disegna tu tronco e rami', { hint: 'Parte dalle misure naturali di questo tipo', when: trunked }),
  ...woodFields((c) => !!c.tree.custom && trunked(c), (c) => bareWood(c) || tufted(c), bareWood)
];

/** Sections of the panel for the element being designed (`piece` = which themed piece, for 'prop'). */
export function sceneryPanel(cat: SceneryCatalog, element: SceneryElement, piece = ''): ScenerySection[] {
  const kinds = cat.trees.map((t) => ({ id: t.id, label: t.label }));
  const joints: ScenerySection = {
    title: 'Incastri e stampa',
    fields: [
      { ...mm('clearance', 'Gioco degli incastri, per lato', 0.05, 0.6, { step: 0.01 }), hint: 'Vale per tutti gli incastri. Troppo stretto: aumentalo. Balla: diminuiscilo.' },
      ...(element === 'sample' ? [] : [
        check('split', 'Dividi i pezzi più grandi della stampante', { hint: 'Ogni parte si stampa da sola; spine o chiavi a farfalla la uniscono alle altre' }),
        mm('bed_x', 'Stampante, larghezza', 60, 500, { step: 5, when: (c) => c.split }), mm('bed_y', 'Stampante, profondità', 60, 500, { step: 5, when: (c) => c.split }), mm('bed_z', 'Stampante, altezza', 60, 500, { step: 5, when: (c) => c.split })
      ])
    ]
  };
  const who = pick('rail.who', 'Quando incontra dei binari', o(['ground', 'Si adatta il terreno'], ['track', 'Si adattano i binari'], ['none', 'Nessuno']), { hint: 'Vale appena binari e terreno si toccano nella scena' });
  const adapts = (c: SceneryCommand) => c.rail.who !== 'none';
  const rails: ScenerySection = { title: 'Binari sul terreno', fields: [
    who,
    check('rail.tunnel', 'Galleria dove c’è abbastanza roccia sopra', { when: adapts, hint: 'Senza, la collina si apre in una trincea' }),
    check('rail.portal', 'Portali di pietra agli imbocchi', { when: (c) => adapts(c) && !!c.rail.tunnel && c.hill.surface !== 'rock' }),
    mm('rail.fill', 'Terrapieno più alto', 0, 200, { step: 5, when: adapts, zero: 'nessuno', hint: 'Se i binari sono più in alto restano sui loro sostegni, che attraversano il terreno' })
  ] };
  const scale: SceneryField = mm('person', 'Altezza di una persona nella scena', 8, 200, { hint: 'Decide la scala: 35 mm è circa 1:50' });
  if (element === 'hill' || element === 'cave') {
    const ground: SceneryField[] =
      element === 'cave'
        ? [pick('hill.surface', 'Superficie', SURFACE), pct('hill.roughness', 'Rugosità'), pct('hill.irregularity', 'Bordo irregolare')]
        : [
            mm('hill.width', 'Larghezza', 30, 1200), mm('hill.depth', 'Profondità', 30, 1200), mm('hill.height', 'Altezza', 4, 300),
            pick('hill.surface', 'Superficie', SURFACE),
            mm('hill.terrace_height', 'Altezza dei gradoni', 2, 60, { when: (c) => c.hill.surface === 'terraces' }),
            pct('hill.steepness', 'Ripidezza'), count('hill.peaks', 'Cime', 1, 6), pct('hill.roughness', 'Rugosità'),
            pick('hill.outline', 'Contorno', o(['organic', 'Naturale'], ['rect', 'Rettangolare, da affiancare'])),
            pct('hill.irregularity', 'Bordo irregolare', '', { when: (c) => c.hill.outline === 'organic' }),
            mm('hill.edge', 'Spessore del bordo', 0.8, 40, { step: 0.2, hint: 'Con lo stesso bordo due colline rettangolari combaciano' })
          ];
    const more: ScenerySection[] =
      element === 'cave'
        ? []
        : [
            { title: 'Cima e piazzole piane', pads: true, fields: [
              mm('hill.top', 'Cima piana, larghezza', 0, 900, { zero: 'nessuna', hint: 'Per appoggiarci un castello o una torre' }),
              pick('hill.top_shape', 'Forma della cima', o(['round', 'Tonda'], ['rect', 'Rettangolare']), { when: (c) => !!c.hill.top }),
              mm('hill.top_depth', 'Cima piana, profondità', 0, 900, { zero: 'come la larghezza', when: (c) => !!c.hill.top && c.hill.top_shape === 'rect' })
            ] },
            { title: 'Sentiero', fields: [
              check('hill.path.enabled', 'Sentiero che sale fino in cima'),
              mm('hill.path.width', 'Larghezza', 4, 120, { when: (c) => !!c.hill.path.enabled }),
              { ...mm('hill.path.start', 'Da dove parte', 0, 360, { step: 5, when: (c) => !!c.hill.path.enabled, hint: '270° = davanti' }), unit: '°' },
              { ...mm('hill.path.sweep', 'Quanto gira salendo', -540, 540, { step: 10, when: (c) => !!c.hill.path.enabled }), unit: '°' }
            ] }
          ];
    return [
      ...(element === 'cave' ? [{ title: 'Grotta', open: true, fields: caveFields(cat) }] : []),
      { title: element === 'cave' ? 'Roccia' : 'Collina', open: element === 'hill', fields: ground },
      ...more,
      ...(element === 'hill' ? [{ title: 'Grotta o galleria', fields: caveFields(cat) }] : []),
      ...(element === 'hill' ? [rails] : []),
      { title: 'Alberi sopra', kinds: true, fields: [
        count('grove.count', 'Quanti alberi', 0, 40), mm('grove.height', 'Altezza', 12, 200, { when: (c) => !!c.grove.count }), pct('grove.variation', 'Differenze di altezza', '', { max: 0.8, when: (c) => !!c.grove.count }),
        mm('grove.distance', 'Distanza minima tra i tronchi', 4, 300, { when: (c) => !!c.grove.count }), pct('grove.density', 'Chioma folta', '', { when: (c) => !!c.grove.count && c.grove.leaves !== 'none' }), ...leavesFields('grove'),
        check('grove.custom', 'Disegna tu tronco e rami', { when: (c) => !!c.grove.count })
      ] },
      { title: 'Tronco e rami degli alberi', when: (c) => !!c.grove.count && !!c.grove.custom, fields: woodFields(() => true, (c) => c.grove.leaves !== 'one' || c.grove.kinds.includes('bare'), (c) => c.grove.leaves !== 'tufts') },
      { title: 'Vuoto sotto', fields: [check('hill.hollow', 'Svuota sotto per usare meno plastica'), mm('hill.wall', 'Spessore delle pareti', 1.2, 20, { step: 0.2, when: (c) => !!c.hill.hollow })] },
      joints
    ];
  }
  if (element === 'prop')
    return [
      { title: pieceOf(cat, piece)?.label ?? 'Pezzo', open: true, fields: pieceFields(cat, piece) },
      ...(ROCKS.includes(piece) ? [{ title: 'Binari vicino alla roccia', fields: [{ ...who, label: 'Quando incontra dei binari', options: o(['ground', 'La roccia si scava'], ['none', 'Resta com’è']) }] }] : []),
      { title: 'Come sta fermo', fields: [pick('prop.mount', 'Sotto', o(['flat', 'Piatto, da appoggiare o incollare'], ['peg', 'Con i fori per le spine']), { hint: 'Le spine entrano nella «Base con i fori» o in fori fatti da te' }), scale] },
      joints
    ];
  if (element === 'tree')
    return [
      { title: 'Albero', open: true, fields: [
        pick('tree.kind', 'Tipo', kinds), mm('tree.height', 'Altezza', 12, 400), ...leavesFields('tree'), mm('tree.crown', 'Larghezza', 0, 400, { zero: 'naturale' }), mm('tree.trunk', 'Spessore tronco', 0, 80, { step: 0.5, zero: 'naturale' }),
        pick('tree.shape', 'Portamento', o(['natural', 'Naturale'], ['tall', 'Slanciato'], ['wide', 'Largo'])), pct('tree.density', 'Chioma folta', '', { when: (c) => c.tree.kind !== 'bare' && c.tree.leaves !== 'none' }), ...tuftFields,
        pick('tree.stand', 'Come sta in piedi', o(['disc', 'Con la sua base'], ['peg', 'Con un piolo, da infilare in un foro']))
      ] },
      { title: 'Tronco e rami', open: true, fields: ownWood },
      { title: 'Alberi diversi insieme', open: true, fields: [
        count('tree.copies', 'Quanti alberi', 1, 9, { hint: 'Il primo è quello disegnato, gli altri gli somigliano' }), pct('tree.variation', 'Quanto sono diversi', '', { when: (c) => Number(c.tree.copies) > 1 })
      ] },
      joints
    ];
  if (element === 'paving')
    return [
      { title: 'Forma e disegno', open: true, fields: [
        pick('paving.shape', 'Pezzo', cat.styles.shapes), pick('paving.pattern', 'Disegno', cat.styles.patterns),
        mm('paving.width', 'Larghezza', 20, 900), mm('paving.depth', 'Lunghezza', 20, 900, { when: (c) => !['round', 'curve'].includes(String(c.paving.shape)) }),
        mm('paving.radius', 'Raggio della curva', 20, 900, { when: (c) => c.paving.shape === 'curve' }), { ...mm('paving.angle', 'Angolo della curva', 15, 180, { step: 5, when: (c) => c.paving.shape === 'curve' }), unit: '°' }
      ] },
      { title: 'Pietre', fields: [mm('paving.stone', 'Grandezza delle pietre', 0, 80, { step: 0.5, zero: 'naturale' }), mm('paving.joint', 'Larghezza delle fughe', 0.4, 4, { step: 0.1 }), mm('paving.relief', 'Profondità delle fughe', 0.3, 3, { step: 0.1 }), pct('paving.wear', 'Pietre consumate'), mm('paving.thickness', 'Spessore', 2, 30, { step: 0.5 }), scale] },
      { title: 'Cordolo e giunti', open: true, fields: [
        check('paving.kerb', 'Cordolo ai lati'), mm('paving.kerb_width', 'Larghezza del cordolo', 0, 40, { step: 0.5, zero: 'naturale', when: kerbed }), mm('paving.kerb_height', 'Altezza del cordolo', 0, 20, { step: 0.5, zero: 'naturale', when: kerbed }),
        check('paving.keys', 'Sedi per le chiavi a farfalla sotto', { hint: 'Uniscono i pezzi tra loro', when: (c) => road(c) || c.paving.shape === 'square' || c.split })
      ] },
      joints
    ];
  if (element === 'bench') return [{ title: 'Panchina', open: true, fields: [...benchFields(cat), scale] }, joints];
  if (element === 'lamp') return [{ title: 'Lampione', open: true, fields: [...lampFields(cat), scale] }, joints];
  if (element === 'fountain') return [{ title: 'Fontana', open: true, fields: [...fountainFields(cat), scale] }, joints];
  if (element === 'village') {
    const has = (k: string) => (c: SceneryCommand) => !!c.village[k];
    return [
      { title: 'Piazza', open: true, fields: [
        pick('village.plaza', 'Forma', o(['square', 'Quadrata'], ['round', 'Tonda'])), pick('village.pattern', 'Pavimento', cat.styles.patterns), mm('village.size', 'Larghezza', 0, 900, { step: 5, zero: 'quanto basta' }),
        check('village.kerb', 'Cordolo intorno'), count('village.roads', 'Strade che arrivano', 0, 4, { when: (c) => c.village.plaza === 'square' }), scale
      ] },
      { title: 'Che cosa c’è', open: true, fields: [check('village.fountain', 'Fontana al centro'), count('village.benches', 'Panchine', 0, 12), count('village.lamps', 'Lampioni', 0, 12), count('village.trees', 'Alberi', 0, 16)] },
      { title: 'Fontana', when: has('fountain'), fields: fountainFields(cat, true) },
      { title: 'Panchine', when: has('benches'), fields: benchFields(cat) },
      { title: 'Lampioni', when: has('lamps'), fields: lampFields(cat, true) },
      { title: 'Alberi', when: has('trees'), fields: [pick('tree.kind', 'Tipo', kinds), mm('tree.height', 'Altezza', 15, 200), ...leavesFields('tree'), pct('tree.density', 'Chioma folta', '', { when: (c) => c.tree.kind !== 'bare' && c.tree.leaves !== 'none' }), ...tuftFields, ...ownWood,
        pct('tree.variation', 'Quanto sono diversi', 'Vale per tronco e rami', { when: (c) => bareWood(c) || tufted(c) })] },
      joints
    ];
  }
  return [{ ...joints, open: true }];
}

/** Text of a slider value: "12 mm", "40%", "naturale". */
export function showValue(f: SliderField, v: number): string {
  if (v === 0 && f.zero) return f.zero;
  if (f.unit === '%') return `${Math.round(v * 100)}%`;
  return `${v.toLocaleString('it-IT')}${f.unit === '°' ? '°' : f.unit ? ` ${f.unit}` : ''}`;
}

/** Where the seed of each element lives; benches, lamps and fountains have no random shape. */
export const SEEDS: Partial<Record<SceneryElement, string>> = { hill: 'hill.seed', cave: 'hill.seed', tree: 'tree.seed', paving: 'paving.seed', village: 'village.seed', prop: 'prop.seed' };

/** Flat place added where there is room: inside the hill, away from its top and from the other places. */
export function newPad(c: SceneryCommand): SceneryPad {
  const w = Number(c.hill.width), d = Number(c.hill.depth), top = Number(c.hill.top);
  const width = Math.max(10, Math.round(Math.min(w, d) * 0.14));
  const reach = (p: { width: number; depth: number; shape: string }) => (p.shape === 'round' ? p.width / 2 : Math.hypot(p.width, p.depth) / 2);
  const busy = [...(top ? [{ x: 0, y: 0, r: reach({ width: top, depth: Number(c.hill.top_depth) || top, shape: String(c.hill.top_shape) }) }] : []), ...c.hill.pads.map((p) => ({ x: p.x, y: p.y, r: reach(p) }))];
  let best = { x: 0, y: 0, room: -Infinity };
  for (let k = 0.25; k <= 0.72; k += 0.05)
    for (let a = 0; a < 360; a += 30) {
      const x = (Math.round((w / 2) * k * Math.cos((a * Math.PI) / 180))), y = Math.round((d / 2) * k * Math.sin((a * Math.PI) / 180));
      const room = Math.min(4, ...busy.map((b) => Math.hypot(x - b.x, y - b.y) - b.r - width / 2)) - k;
      if (room > best.room) best = { x, y, room };
    }
  return { x: best.x, y: best.y, shape: 'round', width, depth: width, height: 0, turn: 0 };
}
export const toggleKind = (kinds: TreeKind[], k: TreeKind): TreeKind[] => (kinds.includes(k) ? (kinds.length > 1 ? kinds.filter((x) => x !== k) : kinds) : [...kinds, k]);
/** Small piece that tells which clearance suits the printer. */
export const sampleOf = (cat: SceneryCatalog, clearance: number): SceneryCommand => ({ ...cat.defaults, element: 'sample', clearance });
/** Design a menu entry starts from. */
export const firstDesign = (cat: SceneryCatalog, element: SceneryElement): SceneryCommand => cat.presets.find((p) => p.command.element === element)?.command ?? complete(cat, { ...cat.defaults, element });

export interface PaletteItem { id: string; label: string; hint: string; command: SceneryCommand }
export interface PaletteGroup { id: string; label: string; items: PaletteItem[] }
/** Everything the mouse can lay down, by theme: the themed pieces and the ones of the older kits. */
export function sceneryPalette(cat: SceneryCatalog): PaletteGroup[] {
  const d = cat.defaults, lit = { ...d.lamp, led: '5' };
  const styled = (kind: 'bench' | 'lamp' | 'fountain', list: { id: string; label: string }[], base: Record<string, unknown>, name: string): PaletteItem[] =>
    list.filter((s) => s.id !== 'wall').map((s) => ({ id: `${kind}_${s.id}`, label: `${name}: ${s.label.toLowerCase()}`, hint: name, command: { ...d, element: kind, [kind]: { ...base, style: s.id } } as SceneryCommand }));
  return [
    ...cat.props.themes.map((t) => ({ id: t.id, label: t.label, items: cat.props.pieces.filter((p) => p.theme === t.id).map((p) => ({ id: p.id, label: p.label, hint: p.hint, command: pickPiece(cat, d, p.id) })) })),
    { id: 'trees', label: 'Alberi', items: cat.trees.map((t) => ({ id: `tree_${t.id}`, label: t.label, hint: t.hint, command: { ...d, element: 'tree', tree: { ...t.defaults } } as SceneryCommand })) },
    { id: 'village', label: 'Villaggio', items: [...styled('bench', cat.styles.benches, d.bench, 'Panchina'), ...styled('lamp', cat.styles.lamps, lit, 'Lampione'), ...styled('fountain', cat.styles.fountains, d.fountain, 'Fontana')] },
    { id: 'ground', label: 'Colline e grotte', items: cat.presets.filter((p) => ['hill', 'cave'].includes(p.command.element)).map((p) => ({ id: p.id, label: p.label, hint: p.hint, command: p.command })) }
  ].filter((g) => g.items.length);
}
/** The design with every value of its themed piece: a saved recipe keeps only what it knew. */
/** The catalogue with every design sized for the user's printer, `bed` = «XxYxZ». */
export function forPrinter(cat: SceneryCatalog, bed: string): SceneryCatalog {
  const d = parseBed(bed);
  if (!d) return cat;
  const [x, y, z] = d.map((v) => Math.min(1000, Math.max(60, v)));
  const on = (c: SceneryCommand): SceneryCommand => ({ ...c, bed_x: x, bed_y: y, bed_z: z });
  return { ...cat, defaults: on(cat.defaults), presets: cat.presets.map((p) => ({ ...p, command: on(p.command) })) };
}
export const complete = (cat: SceneryCatalog, c: SceneryCommand): SceneryCommand => (c.element === 'prop' ? { ...c, prop: { ...c.prop, values: { ...(pieceOf(cat, c.prop.piece)?.values ?? {}), ...c.prop.values } } } : c);
