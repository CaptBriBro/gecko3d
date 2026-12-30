import type { InterferenceReport } from '../models/interference';
import type { CadObject } from '../models/project';

export type LayoutMode = 'assembly' | 'exploded' | 'print' | 'open';

export interface LayoutOption {
  value: LayoutMode;
  label: string;
}

export interface IrisSliderSpec {
  key:
    | 'outer_diameter'
    | 'aperture'
    | 'blades'
    | 'plate_thickness'
    | 'blade_thickness'
    | 'pivot_diameter'
    | 'clearance'
    | 'driver_travel'
    | 'blade_swing';
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
  group: 'geometry' | 'motion';
}

export const IRIS_SLIDER_SPECS: IrisSliderSpec[] = [
  { key: 'outer_diameter', label: 'Diametro esterno', unit: 'mm', min: 30, max: 240, step: 1, group: 'geometry' },
  { key: 'aperture', label: 'Apertura nominale', unit: 'mm', min: 10, max: 160, step: 1, group: 'geometry' },
  { key: 'blades', label: 'Lamelle', unit: 'pz', min: 4, max: 10, step: 1, group: 'geometry' },
  { key: 'plate_thickness', label: 'Spessore anelli', unit: 'mm', min: 1, max: 8, step: 0.1, group: 'geometry' },
  { key: 'blade_thickness', label: 'Spessore lamelle', unit: 'mm', min: 0.5, max: 3, step: 0.1, group: 'geometry' },
  { key: 'pivot_diameter', label: 'Diametro perni', unit: 'mm', min: 1.5, max: 5, step: 0.1, group: 'geometry' },
  { key: 'clearance', label: 'Gioco radiale', unit: 'mm', min: 0.1, max: 1, step: 0.05, group: 'geometry' },
  { key: 'driver_travel', label: 'Corsa disco', unit: '°', min: 5, max: 35, step: 1, group: 'motion' },
  { key: 'blade_swing', label: 'Corsa lamella', unit: '°', min: 15, max: 75, step: 1, group: 'motion' }
];

export interface IrisDraftLike {
  outer_diameter: number;
  aperture: number;
  blades: number;
  plate_thickness: number;
  blade_thickness: number;
  pivot_diameter: number;
  clearance: number;
  driver_travel: number;
  blade_swing: number;
  drive_post_diameter?: number;
  drive_post_height?: number;
  servo_linkage?: boolean;
  servo_shaft_diameter?: number;
  servo_shaft_shape?: 'round' | 'd';
  servo_flat_depth?: number;
}

export interface InterferenceSummaryPair {
  firstName: string;
  secondName: string;
  status: 'intersection' | 'possible' | 'clearance';
  volumeMm3: number | null;
  message: string;
}

export interface InterferenceSummary {
  state: 'ok' | 'warn' | 'incomplete' | 'unknown';
  count: number;
  testedPairs: number;
  skippedCount: number;
  label: string;
  pairs: InterferenceSummaryPair[];
}

export function getLayoutOptions(kind: string): LayoutOption[] {
  switch (kind) {
    case 'iris':
    case 'box_closure':
    case 'tower_nest':
    case 'modular_nest':
    case 'door_cartridge':
    case 'modular_outworld':
    case 'box_portal':
      return [
        { value: 'assembly', label: 'Assemblato' },
        { value: 'exploded', label: 'Esploso' },
        { value: 'print', label: 'Singoli pezzi' }
      ];
    case 'drive':
    case 'tube_adapter':
      return [
        { value: 'assembly', label: 'Assemblato' },
        { value: 'print', label: 'Singoli pezzi' }
      ];
    case 'sliding_hatch':
      return [
        { value: 'assembly', label: 'Chiuso' },
        { value: 'open', label: 'Aperto' },
        { value: 'print', label: 'Singoli pezzi' }
      ];
    case 'mount_hatch':
      return [
        { value: 'assembly', label: 'Chiuso' },
        { value: 'open', label: 'Aperto' }
      ];
    default:
      return [];
  }
}

const MODIFIER_KINDS = new Set(['split', 'fastener', 'mount_hatch', 'couple_boxes']);
const HEAVY_LIVE_KINDS = new Set(['modular_nest', 'modular_outworld', 'tower_nest']);
const MEDIUM_LIVE_KINDS = new Set(['iris', 'sliding_hatch', 'door_cartridge', 'gasket_flange', 'vent_grille', 'box_closure', 'drive', 'box_portal']);

export function isModifierKind(kind: string): boolean {
  return MODIFIER_KINDS.has(kind);
}

