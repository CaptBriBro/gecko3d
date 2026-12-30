// Pure operations on a terrarium command: add, stack, reorder and remove modules,
// devices and shelves. No geometry here: sizes and checks come from the backend.
import type {
  TerrariumCatalog,
  TerrariumCommand,
  TerrariumDevice,
  TerrariumEquipment,
  TerrariumModule,
  TerrariumModuleKind,
  TerrariumSideId,
  TerrariumTub
} from '../models/terrarium';

const copy = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

export function emptyCommand(catalog: TerrariumCatalog, modules: TerrariumModule[] = []): TerrariumCommand {
  return { kind: 'terrarium', frame: copy(catalog.defaults.frame), stack: copy(catalog.defaults.stack), modules: copy(modules), opening: 0, layout: 'assembly' };
}

/** A design saved by an earlier version, with the options added since at their default. */
export function completeCommand(catalog: TerrariumCatalog, saved: TerrariumCommand): TerrariumCommand {
  const c = copy(saved);
  c.modules = c.modules.map((m) => {
    const base = moduleDef(catalog, m.kind).defaults;
    const sides = Object.fromEntries(Object.entries(m.sides).map(([k, s]) => [k, { ...copy(catalog.defaults.side), ...s }])) as TerrariumModule['sides'];
    return { ...m, sides, tub: m.tub ?? null, low_shelf: m.low_shelf ?? base.low_shelf, feet: m.feet ?? base.feet, feet_height: m.feet_height ?? base.feet_height };
  });
  return c;
}

export function moduleDef(catalog: TerrariumCatalog, kind: TerrariumModuleKind) {
  return catalog.modules.find((m) => m.id === kind) ?? catalog.modules[0];
}

export function moduleName(catalog: TerrariumCatalog, m: TerrariumModule): string {
  return m.label || moduleDef(catalog, m.kind).label;
}

/** First free id "m1", "m2"… */
export function nextModuleId(modules: TerrariumModule[]): string {
  const used = new Set(modules.map((m) => m.id));
  let n = modules.length + 1;
  while (used.has(`m${n}`)) n++;
  return `m${n}`;
}

/** Sides closed by the frame of a component: low rings have only a top. */
export function editableSides(catalog: TerrariumCatalog, kind: TerrariumModuleKind): TerrariumSideId[] {
  const def = moduleDef(catalog, kind);
  if (!def.features.includes('sides')) return [];
  if (!def.rails.includes('bottom')) return ['top'];
  const all: TerrariumSideId[] = ['front', 'left', 'right', 'back', 'top', 'bottom'];
  return def.features.includes('drawers') ? all.filter((s) => s !== 'front') : all;
}

export function childrenOf(modules: TerrariumModule[], id: string): TerrariumModule[] {
  return modules.filter((m) => m.on === id);
}

/** Module new pieces are laid on: the last one nothing stands on yet. */
export function topModule(modules: TerrariumModule[]): TerrariumModule | null {
  return [...modules].reverse().find((m) => !childrenOf(modules, m.id).length) ?? null;
}

/** Lay `m` on `on` and lift onto it whatever stood there: a piece is inserted, never overlapped. */
function insertOn(modules: TerrariumModule[], m: TerrariumModule, on: string | null): TerrariumModule[] {
  return sortStack([...modules.map((x) => (on && x.on === on ? { ...x, on: m.id } : x)), { ...m, on }]);
}

/** New component on `on` (null = on the floor, beside the others), as wide as what carries it. */
export function addModule(catalog: TerrariumCatalog, modules: TerrariumModule[], kind: TerrariumModuleKind, on: string | null): TerrariumModule[] {
  const m = copy(moduleDef(catalog, kind).defaults);
  m.id = nextModuleId(modules);
  const base = modules.find((x) => x.id === on);
  const like = base ?? modules[0];
  if (like) {
    m.width = like.width;
    m.depth = like.depth;
    m.equipment = spreadDevices(catalog, m);
  }
  return insertOn(modules, m, base?.id ?? null);
}

