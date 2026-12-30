/** Operazioni immutabili su Project.organic_placements (modelli GLB in scena), per undo/redo di Studio3D. */
import type {OrganicPlacement, Project} from '../models/project';

type Vec3 = [number, number, number];
const MAX = 32;

export function placements(p: Project): OrganicPlacement[] {
  return p.organic_placements ?? [];
}

export function addPlacement(p: Project, placement: OrganicPlacement): Project {
  if (placements(p).length >= MAX) throw Error('Massimo 32 modelli 3D in scena');
  if (placements(p).some((x) => x.id === placement.id)) throw Error('Modello già in scena');
  return {...p, organic_placements: [...placements(p), placement]};
}

export function replacePlacement(p: Project, placement: OrganicPlacement): Project {
  if (!placements(p).some((x) => x.id === placement.id)) throw Error('Modello 3D non presente nella scena');
  return {...p, organic_placements: placements(p).map((x) => (x.id === placement.id ? placement : x))};
}

const clampRot = (v: number) => {
  const r = ((((v + 180) % 360) + 360) % 360) - 180;
  return Math.abs(r) < 1e-9 ? 0 : r;
};

export function movePlacement(p: Project, id: string, location: Vec3, rotation?: Vec3): Project {
  const cur = placements(p).find((x) => x.id === id);
  if (!cur) throw Error('Modello 3D non presente nella scena');
  if (location.some((v) => !Number.isFinite(v) || Math.abs(v) > 100000)) throw Error('Posizione fuori limite');
  const rot = (rotation ?? cur.rotation).map(clampRot) as Vec3;
  return replacePlacement(p, {...cur, location: [...location] as Vec3, rotation: rot});
}

export function removePlacement(p: Project, id: string): Project {
  return {...p, organic_placements: placements(p).filter((x) => x.id !== id)};
}

export function toggleVisible(p: Project, id: string): Project {
  const cur = placements(p).find((x) => x.id === id);
  return cur ? replacePlacement(p, {...cur, visible: !cur.visible}) : p;
}

/** Id usato dal Viewport per distinguere i GLB dai solidi CAD. */
export const GLB_PREFIX = 'glb:';
export const glbViewportId = (placementId: string) => GLB_PREFIX + placementId;
export const placementIdFromViewport = (id: string) => (id.startsWith(GLB_PREFIX) ? id.slice(GLB_PREFIX.length) : null);