export function supportsAutoLivePreview(kind: string): boolean {
  return !MODIFIER_KINDS.has(kind);
}

export function getLivePreviewDelay(kind: string): number {
  if (HEAVY_LIVE_KINDS.has(kind)) return 650;
  if (MEDIUM_LIVE_KINDS.has(kind)) return 450;
  return 300;
}

export function validateIrisDraft(params: IrisDraftLike): string[] {
  const issues: string[] = [];
  const r = params.outer_diameter / 2;
  const a = params.aperture / 2;
  const c = params.clearance;
  const p = params.pivot_diameter;
  const q = p / 2 + c;
  const dr = r - Math.max(2.4, 2 * c + 1.6);
  const gap = dr - a;

  if (params.outer_diameter < 30 || params.outer_diameter > 240) {
    issues.push('Diametro esterno fuori intervallo (30–240 mm).');
  }
  if (params.aperture < 10 || params.aperture > 160) {
    issues.push('Apertura nominale fuori intervallo (10–160 mm).');
  }
  if (params.blades < 4 || params.blades > 10 || !Number.isInteger(params.blades)) {
    issues.push('Numero lamelle deve essere intero tra 4 e 10.');
  }
  if (params.outer_diameter - params.aperture < 4 * p + 8) {
    const minOuter = Math.ceil(params.aperture + 4 * p + 8);
    issues.push(
      `Corona iride troppo stretta: con apertura ${params.aperture} mm e perni Ø${p} mm serve Ø esterno ≥ ${minOuter} mm.`
    );
  } else if (gap < 2 * q + 3) {
    issues.push('Corona utile insufficiente per perni e asole: aumenta il diametro esterno o riduci apertura/gioco.');
  }
  if ((params.drive_post_diameter ?? 0) > 0) {
    const postD = params.drive_post_diameter ?? 0;
    const postH = params.drive_post_height ?? 7;
    const lower = a + postD / 2 + 1;
    const upper = dr - 1 - c - postD / 2;
    if (lower > upper) {
      issues.push('Presa disco troppo grande per lo spazio disponibile sull’anello.');
    }
    if (postH <= params.plate_thickness + c) {
      issues.push(
        `Altezza presa disco (${postH} mm) deve superare spessore anelli + gioco (${(params.plate_thickness + c).toFixed(2)} mm).`
      );
    }
  }
  if (params.servo_linkage) {
    if (!(params.drive_post_diameter && params.drive_post_diameter > 0)) {
      issues.push('Azionamento servo: imposta un diametro presa disco maggiore di 0.');
    }
    if (
      params.servo_shaft_shape === 'd' &&
      (params.servo_flat_depth ?? 1) >= (params.servo_shaft_diameter ?? 4)
    ) {
      issues.push('Spianatura albero servo deve essere minore del diametro albero.');
    }
  }
  return issues;
}

export function formatMechanicalError(raw: unknown): string {
  const text = String(raw ?? '').replace(/^Error:\s*/i, '').trim();
  if (!text) return 'Errore imprevisto nel calcolo.';
  try {
    const parsed = JSON.parse(text);
    if (typeof parsed?.detail === 'string') return parsed.detail;
    if (Array.isArray(parsed?.detail) && parsed.detail.length) {
      return parsed.detail
        .map((d: { msg?: string }) => d.msg ?? JSON.stringify(d))
        .join(' · ');
    }
  } catch {
    // Plain error message.
  }
  return text;
}

export function buildPartLabels(objects: Pick<CadObject, 'id' | 'name' | 'castle_role' | 'castle_variant'>[]): Record<string, string> {
  const labels: Record<string, string> = {};
  for (const o of objects) {
    // castle stones: role + variant ("Merlo · variante 2") from the brick generator
    labels[o.id] = o.castle_role ? `${o.castle_role}${typeof o.castle_variant === 'number' ? ` · variante ${o.castle_variant + 1}` : ''}` : o.name;
  }
  return labels;
}

