export type CompletionKind = 'fn' | 'param' | 'obj' | 'feat' | 'prop' | 'snip';

export interface CompletionItem {
  label: string;
  insertText: string;
  kind: CompletionKind;
  detail: string;
  doc: string;
  cursorOffset?: number;
}

export interface CallHint {
  name: string;
  signature: string;
  doc: string;
  activeParam: number;
  params: string[];
}

export interface SceneObjectRef {
  name: string;
  type: string;
}

interface FnDoc {
  name: string;
  short: string;
  params: string[];
  insert: string;
  doc: string;
  cursorOffset?: number;
}

const CAD_FUNCTIONS: FnDoc[] = [
  {
    name: 'cad.box',
    short: 'box',
    params: ['width', 'depth', 'height', 'location=(0, 0, 0)', 'name="Box"'],
    insert: 'box(20, 20, 5, location=(0, 0, 2.5), name="Blocco")',
    doc: 'Crea un blocco solido centrato su location (mm).'
  },
  {
    name: 'cad.parametric',
    short: 'parametric',
    params: ['profile', 'height=3', 'features=None', 'name="Parametric body"', 'location=(0, 0, 0)'],
    insert: 'parametric({"kind": "rectangle", "x": 0, "y": 0, "width": 30, "length": 20}, height=5, features=[], name="Corpo", location=(0, 0, 0))',
    doc: 'Crea un corpo parametrico da profilo 2D e lista lavorazioni.'
  },
  {
    name: 'cad.extrude',
    short: 'extrude',
    params: ['points', 'height=1', 'name="Extrusion"'],
    insert: 'extrude([[0, 0], [20, 0], [20, 15], [0, 15]], height=4, name="Estrusione")',
    doc: 'Estrude un poligono XY chiuso verso +Z.'
  },
  {
    name: 'cad.line',
    short: 'line',
    params: ['points', 'name="Line"'],
    insert: 'line([[0, 0, 0], [20, 0, 0]], name="Linea")',
    doc: 'Crea una polilinea 3D di riferimento.'
  },
  {
    name: 'cad.subtract',
    short: 'subtract',
    params: ['target', 'cutter'],
    insert: 'subtract(target, cutter)',
    doc: 'Sottrae booleano cutter da target e nasconde cutter.'
  },
  {
    name: 'cad.tree',
    short: 'tree',
    params: ['location=(0, 0, 0)', 'clearance=0.2', 'kind="broadleaf"', 'height=70', 'leaves="one"', 'wood={...}', 'seed=1'],
    insert: 'tree(location=(0, 0, 0), height=70, leaves="tufts", seed=1, wood=dict(clear=0.3, bend=0.2, levels=2, forks=4, angle=50))',
    doc: 'Albero stampabile: leaves = "one" (una chioma), "tufts" (ciuffi sui rami) o "none"; wood = numeri di tronco e rami. Restituisce la lista dei pezzi.'
  },
  {
    name: 'cad.color',
    short: 'color',
    params: ['obj', 'hex'],
    insert: 'color(obj, "#69c7b2")',
    doc: 'Imposta il colore esadecimale di un oggetto.'
  },
  {
    name: 'cad.clear',
    short: 'clear',
    params: [],
    insert: 'clear()',
    doc: 'Svuota tutti gli oggetti CAD e le istanze della scena.'
  },
  {
    name: 'cad.joint',
    short: 'joint',
    params: ['lower', 'upper', '**settings'],
    insert: 'joint(lower, upper, kind="peg")',
    doc: 'Crea una giunzione stampabile tra due solidi.'
  },
  {
    name: 'cad.split',
    short: 'split',
    params: ['obj', '**settings'],
    insert: 'split(obj, bed_x=220, bed_y=220, bed_z=250)',
    doc: 'Seziona un solido grande per il piano di stampa.'
  },
  {
    name: 'cad.gear',
    short: 'gear',
    params: ['**settings'],
    insert: 'gear(style="pair", teeth=24, driven_teeth=18)',
    doc: 'Genera ingranaggi singoli o coppie.'
  },
  {
    name: 'cad.modular_nest',
    short: 'modular_nest',
    params: ['**settings'],
    insert: 'modular_nest(width=100, length=70, height=18)',
    doc: 'Genera un formicaio modulare con camere e labirinto.'
  },
  {
    name: 'cad.tower_nest',
    short: 'tower_nest',
    params: ['**settings'],
    insert: 'tower_nest(levels=3, radius=45)',
    doc: 'Genera un formicaio verticale cilindrico a ripiani.'
  },
  {
    name: 'cad.modular_outworld',
    short: 'modular_outworld',
    params: ['**settings'],
    insert: 'modular_outworld(width=120, length=90, height=40)',
    doc: 'Genera un’arena / outworld modulare a pannelli.'
  },
  {
    name: 'cad.box_closure',
    short: 'box_closure',
    params: ['**settings'],
    insert: 'box_closure(width=60, length=45, height=25, style="lip")',
    doc: 'Genera una scatola stampabile con coperchio.'
  },
  {
    name: 'cad.motor_mount',
    short: 'motor_mount',
    params: ['**settings'],
    insert: 'motor_mount(motor_type="stepper")',
    doc: 'Genera un supporto per motore.'
  },
  {
    name: 'cad.iris',
    short: 'iris',
    params: ['**settings'],
    insert: 'iris(blades=6)',
    doc: 'Genera un diaframma a iride meccanico.'
  },
  {
    name: 'cad.door_cartridge',
    short: 'door_cartridge',
    params: ['**settings'],
    insert: 'door_cartridge()',
    doc: 'Genera una cartuccia-porta universale per moduli.'
  },
  {
    name: 'cad.joint_key',
    short: 'joint_key',
    params: ['**settings'],
    insert: 'joint_key()',
    doc: 'Genera una chiave doppia a coda di rondine.'
  },
  {
    name: 'cad.vent_grille',
    short: 'vent_grille',
    params: ['**settings'],
    insert: 'vent_grille()',
    doc: 'Genera una griglia di ventilazione con sede rete.'
  },
  {
    name: 'cad.port_plug',
    short: 'port_plug',
    params: ['**settings'],
    insert: 'port_plug()',
    doc: 'Genera un tappo circolare per porte/fori.'
  },
  {
    name: 'cad.test_tube_holder',
    short: 'test_tube_holder',
    params: ['**settings'],
    insert: 'test_tube_holder()',
    doc: 'Genera un supporto per provetta con flangia.'
  },
  {
    name: 'cad.tube_adapter',
    short: 'tube_adapter',
    params: ['**settings'],
    insert: 'tube_adapter()',
    doc: 'Genera un raccordo passante tra diametri diversi.'
  },
  {
    name: 'cad.face_fastener',
    short: 'face_fastener',
    params: ['body', 'point', 'normal', 'x_dir=None', '**settings'],
    insert: 'face_fastener(body, point=(0, 0, 5), normal=(0, 0, 1))',
    doc: 'Aggiunge una sede vite/bullone orientata su una faccia.'
  },
  {
    name: 'cad.face_grid',
    short: 'face_grid',
    params: ['body', 'point', 'normal', 'x_dir=None', '**settings'],
    insert: 'face_grid(body, point=(0, 0, 5), normal=(0, 0, 1))',
    doc: 'Aggiunge una griglia parametrica su una faccia.'
  },
  {
    name: 'cad.face_opening',
    short: 'face_opening',
    params: ['body', 'point', 'normal', 'x_dir=None', '**settings'],
    insert: 'face_opening(body, point=(0, 0, 5), normal=(0, 0, 1))',
    doc: 'Aggiunge un’apertura orientata su una faccia.'
  },
  {
    name: 'cad.face_couple',
    short: 'face_couple',
    params: ['first', 'second', 'first_face', 'second_face', '**settings'],
    insert: 'face_couple(first, second, first_face, second_face)',
    doc: 'Accoppia due facce planari con giunzione coordinata.'
  },
  {
    name: 'cad.measure',
    short: 'measure',
    params: ['body', 'other=None'],
    insert: 'measure(body)',
    doc: 'Misura dimensioni o distanza tra uno o due solidi.'
  },
  {
    name: 'cad.check_interferences',
    short: 'check_interferences',
    params: ['parts=None', 'minimum_clearance=0'],
    insert: 'check_interferences(minimum_clearance=0.2)',
    doc: 'Verifica collisioni B-rep e gioco minimo tra solidi.'
  },
  {
    name: 'cad.generate_enclosure',
    short: 'generate_enclosure',
    params: ['**settings'],
    insert: 'generate_enclosure(retention=True, lid_style="screws")',
    doc: 'Genera il contenitore automatico attorno all’elettronica.'
  },
  {
    name: 'cad.optimize_package',
    short: 'optimize_package',
    params: ['**settings'],
    insert: 'optimize_package(allow_stack=True, max_height=50)',
    doc: 'Ottimizza la disposizione 2D dei componenti elettronici.'
  },
  {
    name: 'cad.template',
    short: 'template',
    params: ['key'],
    insert: 'template("NomeClasse")',
    doc: 'Richiama una classe parametrica salvata nel progetto.'
  },
  {
    name: 'cad.assembly_instance',
    short: 'assembly_instance',
    params: ['key'],
    insert: 'assembly_instance("NomeIstanza")',
    doc: 'Richiama un’istanza di assemblaggio parametrico.'
  }
];