/** Starting devices side by side in the width of the module; those that do not fit are left out. */
function spreadDevices(catalog: TerrariumCatalog, m: TerrariumModule): TerrariumEquipment[] {
  const sized = m.equipment.map((e) => ({ e, w: deviceSize(catalog, e)[0] }));
  const room = m.width - 2 * WIDE_POST;
  while (sized.length && sized.reduce((n, d) => n + d.w + 10, 10) > room) sized.pop();
  const gap = (room - sized.reduce((n, d) => n + d.w, 0)) / (sized.length + 1);
  let at = -room / 2;
  return sized.map(({ e, w }) => {
    const x = Math.round(at + gap + w / 2);
    at += gap + w;
    return { ...e, x };
  });
}

/** Copy of a module right above the original. */
export function duplicateModule(modules: TerrariumModule[], id: string): TerrariumModule[] {
  const src = modules.find((m) => m.id === id);
  if (!src) return modules;
  const twin = { ...copy(src), id: nextModuleId(modules), label: src.label ? `${src.label} (copia)`.slice(0, 60) : '', align_x: 'center' as const, align_y: 'center' as const, offset_x: 0, offset_y: 0 };
  return insertOn(modules, twin, src.id);
}

/** Remove a module; what stood on it comes down onto what carried it. */
export function removeModule(modules: TerrariumModule[], id: string): TerrariumModule[] {
  const gone = modules.find((m) => m.id === id);
  if (!gone || modules.length < 2) return modules;
  return sortStack(modules.filter((m) => m.id !== id).map((m) => (m.on === id ? { ...m, on: gone.on } : m)));
}

/** What belongs to a place of the pile and not to the piece standing there. */
const footprint = (m: TerrariumModule) => ({ width: m.width, depth: m.depth, align_x: m.align_x, align_y: m.align_y, offset_x: m.offset_x, offset_y: m.offset_y });

const TUB_SIDES = ['front', 'right', 'left', 'back'] as const;
const NAMES = { front: 'davanti', right: 'a destra', left: 'a sinistra', back: 'dietro' };
const passes = (m: TerrariumModule, s: TerrariumTub['pull']) => ['open', 'door', 'double_door'].includes(m.sides[s].fill) && m.sides[s].band !== 'below' && (s !== 'front' || !m.lip_height);
/** A sliding tub in the module. The side it leaves by is made to let it pass (hinged door, no front board); `said` tells what changed. */
export function withTub(catalog: TerrariumCatalog, m: TerrariumModule, change: Partial<TerrariumTub> = {}): { patch: Partial<TerrariumModule>; said: string } {
  const fresh = { ...copy(catalog.defaults.tub), height: Math.min(catalog.defaults.tub.height, Math.max(40, Math.round(m.height / 3))) };
  const tub: TerrariumTub = { ...(m.tub ?? { ...fresh, pull: TUB_SIDES.find((s) => passes(m, s)) ?? 'front' }), ...change };
  // guides under the rim are held by the walls beside the tub: panes that move leave no room for them
  const beside = tub.pull === 'left' || tub.pull === 'right' ? (['front', 'back'] as const) : (['left', 'right'] as const);
  const onFloor = !change.guides && tub.guides !== 'floor' && beside.some((s) => ['sliding', 'door', 'double_door'].includes(m.sides[s].fill));
  if (onFloor) tub.guides = 'floor';
  const how = onFloor ? 'Le guide sono sul fondo, perché di fianco ci sono vetri che si aprono.' : '';
  if (passes(m, tub.pull)) return { patch: { tub }, said: how };
  const side = { ...m.sides[tub.pull] }, said: string[] = [], patch: Partial<TerrariumModule> = { tub };
  if (!['open', 'door', 'double_door'].includes(side.fill)) {
    // the door keeps the pane the side had
    side.pane = side.fill === 'sliding' ? side.pane : side.fill === 'acrylic' || side.fill === 'mesh' || side.fill === 'wood' ? side.fill : 'glass';
    side.framed = true;
    side.fill = (tub.pull === 'left' || tub.pull === 'right' ? m.depth : m.width) > 700 ? 'double_door' : 'door';
    said.push(side.fill === 'door' ? 'è diventata un’anta a battente' : 'ha due ante a battente');
  }
  if (side.band === 'below') {
    side.band = 'none';
    said.push('non ha più la fascia bassa');
  }
  if (tub.pull === 'front' && m.lip_height) {
    patch.lip_height = 0;
    said.push('non ha più il frontalino');
  }
  patch.sides = { ...copy(m.sides), [tub.pull]: side };
  return { patch, said: `Per farla uscire, la parete ${NAMES[tub.pull]} ${said.join(' e ')}.${how && ` ${how}`}` };
}

