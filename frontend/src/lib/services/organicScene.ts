/** Azioni condivise (banco Organic e Studio3D) per i modelli GLB in scena: un solo punto, niente copie. */
import {api} from '$lib/services/api';
import type {Project} from '$lib/models/project';
import type {OrganicAsset} from '$lib/models/organic';
import {addPlacement, placements, replacePlacement} from '$lib/editor/organicPlacements';

/** Crea il posizionamento (validato dal backend sull'archivio) e restituisce il progetto aggiornato. */
export async function placeAsset(project: Project, assetId: string): Promise<Project> {
  const placement = await api.organicPlacementCreate(project.id, assetId);
  return addPlacement(project, placement);
}

/** Versioni derivate (scavate) dell'asset mostrato da un posizionamento, la più recente per ultima. */
export async function dugVersions(project: Project, placementId: string): Promise<OrganicAsset[]> {
  const pl = placements(project).find((p) => p.id === placementId);
  return pl ? api.organicPlacementVersions(project.id, pl.asset_id) : [];
}

/** Passa esplicitamente a una versione derivata; il backend accetta solo discendenti. */
export async function switchToVersion(project: Project, placementId: string, assetId: string): Promise<Project> {
  const updated = await api.organicPlacementSwitch(project.id, placementId, assetId);
  return replacePlacement(project, updated);
}
