import type { CadObject, Vec3 } from '../models/project';

export interface CadGroupEntry {
  kind: 'group';
  groupId: string;
  label: string;
  parts: CadObject[];
  allVisible: boolean;
  anyHidden: boolean;
  isExploded: boolean;
  allPrintable: boolean;
}

export interface CadSingleEntry {
  kind: 'single';
  obj: CadObject;
}

export type SceneEntry = CadGroupEntry | CadSingleEntry;

const RECIPE_LABELS: Record<string, string> = {
  modular_nest: 'Formicaio modulare',
  tower_nest: 'Torre verticale',
  modular_outworld: 'Arena / Outworld',
  iris: 'Iride',
  box_closure: 'Scatola con coperchio',
  drive: 'Trasmissione',
  door_cartridge: 'Cartuccia-porta',
  tube_adapter: 'Raccordo tubo',
  sliding_hatch: 'Sportello scorrevole',
  mount_hatch: 'Sportello su piastra',
  box_portal: 'Portale',
  gasket_flange: 'Flangia guarnizione',
  vent_grille: 'Griglia ventilazione',
  retaining_frame: 'Telaio ritegno',
  modular_track: 'Pezzo di pista',
  track_layout: 'Circuito',
  track_support: 'Sostegno pista',
  track_vehicle: 'Veicolo pista',
  castle_brick: 'Mattoni di pietra',
  castle_structure: 'Struttura del castello',
  castle_layout: 'Castello',
  robot: 'Robot',
  terrarium: 'Terrario',
  scenery: 'Paesaggio'
};

export function getGroupKey(obj: Pick<CadObject, 'mechanical_group' | 'generated_group'>): string | null {
  if (obj.mechanical_group) return `mech:${obj.mechanical_group}`;
  if (obj.generated_group) return `gen:${obj.generated_group}`;
  return null;
}

const SCENERY_LABELS: Record<string, string> = {
  hill: 'Collina', cave: 'Grotta', tree: 'Albero', paving: 'Pavimento', bench: 'Panchina', lamp: 'Lampione', fountain: 'Fontana', village: 'Piazza', sample: 'Provino incastri', prop: 'Pezzo a tema'
};

export function getGroupLabel(parts: CadObject[]): string {
  const first = parts[0];
  if (!first) return 'Gruppo';
  if (first.generated_group === 'enclosure') return 'Contenitore elettronico';
  const recipeKind = (first.mechanical_recipe as { kind?: string } | undefined)?.kind;
  // a themed piece is called by its own name
  if (recipeKind === 'scenery' && (first.mechanical_recipe as { element?: string }).element === 'prop') return first.name.split(' · ')[0];
  if (recipeKind === 'scenery') return SCENERY_LABELS[String((first.mechanical_recipe as { element?: string }).element)] ?? RECIPE_LABELS.scenery;
  if (recipeKind && RECIPE_LABELS[recipeKind]) return RECIPE_LABELS[recipeKind];
  const sep = first.name.indexOf(' · ');
  if (sep > 0) return first.name.slice(0, sep);
  return first.name;
}

function posDist(a: Vec3, b: Vec3): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

export function isGroupExploded(parts: CadObject[]): boolean {
  return parts.some((p) => {
    const pose = p.assembly_pose;
    return Boolean(pose && posDist(p.position, pose.position) > 0.5);
  });
}

export function groupCadObjects(objects: CadObject[], printIds: string[] = []): SceneEntry[] {
  const counts = new Map<string, number>();
  for (const o of objects) {
    const k = getGroupKey(o);
    if (k) counts.set(k, (counts.get(k) ?? 0) + 1);
  }
  const printSet = new Set(printIds);
  const entries: SceneEntry[] = [];
  const emittedGroups = new Map<string, CadGroupEntry>();

  for (const o of objects) {
    const k = getGroupKey(o);
    if (!k || (counts.get(k) ?? 0) < 2) {
      entries.push({ kind: 'single', obj: o });
      continue;
    }
    let g = emittedGroups.get(k);
    if (!g) {
      g = {
        kind: 'group',
        groupId: k,
        label: '',
        parts: [],
        allVisible: true,
        anyHidden: false,
        isExploded: false,
        allPrintable: true
      };
      emittedGroups.set(k, g);
      entries.push(g);
    }
    g.parts.push(o);
  }

  for (const g of emittedGroups.values()) {
    g.label = getGroupLabel(g.parts);
    g.allVisible = g.parts.every((p) => p.visible);
    g.anyHidden = g.parts.some((p) => !p.visible);
    g.isExploded = isGroupExploded(g.parts);
    g.allPrintable = g.parts.every((p) => printSet.has(p.id));
  }
  return entries;
}