/** Swap a module with the one below (-1) or above (+1): each takes the footprint of its new place, so the pile keeps its shape. */
export function moveModule(modules: TerrariumModule[], id: string, dir: -1 | 1): TerrariumModule[] {
  const me = modules.find((m) => m.id === id);
  if (!me) return modules;
  const upper = dir > 0 ? childrenOf(modules, id)[0] : me;
  const lower = dir > 0 ? me : modules.find((m) => m.id === me.on);
  if (!upper || !lower) return modules;
  return sortStack(
    modules.map((m) => {
      if (m.id === upper.id) return { ...m, ...footprint(lower), on: lower.on };
      if (m.id === lower.id) return { ...m, ...footprint(upper), on: upper.id };
      if (m.on === upper.id) return { ...m, on: lower.id };
      if (m.on === lower.id) return { ...m, on: upper.id };
      return m;
    })
  );
}

/** Modules `id` may stand on: everything that does not already stand on it. */
export function possibleSupports(modules: TerrariumModule[], id: string): TerrariumModule[] {
  const above = new Set([id]);
  for (const m of sortStack(modules)) if (m.on && above.has(m.on)) above.add(m.id);
  return modules.filter((m) => !above.has(m.id));
}

export function setSupport(modules: TerrariumModule[], id: string, on: string | null): TerrariumModule[] {
  if (on && !possibleSupports(modules, id).some((m) => m.id === on)) return modules;
  return sortStack(modules.map((m) => (m.id === id ? { ...m, on } : m)));
}

/** Supports before what they carry, as the backend requires; otherwise the order is kept. */
export function sortStack(modules: TerrariumModule[]): TerrariumModule[] {
  const out: TerrariumModule[] = [];
  const left = [...modules];
  while (left.length) {
    const i = left.findIndex((m) => !m.on || out.some((o) => o.id === m.on));
    if (i < 0) return [...out, ...left.map((m) => ({ ...m, on: null }))];
    out.push(...left.splice(i, 1));
  }
  return out;
}

/** Same width / depth for the whole tower a module belongs to. */
export function alignSizes(modules: TerrariumModule[], id: string): TerrariumModule[] {
  const src = modules.find((m) => m.id === id);
  return src ? modules.map((m) => ({ ...m, width: src.width, depth: src.depth, offset_x: 0, offset_y: 0 })) : modules;
}

// ------------------------------------------------------------- devices
export function deviceGroups(catalog: TerrariumCatalog): { group: string; devices: TerrariumDevice[] }[] {
  const out: { group: string; devices: TerrariumDevice[] }[] = [];
  for (const d of catalog.devices) {
    const g = out.find((x) => x.group === d.group);
    if (g) g.devices.push(d);
    else out.push({ group: d.group, devices: [d] });
  }
  return out;
}

