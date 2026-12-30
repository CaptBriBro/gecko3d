// The piece held by the mouse, drawn over the scene.
import * as THREE from 'three';
import type { Mesh, Vec3 } from '$lib/models/project';
import type { Target } from '$lib/editor/scenePlacing';
import type { OverlayHost } from '../viewportOverlay';

const TINT = { ok: 0x000000, near: 0x6b4a00, bad: 0x8a0f0f };
export interface Pointed { point: Vec3; id: string }

export class MouseGhost {
  #group = new THREE.Group();
  #inner = new THREE.Group();
  #materials: THREE.MeshStandardMaterial[] = [];
  #ray = new THREE.Raycaster();
  constructor(private host: OverlayHost) {
    this.#group.name = 'mouse-ghost';
    this.#group.visible = false;
    this.#group.add(this.#inner);
    host.scene.add(this.#group);
  }

  set(meshes: Mesh[], from: Vec3) {
    this.#clear();
    this.#inner.position.set(-from[0], -from[1], -from[2]);
    for (const m of meshes) {
      if (!m.vertices?.length || !m.triangles?.length) continue;
      const g = new THREE.BufferGeometry();
      const at = new Float32Array(m.triangles.length * 9);
      let i = 0;
      for (const t of m.triangles) for (const v of t) { const p = m.vertices[v]; at[i++] = p[0]; at[i++] = p[1]; at[i++] = p[2]; }
      g.setAttribute('position', new THREE.BufferAttribute(at, 3));
      g.computeVertexNormals();
      const material = new THREE.MeshStandardMaterial({ color: m.color, transparent: true, opacity: Math.min(0.82, m.opacity ?? 1), roughness: 0.8, side: THREE.DoubleSide });
      this.#materials.push(material);
      this.#inner.add(new THREE.Mesh(g, material));
    }
  }

  show(t: Target | null) {
    this.#group.visible = !!t;
    if (!t) return;
    this.#group.position.set(...t.to);
    this.#group.rotation.z = (t.turn * Math.PI) / 180;
    for (const m of this.#materials) m.emissive.setHex(TINT[t.state]);
  }

  /** The surface facing up under the pointer: a part of the scene, otherwise the floor. */
  pointed(clientX: number, clientY: number, skip: ReadonlySet<string>): Pointed | null {
    const r = this.host.dom.getBoundingClientRect();
    if (clientX < r.left || clientX > r.right || clientY < r.top || clientY > r.bottom) return null;
    this.#ray.setFromCamera(new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, (-(clientY - r.top) / r.height) * 2 + 1), this.host.camera);
    const solid: THREE.Object3D[] = [];
    this.host.scene.traverseVisible((o) => {
      const id = o.userData.id;
      if (o instanceof THREE.Mesh && typeof id === 'string' && !skip.has(id.split('::')[0])) solid.push(o);
    });
    for (const h of this.#ray.intersectObjects(solid, false)) {
      if (!h.face || h.face.normal.clone().transformDirection(h.object.matrixWorld).z < 0.35) continue;
      return { point: h.point.toArray() as Vec3, id: String(h.object.userData.id).split('::')[0] };
    }
    const floor = this.#ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), 0), new THREE.Vector3());
    return floor && floor.length() < 4000 ? { point: floor.toArray() as Vec3, id: '' } : null;
  }

  #clear() {
    for (const o of [...this.#inner.children]) { this.#inner.remove(o); (o as THREE.Mesh).geometry.dispose(); }
    for (const m of this.#materials) m.dispose();
    this.#materials = [];
  }
  dispose() { this.#clear(); this.host.scene.remove(this.#group); }
}