const BPY_ENTRIES: FnDoc[] = [
  {
    name: 'bpy.ops.mesh.primitive_cube_add',
    short: 'ops.mesh.primitive_cube_add',
    params: ['size=2', 'location=(0, 0, 0)', 'rotation=(0, 0, 0)'],
    insert: 'ops.mesh.primitive_cube_add(size=10, location=(0, 0, 5))',
    doc: 'Aggiunge un cubo (compatibilità bpy).'
  },
  {
    name: 'bpy.ops.mesh.primitive_cylinder_add',
    short: 'ops.mesh.primitive_cylinder_add',
    params: ['radius=1', 'depth=2', 'location=(0, 0, 0)', 'rotation=(0, 0, 0)'],
    insert: 'ops.mesh.primitive_cylinder_add(radius=1.6, depth=6, location=(0, 0, 3))',
    doc: 'Aggiunge un cilindro (compatibilità bpy).'
  },
  {
    name: 'bpy.ops.mesh.primitive_uv_sphere_add',
    short: 'ops.mesh.primitive_uv_sphere_add',
    params: ['radius=1', 'location=(0, 0, 0)', 'rotation=(0, 0, 0)'],
    insert: 'ops.mesh.primitive_uv_sphere_add(radius=5, location=(0, 0, 5))',
    doc: 'Aggiunge una sfera (compatibilità bpy).'
  },
  {
    name: 'bpy.ops.mesh.primitive_cone_add',
    short: 'ops.mesh.primitive_cone_add',
    params: ['radius1=1', 'radius2=0', 'depth=2', 'location=(0, 0, 0)', 'rotation=(0, 0, 0)'],
    insert: 'ops.mesh.primitive_cone_add(radius1=4, depth=8, location=(0, 0, 4))',
    doc: 'Aggiunge un cono a punta (radius2=0).'
  },
  {
    name: 'bpy.context.object',
    short: 'context.object',
    params: [],
    insert: 'context.object',
    doc: 'Oggetto attivo corrente nella scena.'
  },
  {
    name: 'bpy.context.active_object',
    short: 'context.active_object',
    params: [],
    insert: 'context.active_object',
    doc: 'Alias dell’oggetto attivo corrente.'
  },
  {
    name: 'bpy.context.selected_objects',
    short: 'context.selected_objects',
    params: [],
    insert: 'context.selected_objects',
    doc: 'Lista degli oggetti selezionati.'
  },
  {
    name: 'bpy.data.objects',
    short: 'data.objects',
    params: [],
    insert: 'data.objects',
    doc: 'Collezione oggetti per nome: bpy.data.objects["Nome"].'
  }
];