/** Surfaces of this module a device can be fixed to. */
export function availableMounts(m: TerrariumModule, d: TerrariumDevice) {
  const panels = ['wood', 'glass', 'acrylic', 'mesh'];
  const fixed = (s: 'back' | 'left' | 'right' | 'bottom') => panels.includes(m.sides[s].fill) || (m.sides[s].band !== 'none' && panels.includes(m.sides[s].band_fill));
  return d.mounts.filter((k) => {
    if (k === 'shelf') return m.kind === 'habitat' && m.shelves.length > 0;
    if (k === 'floor') return fixed('bottom') || (m.kind === 'electronics' && m.electronics.plate) || (m.kind === 'legs' && m.low_shelf > 0);
    return k === 'ceiling' || fixed(k);
  });
}

const WIDE_POST = 40;

/** Length and width of a device as mounted (after its own sizes and the quarter turn). */
export function deviceSize(catalog: TerrariumCatalog, e: TerrariumEquipment): [number, number] {
  const d = catalog.devices.find((x) => x.id === e.type);
  const width = (e.width || d?.size[1] || 10) + (d?.rim ?? 0);
  const length = d?.spot ? width : e.length || d?.size[0] || 10;
  return e.turned ? [width, length] : [length, width];
}

/** The same device moved to the nearest place of its surface not taken by another one (unchanged when full). */
export function freeSpot(catalog: TerrariumCatalog, m: TerrariumModule, e: TerrariumEquipment, post: number): TerrariumEquipment {
  const others = m.equipment.filter((o) => o.mount === e.mount && (e.mount !== 'shelf' || o.shelf === e.shelf));
  const [l, w] = deviceSize(catalog, e);
  const wall = e.mount === 'left' || e.mount === 'right';
  const shelf = e.mount === 'shelf' ? m.shelves[e.shelf - 1] : null;
  const ru = ((shelf?.width || (wall ? m.depth : m.width) - 2 * post) - l) / 2;
  const rv = ((shelf?.depth || (wall || e.mount === 'back' ? m.height - 2 * WIDE_POST : m.depth - 2 * post)) - w) / 2 - 5;
  // devices on the ceiling hang from bars 30 mm wide: another row needs another bar
  const apart = (o: TerrariumEquipment, x: number, y: number) => {
    const [ol, ow] = deviceSize(catalog, o);
    const row = e.mount === 'ceiling' && o.y !== y ? 32 : 0;
    return Math.abs(o.y - y) >= Math.max((ow + w) / 2 + 6, row) || (!row && Math.abs(o.x - x) >= (ol + l) / 2 + 6);
  };
  const steps = (r: number) => {
    const out = [0];
    for (let k = 5; k <= r; k += 5) out.push(k, -k);
    return out;
  };
  let best: { x: number; y: number; far: number } | null = null;
  for (const dy of steps(2 * Math.max(0, rv)))
    for (const dx of steps(2 * Math.max(0, ru))) {
      const x = e.x + dx;
      const y = e.y + dy;
      const far = Math.hypot(dx, dy);
      if (Math.abs(x) > ru || Math.abs(y) > rv || (best && far >= best.far) || !others.every((o) => apart(o, x, y))) continue;
      best = { x, y, far };
    }
  return best ? { ...e, x: best.x, y: best.y } : e;
}

/** New device on the first usable surface, short enough for the module; null when nothing can hold it. */
export function newDevice(catalog: TerrariumCatalog, m: TerrariumModule, d: TerrariumDevice, post: number): TerrariumEquipment | null {
  const mount = availableMounts(m, d)[0];
  if (!mount) return null;
  const room = (mount === 'left' || mount === 'right' ? m.depth : m.width) - 2 * post - 10;
  const length = !d.spot && d.size[0] > room ? Math.max(20, Math.floor(room)) : 0;
  return freeSpot(catalog, m, { type: d.id, label: '', mount, shelf: 1, x: 0, y: 0, turned: false, length, width: 0, height: 0, cable_hole: true }, post);
}

/** Joint allowed by the material: keep the current one, else the first the material accepts. */
export function jointFor(catalog: TerrariumCatalog, material: string, joint: string): string {
  const allowed = catalog.materials.find((m) => m.id === material)?.joints ?? [];
  return allowed.includes(joint) ? joint : (allowed[0] ?? joint);
}
