// One scenery design turned into parts and their 3D: used by the panel, the mouse and the ready scenarios.
import { api } from '../services/api';
import type { CadObject, Mesh, Project } from '../models/project';
import type { SceneryCommand } from '../models/scenery';
import type { ProgressJob } from '../workflow/progressLoader';

export interface Built { objects: CadObject[]; meshes: Mesh[]; divided: string[] }

export async function sceneryObjects(project: Project, command: SceneryCommand, job: ProgressJob, span: [number, number]): Promise<Pick<Built, 'objects' | 'divided'>> {
  // the existing scene is not needed: send it empty
  const r = await api.mechanical({ ...project, cad_objects: [] }, command, job.call(span));
  const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
  return { objects: r.objects.filter((o) => keep.has(o.id)), divided: r.warnings.filter((n) => n.includes(': diviso in ')) };
}

export async function sceneryBuild(project: Project, command: SceneryCommand, job: ProgressJob): Promise<Built> {
  const { objects, divided } = await sceneryObjects(project, command, job, [0, 0.8]);
  const m = await api.mesh(objects, false, job.call([0.8, 1]));
  if (m.errors.length) throw Error(m.errors.join('; '));
  const clear = new Map(objects.map((o) => [o.id, o.see_through]));
  return { objects, divided, meshes: m.meshes.filter((x) => clear.has(x.id)).map((x) => ({ ...x, opacity: clear.get(x.id) ?? 1 })) };
}