const OBJ_PROPS: CompletionItem[] = [
  { label: 'location = (x, y, z)', insertText: 'location = (0, 0, 0)', kind: 'prop', detail: 'proprietà · mm', doc: 'Assegna posizione (no parentesi). Es: obj.location = (10, 0, 0)' },
  { label: 'location.x', insertText: 'location.x = 0', kind: 'prop', detail: 'proprietà · mm', doc: 'Modifica solo X (anche .y o .z).' },
  { label: 'rotation_euler = (rx, ry, rz)', insertText: 'rotation_euler = (0, 0, 0)', kind: 'prop', detail: 'proprietà · rad', doc: 'Assegna rotazione in radianti (es. math.radians(45)).' },
  { label: 'scale = (sx, sy, sz)', insertText: 'scale = (1, 1, 1)', kind: 'prop', detail: 'proprietà · ×', doc: 'Assegna scala X/Y/Z.' },
  { label: 'name = "..."', insertText: 'name = "Oggetto"', kind: 'prop', detail: 'proprietà · str', doc: 'Rinomina l’oggetto.' },
  { label: 'hide_set(True)', insertText: 'hide_set(True)', kind: 'prop', detail: 'metodo', doc: 'Nasconde (True) o mostra (False) l’oggetto.' },
  { label: 'select_set(True)', insertText: 'select_set(True)', kind: 'prop', detail: 'metodo', doc: 'Seleziona (True) o deseleziona (False) l’oggetto.' }
];