function estimatePartSpread(p: CadObject): number {
  const role = (p.mechanical_role ?? p.generated_role ?? '').toLowerCase();
  if (role.includes('opaque')) return 48;
  if (role.includes('panel') || role.includes('lid')) return 28;
  if (role.includes('gate') || role.includes('door')) return 36;
  if (role.includes('stop') || role.includes('keeper') || role.includes('spacer')) return 22;
  return 0;
}

export function explodeGroupObjects(objects: CadObject[], groupId: string): CadObject[] {
  const members = objects.filter((o) => getGroupKey(o) === groupId);
  if (members.length < 2) return objects;

  const isIris = members.some((m) => (m.mechanical_recipe as { kind?: string } | undefined)?.kind === 'iris');
  // Base center from original assembly poses when available.
  const basePos = (m: CadObject): Vec3 => m.assembly_pose?.position ?? m.position;
  const cx = members.reduce((s, m) => s + basePos(m)[0], 0) / members.length;
  const cy = members.reduce((s, m) => s + basePos(m)[1], 0) / members.length;
  const cz = members.reduce((s, m) => s + basePos(m)[2], 0) / members.length;

  // Sort by base Z so vertical layers never collide when exploded.
  const sortedByZ = [...members].sort((a, b) => basePos(a)[2] - basePos(b)[2]);
  const zIndex = new Map<string, number>();
  sortedByZ.forEach((m, i) => zIndex.set(m.id, i));

  return objects.map((o) => {
    if (getGroupKey(o) !== groupId) return o;
    const savedPose = o.assembly_pose ?? {
      position: [...o.position] as Vec3,
      rotation: [...o.rotation] as Vec3
    };
    const bp = savedPose.position;
    let dx = 0;
    let dy = 0;
    let dz = 0;

    if (isIris) {
      const idx = zIndex.get(o.id) ?? 0;
      const role = (o.mechanical_role ?? '').toLowerCase();
      if (role.includes('blade') || role.includes('pin') || role.includes('spacer')) {
        const vx = bp[0] - cx;
        const vy = bp[1] - cy;
        const len = Math.hypot(vx, vy) || 1;
        dx = (vx / len) * 20;
        dy = (vy / len) * 20;
        dz = 18 + (idx % 4) * 3;
      } else {
        dz = Math.max(0, idx * 4.5);
      }
    } else {
      const roleSpread = estimatePartSpread(o);
      if (roleSpread > 0) {
        dz = roleSpread;
        const role = (o.mechanical_role ?? '').toLowerCase();
        if (role.includes('gate_left')) dx = -16;
        else if (role.includes('gate_right')) dx = 16;
      } else {
        const idx = zIndex.get(o.id) ?? 0;
        if (idx > 0) {
          const vx = bp[0] - cx;
          const vy = bp[1] - cy;
          const dist = Math.hypot(vx, vy);
          if (dist > 2) {
            dx = (vx / dist) * 14;
            dy = (vy / dist) * 14;
          }
          dz = idx * 24 + (bp[2] - cz) * 0.2;
        }
      }
    }

    return {
      ...o,
      assembly_pose: savedPose,
      position: [
        Number((bp[0] + dx).toFixed(2)),
        Number((bp[1] + dy).toFixed(2)),
        Number((bp[2] + dz).toFixed(2))
      ]
    };
  });
}

export function reassembleGroupObjects(objects: CadObject[], groupId: string): CadObject[] {
  return objects.map((o) => {
    if (getGroupKey(o) !== groupId || !o.assembly_pose) return o;
    return {
      ...o,
      position: [...o.assembly_pose.position] as Vec3,
      rotation: [...o.assembly_pose.rotation] as Vec3
    };
  });
}

export function toggleGroupVisibility(objects: CadObject[], groupId: string): CadObject[] {
  const members = objects.filter((o) => getGroupKey(o) === groupId);
  const nextVisible = members.some((m) => !m.visible);
  return objects.map((o) => (getGroupKey(o) === groupId ? { ...o, visible: nextVisible } : o));
}

/**
 * Readable label for a generated castle stone (keys castle_role / castle_variant
 * set by the brick generator), e.g. "Merlo · variante 2"; null for other parts.
 */
export function castlePartLabel(o: Pick<CadObject, 'name' | 'castle_brick' | 'castle_variant' | 'castle_role'>): string | null {
  if (!o.castle_brick && !o.castle_role) return null;
  const role = (o.castle_role ?? o.name).replace(/\s+\d+$/, '').trim() || o.name;
  return typeof o.castle_variant === 'number' ? `${role} · variante ${o.castle_variant + 1}` : role;
}
