import type { CadObject, Project } from '../models/project';
import type { Feature } from '../models/parametric';

function num(v: number): string {
  if (!Number.isFinite(v)) return '0';
  const rounded = Math.round(v * 10000) / 10000;
  return Object.is(rounded, -0) ? '0' : String(rounded);
}

function tuple3(v: [number, number, number]): string {
  return `(${num(v[0])}, ${num(v[1])}, ${num(v[2])})`;
}

function pyStr(s: string): string {
  return JSON.stringify(s);
}

function pyValue(val: unknown): string {
  if (val === null || val === undefined) return 'None';
  if (typeof val === 'boolean') return val ? 'True' : 'False';
  if (typeof val === 'number') return num(val);
  if (typeof val === 'string') return pyStr(val);
  if (Array.isArray(val)) return `[${val.map(pyValue).join(', ')}]`;
  if (typeof val === 'object') {
    const entries = Object.entries(val as Record<string, unknown>)
      .filter(([, v]) => v !== undefined)
      .map(([k, v]) => `${pyStr(k)}: ${pyValue(v)}`);
    return `{${entries.join(', ')}}`;
  }
  return 'None';
}

function formatFeature(f: Feature): string {
  const { id: _id, enabled: _enabled, ...rest } = f;
  return pyValue(rest);
}

function isZeroVec(v: [number, number, number]): boolean {
  return Math.abs(v[0]) < 1e-6 && Math.abs(v[1]) < 1e-6 && Math.abs(v[2]) < 1e-6;
}

function isOneVec(v: [number, number, number]): boolean {
  return Math.abs(v[0] - 1) < 1e-6 && Math.abs(v[1] - 1) < 1e-6 && Math.abs(v[2] - 1) < 1e-6;
}

function emitObjectCreation(obj: CadObject, varName: string): string[] {
  const lines: string[] = [];
  const loc = tuple3(obj.position);
  const p = obj.params ?? {};

  if (obj.type === 'box') {
    const w = Number(p.width ?? 5);
    const d = Number(p.depth ?? 5);
    const h = Number(p.height ?? 3);
    lines.push(`${varName} = cad.box(${num(w)}, ${num(d)}, ${num(h)}, location=${loc}, name=${pyStr(obj.name)})`);
  } else if (obj.type === 'cylinder') {
    const r = Number(p.radius ?? 2);
    const h = Number(p.height ?? 4);
    lines.push(`bpy.ops.mesh.primitive_cylinder_add(radius=${num(r)}, depth=${num(h)}, location=${loc})`);
    lines.push(`${varName} = bpy.context.object`);
    lines.push(`${varName}.name = ${pyStr(obj.name)}`);
  } else if (obj.type === 'sphere') {
    const r = Number(p.radius ?? 2);
    lines.push(`bpy.ops.mesh.primitive_uv_sphere_add(radius=${num(r)}, location=${loc})`);
    lines.push(`${varName} = bpy.context.object`);
    lines.push(`${varName}.name = ${pyStr(obj.name)}`);
  } else if (obj.type === 'cone') {
    const r = Number(p.radius ?? 2);
    const h = Number(p.height ?? 4);
    lines.push(`bpy.ops.mesh.primitive_cone_add(radius1=${num(r)}, depth=${num(h)}, location=${loc})`);
    lines.push(`${varName} = bpy.context.object`);
    lines.push(`${varName}.name = ${pyStr(obj.name)}`);
  } else if (obj.type === 'line') {
    const pts = Array.isArray(p.points) ? p.points : [[0, 0, 0], [10, 0, 0]];
    lines.push(`${varName} = cad.line(${pyValue(pts)}, name=${pyStr(obj.name)})`);
    if (!isZeroVec(obj.position)) lines.push(`${varName}.location = ${loc}`);
  } else if (obj.type === 'extrusion') {
    const pts = Array.isArray(p.points) ? p.points : [[0, 0], [10, 0], [10, 10], [0, 10]];
    const h = Number(p.height ?? 2);
    lines.push(`${varName} = cad.extrude(${pyValue(pts)}, height=${num(h)}, name=${pyStr(obj.name)})`);
    if (!isZeroVec(obj.position)) lines.push(`${varName}.location = ${loc}`);
  } else if (obj.type === 'parametric' && obj.timeline) {
    const enabledFeatures = obj.timeline.features.filter((f) => f.enabled);
    lines.push(`${varName} = cad.parametric(`);
    lines.push(`    ${pyValue(obj.timeline.profile)},`);
    lines.push(`    height=${num(obj.timeline.height)},`);
    if (enabledFeatures.length) {
      lines.push(`    features=[`);
      for (const f of enabledFeatures) {
        lines.push(`        ${formatFeature(f)},`);
      }
      lines.push(`    ],`);
    }
    lines.push(`    name=${pyStr(obj.name)},`);
    lines.push(`    location=${loc},`);
    lines.push(`)`);
  } else {
    lines.push(`# Oggetto speciale non esportato come primitiva diretta: ${obj.name} (${obj.type})`);
    return lines;
  }

  if (!isZeroVec(obj.rotation)) {
    lines.push(`${varName}.rotation_euler = ${tuple3(obj.rotation)}`);
  }
  if (!isOneVec(obj.scale)) {
    lines.push(`${varName}.scale = ${tuple3(obj.scale)}`);
  }
  if (obj.color && obj.color.toLowerCase() !== '#83b2d8') {
    lines.push(`cad.color(${varName}, ${pyStr(obj.color)})`);
  }
  if (!obj.visible) {
    lines.push(`${varName}.hide_set(True)`);
  }
  return lines;
}