export function summarizeInterference(
  report: InterferenceReport | null | undefined,
  partLabels: Record<string, string> = {}
): InterferenceSummary {
  if (!report) {
    return {
      state: 'unknown',
      count: 0,
      testedPairs: 0,
      skippedCount: 0,
      label: 'Nessuna verifica',
      pairs: []
    };
  }
  const pairs: InterferenceSummaryPair[] = report.issues.map((issue) => ({
    firstName: partLabels[issue.first] ?? issue.first_name ?? issue.first,
    secondName: partLabels[issue.second] ?? issue.second_name ?? issue.second,
    status: issue.status,
    volumeMm3: issue.volume_mm3,
    message: issue.message
  }));
  const count = pairs.length;
  const testedPairs = report.tested_pairs ?? 0;
  const skippedCount = report.skipped?.length ?? 0;

  if (!report.complete) {
    return {
      state: 'incomplete',
      count,
      testedPairs,
      skippedCount,
      label: count > 0 ? `${count} collisioni · verifica incompleta` : 'Verifica incompleta',
      pairs
    };
  }
  if (count > 0) {
    return {
      state: 'warn',
      count,
      testedPairs,
      skippedCount,
      label: count === 1 ? '1 segnalazione collisione' : `${count} segnalazioni collisione`,
      pairs
    };
  }
  return {
    state: 'ok',
    count: 0,
    testedPairs,
    skippedCount,
    label: '0 collisioni nominali',
    pairs: []
  };
}

export function getIrisRoleGroup(name: string): string {
  const n = name.toLowerCase();
  if (n.includes('lamella')) return 'blades';
  if (n.includes('distanziale')) return 'spacers';
  if (n.includes('perno')) return 'pins';
  if (n.includes('servo') || n.includes('manovella') || n.includes('biella')) return 'servo';
  return 'rings';
}

export interface IrisKinematicParams {
  outer_diameter: number;
  aperture: number;
  blades: number;
  pivot_diameter: number;
  clearance: number;
  driver_travel: number;
  blade_swing: number;
}

export interface MeshLike {
  id: string;
  vertices?: number[][];
}

function rotatePointXY(x: number, y: number, cx: number, cy: number, angleRad: number): [number, number] {
  const cos = Math.cos(angleRad);
  const sin = Math.sin(angleRad);
  const dx = x - cx;
  const dy = y - cy;
  return [cx + dx * cos - dy * sin, cy + dx * sin + dy * cos];
}

/**
 * Exact rigid-body kinematics for IrisKernel.generate() in assembly/exploded layout.
 * Matches backend rotation/translation to machine precision without B-rep recomputation.
 */
export function transformIrisMeshes<T extends MeshLike>(
  meshes: T[],
  partLabels: Record<string, string>,
  params: IrisKinematicParams,
  fromU: number,
  toU: number
): T[] {
  const du = toU - fromU;
  if (Math.abs(du) < 1e-6) return meshes;

  const r = params.outer_diameter / 2;
  const a = params.aperture / 2;
  const c = params.clearance;
  const p = params.pivot_diameter;
  const q = p / 2 + c;
  const dr = r - Math.max(2.4, 2 * c + 1.6);
  const pr = (a + dr) / 2;
  const gap = dr - a;
  const d = Math.max(2 * q + 1, gap * 0.31);
  const n = params.blades;
  const pitch = (2 * Math.PI) / n;
  const travel = (params.driver_travel * Math.PI) / 180;
  const swing = (params.blade_swing * Math.PI) / 180;
  const dPhi = travel * du;
  const dTheta = swing * du;

  return meshes.map((m) => {
    const verts = m.vertices;
    if (!verts || !verts.length) return m;
    const name = (partLabels[m.id] ?? '').toLowerCase();

    if (name.includes('disco attuatore')) {
      return {
        ...m,
        vertices: verts.map(([x, y, z]) => {
          const [nx, ny] = rotatePointXY(x, y, 0, 0, dPhi);
          return [nx, ny, z];
        })
      };
    }

    const bladeMatch = name.match(/lamella\s+(\d+)/);
    if (bladeMatch) {
      const idx = Number(bladeMatch[1]) - 1;
      if (idx >= 0 && idx < n) {
        const ang = idx * pitch;
        const cx = pr * Math.cos(ang);
        const cy = pr * Math.sin(ang);
        return {
          ...m,
          vertices: verts.map(([x, y, z]) => {
            const [nx, ny] = rotatePointXY(x, y, cx, cy, dTheta);
            return [nx, ny, z];
          })
        };
      }
    }

    const followerMatch = name.match(/perno attuatore\s+(\d+)/);
    if (followerMatch) {
      const idx = Number(followerMatch[1]) - 1;
      if (idx >= 0 && idx < n) {
        const ang = idx * pitch;
        const a0 = ang + swing * fromU;
        const a1 = ang + swing * toU;
        const dfx = -d * Math.sin(a1) - -d * Math.sin(a0);
        const dfy = d * Math.cos(a1) - d * Math.cos(a0);
        return {
          ...m,
          vertices: verts.map(([x, y, z]) => [x + dfx, y + dfy, z])
        };
      }
    }

    return m;
  });
}