const FEATURE_SNIPPETS: CompletionItem[] = [
  {
    label: 'hole',
    insertText: '{"kind": "hole", "x": 0, "y": 0, "diameter": 3.2, "through": True, "depth": 2}',
    kind: 'feat',
    detail: 'Foro Ø 3.2',
    doc: 'Foro circolare dall’alto (passante o cieco).'
  },
  {
    label: 'pocket',
    insertText: '{"kind": "pocket", "x": 0, "y": 0, "width": 8, "length": 6, "depth": 1, "through": False}',
    kind: 'feat',
    detail: 'Tasca / guida',
    doc: 'Scavo rettangolare dall’alto.'
  },
  {
    label: 'boss',
    insertText: '{"kind": "boss", "x": 0, "y": 0, "diameter": 7, "height": 4}',
    kind: 'feat',
    detail: 'Supporto',
    doc: 'Colonnina o borchia cilindrica in rilievo.'
  },
  {
    label: 'box_add',
    insertText: '{"kind": "box_add", "x": 0, "y": 0, "z": 0, "width": 4, "length": 4, "height": 2}',
    kind: 'feat',
    detail: 'Aggiungi XYZ',
    doc: 'Aggiunge un blocco 3D senza alterare il solido base.'
  },
  {
    label: 'box_cut',
    insertText: '{"kind": "box_cut", "x": 0, "y": 0, "z": 0, "width": 4, "length": 4, "height": 2}',
    kind: 'feat',
    detail: 'Taglio XYZ',
    doc: 'Sottrae un volume rettangolare 3D.'
  },
  {
    label: 'fillet',
    insertText: '{"kind": "fillet", "radius": 1, "edges": "vertical"}',
    kind: 'feat',
    detail: 'Raccordo',
    doc: 'Arrotonda gli spigoli (vertical, top, bottom, all).'
  },
  {
    label: 'chamfer',
    insertText: '{"kind": "chamfer", "distance": 0.5, "edges": "top"}',
    kind: 'feat',
    detail: 'Smusso',
    doc: 'Smussa gli spigoli selezionati.'
  },
  {
    label: 'shell',
    insertText: '{"kind": "shell", "thickness": 1, "opening": "+Z"}',
    kind: 'feat',
    detail: 'Svuotamento',
    doc: 'Svuota il solido lasciando pareti dello spessore indicato.'
  },
  {
    label: 'shaft_bore',
    insertText: '{"kind": "shaft_bore", "shape": "d", "x": 0, "y": 0, "diameter": 5, "flat_depth": 1, "clearance": 0, "angle": 0}',
    kind: 'feat',
    detail: 'Foro albero',
    doc: 'Sede per albero sagomato (round, d, double_d, hex, keyed, spline).'
  },
  {
    label: 'thread_cut',
    insertText: '{"kind": "thread_cut", "diameter": 6, "pitch": 3, "thread_depth": 0.8, "thread_profile": "triangle", "clearance": 0.25}',
    kind: 'feat',
    detail: 'Filetto int.',
    doc: 'Filettatura interna sperimentale su asse Z.'
  }
];

