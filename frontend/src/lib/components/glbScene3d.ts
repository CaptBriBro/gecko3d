/** GLB dell'archivio organico dentro la scena CAD (mm, Z in alto). Solo visualizzazione: nessuna geometria
 *  di produzione viene calcolata qui. Template caricati una volta per sha256 e condivisi fra i cloni. */
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

export type Vec3 = [number, number, number];
export interface GlbPlacementView {id: string; sha256: string; mmPerUnit: number; location: Vec3; rotation: Vec3; visible: boolean; load: () => Promise<Blob>}

const templates = new Map<string, Promise<THREE.Object3D>>();
const ready = new Map<string, THREE.Object3D>();
const MAX_TEMPLATES = 24;

function loaderManager() {
  const m = new THREE.LoadingManager();
  m.setURLModifier((url) => { if (url.startsWith('blob:') || url.startsWith('data:')) return url; throw Error('Risorsa esterna non consentita'); });
  return m;
}

/** Template pronto (sincrono) oppure null; avvia il caricamento e chiama ``onLoaded`` quando è pronto. */
export function glbTemplate(view: GlbPlacementView, onLoaded: () => void): THREE.Object3D | null {
  const hit = ready.get(view.sha256);
  if (hit) return hit;
  if (!templates.has(view.sha256)) {
    if (templates.size >= MAX_TEMPLATES) { const first = templates.keys().next().value as string; templates.delete(first); ready.delete(first); }
    const p = view.load().then(async (blob) => {
      const gltf = await new GLTFLoader(loaderManager()).parseAsync(await blob.arrayBuffer(), '');
      gltf.scene.traverse((o) => { o.userData.glbShared = true; });
      ready.set(view.sha256, gltf.scene); onLoaded(); return gltf.scene;
    });
    p.catch(() => templates.delete(view.sha256));
    templates.set(view.sha256, p);
  }
  return null;
}

/** Oggetto di scena: posizione/rotazione del posizionamento → scala mm e passaggio da Y-up (glTF) a Z-up. */
export function buildGlbObject(view: GlbPlacementView, template: THREE.Object3D): THREE.Group {
  const outer = new THREE.Group(); outer.userData.glbShared = true; outer.userData.glbRoot = view.id;
  outer.position.set(...view.location);
  outer.rotation.set(...(view.rotation.map(THREE.MathUtils.degToRad) as Vec3), 'XYZ');
  const inner = new THREE.Group(); inner.userData.glbShared = true;
  inner.rotation.x = Math.PI / 2; inner.scale.setScalar(view.mmPerUnit);
  const clone = template.clone(true);
  clone.traverse((o) => { o.userData = {...o.userData, id: view.id, glbShared: true}; });
  inner.add(clone); outer.add(inner);
  return outer;
}

/** Ingombro (mm, scena) di un modello posizionato. */
export async function glbBounds(view: GlbPlacementView): Promise<{min: Vec3; max: Vec3}> {
  const template = glbTemplate(view, () => {}) ?? await templates.get(view.sha256)!;
  const obj = buildGlbObject(view, template);
  obj.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(obj, true);
  return {min: b.min.toArray() as Vec3, max: b.max.toArray() as Vec3};
}

/** Nuova posa dopo il gizmo: traslazione semplice, rotazione composta attorno al pivot del gizmo. */
export function composeGlbTransform(location: Vec3, rotationDeg: Vec3, pivot: Vec3, translate: Vec3, rotateRad: Vec3): {location: Vec3; rotation: Vec3} {
  const delta = new THREE.Quaternion().setFromEuler(new THREE.Euler(...rotateRad, 'XYZ'));
  const old = new THREE.Quaternion().setFromEuler(new THREE.Euler(...(rotationDeg.map(THREE.MathUtils.degToRad) as Vec3), 'XYZ'));
  const p = new THREE.Vector3(...pivot);
  const loc = new THREE.Vector3(...location).sub(p).applyQuaternion(delta).add(p).add(new THREE.Vector3(...translate));
  const e = new THREE.Euler().setFromQuaternion(delta.multiply(old), 'XYZ');
  const r = (v: number) => Math.round(THREE.MathUtils.radToDeg(v) * 1e6) / 1e6;
  return {location: [loc.x, loc.y, loc.z], rotation: [r(e.x), r(e.y), r(e.z)]};
}