export function generateScenePython(project: Project): string {
  const lines: string[] = [
    `# Forma Maker Studio — Codice live della vista 3D`,
    `# Progetto: ${project.name} (unità: mm, Z ↑, rotazioni in radianti)`,
    `import bpy`,
    ``,
    `cad.clear()`,
    ``
  ];

  const varById = new Map<string, string>();
  if (!project.cad_objects.length) {
    lines.push(`# Nessun oggetto CAD presente nella scena.`);
    lines.push(`# Aggiungi un solido, un contenitore o un formicaio per vedere il codice generato.`);
  } else {
    project.cad_objects.forEach((obj, idx) => {
      const varName = `obj_${idx + 1}`;
      const supported = ['box', 'cylinder', 'sphere', 'cone', 'line', 'extrusion', 'parametric'].includes(obj.type);
      if (supported) varById.set(obj.id, varName);
      lines.push(`# ${idx + 1}. ${obj.name} (${obj.type})`);
      lines.push(...emitObjectCreation(obj, varName));
      lines.push(``);
    });

    const subtractLines: string[] = [];
    for (const obj of project.cad_objects) {
      const targetVar = varById.get(obj.id);
      if (!targetVar) continue;
      for (const cutId of obj.cuts ?? []) {
        const cutterVar = varById.get(cutId);
        if (cutterVar) subtractLines.push(`cad.subtract(${targetVar}, ${cutterVar})`);
      }
    }
    if (subtractLines.length) {
      lines.push(`# Operazioni booleane (sottrazioni)`);
      lines.push(...subtractLines);
      lines.push(``);
    }
  }

  if (project.instances.length || project.nets.length) {
    lines.push(`# Componenti elettronici nella vista (${project.instances.length} istanze, ${project.nets.length} reti)`);
    for (const inst of project.instances) {
      lines.push(`# - ${inst.label}: x=${num(inst.x)} mm, y=${num(inst.y)} mm, z=${num(inst.elevation ?? 0)} mm, rot=${inst.rotation}°`);
    }
  }

  return lines.join('\n').trimEnd() + '\n';
}

export function generateSceneJson(project: Project): string {
  const payload = {
    name: project.name,
    cad_objects: project.cad_objects,
    instances: project.instances,
    nets: project.nets,
    enclosure: project.enclosure
  };
  return JSON.stringify(payload, null, 2);
}