const PROFILE_SNIPPETS: CompletionItem[] = [
  {
    label: 'rectangle',
    insertText: '{"kind": "rectangle", "x": 0, "y": 0, "width": 30, "length": 20}',
    kind: 'snip',
    detail: 'Profilo rett.',
    doc: 'Profilo rettangolare quotato sul piano XY.'
  },
  {
    label: 'circle',
    insertText: '{"kind": "circle", "x": 0, "y": 0, "radius": 10}',
    kind: 'snip',
    detail: 'Profilo cerchio',
    doc: 'Profilo circolare esatto sul piano XY.'
  }
];

const ALL_FN_MAP = new Map<string, FnDoc>();
for (const f of [...CAD_FUNCTIONS, ...BPY_ENTRIES]) {
  ALL_FN_MAP.set(f.name, f);
}

const PY_KEYWORDS = new Set([
  'import',
  'from',
  'as',
  'def',
  'return',
  'for',
  'in',
  'if',
  'elif',
  'else',
  'True',
  'False',
  'None',
  'and',
  'or',
  'not',
  'print',
  'range',
  'len',
  'with',
  'try',
  'except',
  'class',
  'pass'
]);

const RESERVED_IDENTIFIERS = new Set(['cad', 'bpy', 'math', ...PY_KEYWORDS]);

function parseParamName(param: string): string {
  const clean = param.replace(/^\*+/, '');
  const eq = clean.indexOf('=');
  return eq === -1 ? clean : clean.slice(0, eq);
}

function findActiveCall(code: string, cursor: number): { name: string; activeParam: number } | null {
  const limit = Math.max(0, Math.min(cursor, code.length));
  const stack: { name: string; commas: number }[] = [];
  let i = 0;
  let inStr: string | null = null;

  while (i < limit) {
    const ch = code[i];
    if (inStr) {
      if (ch === '\\') {
        i += 2;
        continue;
      }
      if (ch === inStr) inStr = null;
      i++;
      continue;
    }
    if (ch === '#') {
      const nl = code.indexOf('\n', i);
      if (nl === -1 || nl >= limit) break;
      i = nl + 1;
      continue;
    }
    if (ch === '"' || ch === "'") {
      inStr = ch;
      i++;
      continue;
    }
    if (ch === '(') {
      const before = code.slice(0, i);
      const m = before.match(/([a-zA-Z_][\w.]*)\s*$/);
      stack.push({ name: m ? m[1] : '', commas: 0 });
    } else if (ch === ')') {
      if (stack.length > 0) stack.pop();
    } else if (ch === ',' && stack.length > 0) {
      stack[stack.length - 1].commas += 1;
    }
    i++;
  }

  for (let s = stack.length - 1; s >= 0; s--) {
    const frame = stack[s];
    if (ALL_FN_MAP.has(frame.name)) {
      return { name: frame.name, activeParam: frame.commas };
    }
  }
  return null;
}

export function getCallSignatureHint(code: string, cursor: number): CallHint | null {
  const active = findActiveCall(code, cursor);
  if (!active) return null;
  const fn = ALL_FN_MAP.get(active.name);
  if (!fn || !fn.params.length) return null;
  const clamped = Math.min(active.activeParam, fn.params.length - 1);
  return {
    name: fn.name,
    signature: `${fn.name}(${fn.params.join(', ')})`,
    doc: fn.doc,
    activeParam: clamped,
    params: fn.params
  };
}

function rankMatch(label: string, query: string): number {
  if (!query) return 0;
  const low = label.toLowerCase();
  const q = query.toLowerCase();
  if (low === q) return 0;
  if (low.startsWith(q)) return 1;
  if (low.includes(q)) return 2;
  return 99;
}

function collectScriptVars(code: string): string[] {
  const seen = new Set<string>();
  const re = /^[ \t]*([a-zA-Z_]\w*)\s*=/gm;
  let m: RegExpExecArray | null;
  while ((m = re.exec(code))) {
    const name = m[1];
    if (!RESERVED_IDENTIFIERS.has(name)) {
      seen.add(name);
    }
  }
  return [...seen];
}

function isInsideFeaturesList(code: string, cursor: number): boolean {
  const before = code.slice(0, cursor);
  const idx = before.lastIndexOf('features');
  if (idx === -1) return false;
  const tail = before.slice(idx);
  const openBracket = tail.indexOf('[');
  if (openBracket === -1) return false;
  let depth = 0;
  for (let i = openBracket; i < tail.length; i++) {
    if (tail[i] === '[') depth++;
    else if (tail[i] === ']') depth--;
  }
  return depth > 0;
}

export function getCompletions(
  code: string,
  cursor: number,
  sceneObjects: SceneObjectRef[] = []
): { items: CompletionItem[]; replaceStart: number; replaceEnd: number } {
  const pos = Math.max(0, Math.min(cursor, code.length));
  const before = code.slice(0, pos);

  const filterSort = (candidates: CompletionItem[], query: string, replaceStart: number) => {
    const ranked = candidates
      .map((item, idx) => ({ item, idx, rank: rankMatch(item.label, query) }))
      .filter((x) => x.rank < 99)
      .sort((a, b) => a.rank - b.rank || a.idx - b.idx)
      .slice(0, 12)
      .map((x) => x.item);
    return { items: ranked, replaceStart, replaceEnd: pos };
  };

  // Inside "kind": "..." string literal
  const kindMatch = before.match(/"kind"\s*:\s*"([a-zA-Z_]*)$/);
  if (kindMatch) {
    const query = kindMatch[1];
    const start = pos - query.length;
    const allKinds = [...FEATURE_SNIPPETS, ...PROFILE_SNIPPETS].map((s) => ({
      label: s.label,
      insertText: s.label,
      kind: s.kind,
      detail: s.detail,
      doc: s.doc
    }));
    return filterSort(allKinds, query, start);
  }

  // Namespace: cad.xxx
  const cadMatch = before.match(/\bcad\.([a-zA-Z0-9_]*)$/);
  if (cadMatch) {
    const query = cadMatch[1];
    const items: CompletionItem[] = CAD_FUNCTIONS.map((f) => ({
      label: f.short,
      insertText: f.insert,
      kind: 'fn',
      detail: `(${f.params.slice(0, 3).join(', ')}${f.params.length > 3 ? ', …' : ''})`,
      doc: f.doc,
      cursorOffset: f.cursorOffset
    }));
    return filterSort(items, query, pos - query.length);
  }

  // Namespace: bpy.xxx
  const bpyMatch = before.match(/\bbpy\.([a-zA-Z0-9_.]*)$/);
  if (bpyMatch) {
    const query = bpyMatch[1];
    const items: CompletionItem[] = BPY_ENTRIES.map((f) => ({
      label: f.short,
      insertText: f.insert,
      kind: f.params.length ? 'fn' : 'prop',
      detail: f.params.length ? `(${f.params.slice(0, 2).join(', ')})` : 'proprietà',
      doc: f.doc
    }));
    return filterSort(items, query, pos - query.length);
  }

  // Object attribute/method: obj_1.xxx
  const propMatch = before.match(/\b([a-zA-Z_]\w*)\.([a-zA-Z0-9_]*)$/);
  if (propMatch && propMatch[1] !== 'cad' && propMatch[1] !== 'bpy') {
    const query = propMatch[2];
    return filterSort(OBJ_PROPS, query, pos - query.length);
  }

  // Generic word token
  const wordMatch = before.match(/([a-zA-Z_][a-zA-Z0-9_]*)$/);
  const query = wordMatch ? wordMatch[1] : '';
  const replaceStart = pos - query.length;
  const candidates: CompletionItem[] = [];

  // Inside features=[ ... ] list
  if (isInsideFeaturesList(code, pos)) {
    candidates.push(...FEATURE_SNIPPETS);
  }

  // Named parameters when inside a known call
  const hint = getCallSignatureHint(code, pos);
  if (hint) {
    for (const p of hint.params) {
      if (p.startsWith('**')) continue;
      const pname = parseParamName(p);
      candidates.push({
        label: `${pname}=`,
        insertText: `${pname}=`,
        kind: 'param',
        detail: p,
        doc: `Parametro di ${hint.name}`
      });
    }
  }

  // Namespaces & top-level helpers
  candidates.push(
    { label: 'cad', insertText: 'cad.', kind: 'fn', detail: 'API Forma', doc: 'Funzioni CAD: box, parametric, subtract, modular_nest…' },
    { label: 'bpy', insertText: 'bpy.', kind: 'fn', detail: 'compat. Blender', doc: 'Primitive mesh, context.object e data.objects.' }
  );

  // Script variables
  for (const v of collectScriptVars(code)) {
    candidates.push({
      label: v,
      insertText: v,
      kind: 'obj',
      detail: 'variabile script',
      doc: 'Oggetto o variabile definita in questo script.'
    });
  }

  // Real scene objects
  for (const o of sceneObjects) {
    const safeName = o.name.replace(/"/g, '\\"');
    candidates.push({
      label: o.name,
      insertText: `bpy.data.objects["${safeName}"]`,
      kind: 'obj',
      detail: `scena · ${o.type}`,
      doc: `Riferimento all’oggetto "${o.name}" presente nella scena 3D.`
    });
  }

  // Useful snippets when empty or matching
  candidates.push(...PROFILE_SNIPPETS);
  if (!isInsideFeaturesList(code, pos)) {
    candidates.push(...FEATURE_SNIPPETS);
  }

  return filterSort(candidates, query, replaceStart);
}

export function applyCompletion(
  code: string,
  _cursor: number,
  item: CompletionItem,
  replaceStart: number,
  replaceEnd: number
): { code: string; cursor: number } {
  const start = Math.max(0, Math.min(replaceStart, code.length));
  const end = Math.max(start, Math.min(replaceEnd, code.length));
  const nextCode = code.slice(0, start) + item.insertText + code.slice(end);
  const nextCursor =
    typeof item.cursorOffset === 'number'
      ? start + item.cursorOffset
      : start + item.insertText.length;
  return { code: nextCode, cursor: nextCursor };
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

const TOKEN_RE =
  /(#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|\b[a-zA-Z_]\w*\b)/g;

export function highlightPython(code: string): string {
  let out = '';
  let last = 0;
  TOKEN_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = TOKEN_RE.exec(code))) {
    if (m.index > last) {
      out += escapeHtml(code.slice(last, m.index));
    }
    const tok = m[0];
    const esc = escapeHtml(tok);
    if (tok.startsWith('#')) {
      out += `<span class="py-cmt">${esc}</span>`;
    } else if (tok.startsWith('"') || tok.startsWith("'")) {
      out += `<span class="py-str">${esc}</span>`;
    } else if (/^\d/.test(tok)) {
      out += `<span class="py-num">${esc}</span>`;
    } else if (PY_KEYWORDS.has(tok)) {
      out += `<span class="py-kw">${esc}</span>`;
    } else if (tok === 'cad' || tok === 'bpy' || tok === 'math') {
      out += `<span class="py-ns">${esc}</span>`;
    } else {
      out += esc;
    }
    last = m.index + tok.length;
  }
  if (last < code.length) {
    out += escapeHtml(code.slice(last));
  }
  return out;
}
