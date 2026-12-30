// Three.js layer of the run simulator: centreline with problem zones, animated vehicles,
// optional track meshes. Transient: lives in its own THREE.Group, never touches project
// objects; `dispose()` frees everything.
import * as THREE from 'three';
import type { Mesh } from '$lib/models/project';
import {
  SEVERITY_COLOR,
  issueSegments,
  pointAtLength,
  polylineLengths,
  type InterpolatedFrame,
  type SimResult,
  type TrackSegment
} from '$lib/editor/trackSim';

export type FollowMode = 'off' | 'chase' | 'onboard';

function meshObject(m: Mesh, opacity = 1): THREE.Mesh | null {
  if (!m.vertices || !m.triangles) return null;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(m.vertices.flat(), 3));
  g.setIndex(m.triangles.flat());
  g.computeVertexNormals();
  const trans = opacity < 0.99;
  const mat = new THREE.MeshStandardMaterial({
    color: m.color,
    roughness: 0.6,
    metalness: 0.1,
    side: THREE.DoubleSide,
    transparent: trans,
    opacity,
    depthWrite: !trans
  });
  return new THREE.Mesh(g, mat);
}

function disposeTree(o: THREE.Object3D) {
  o.traverse((c) => {
    if (c instanceof THREE.Mesh || c instanceof THREE.Line) {
      c.geometry.dispose();
      const m = c.material as THREE.Material | THREE.Material[];
      (Array.isArray(m) ? m : [m]).forEach((x) => x.dispose());
    }
  });
}

export class TrackSimLayer {
  readonly group = new THREE.Group();
  private cars: THREE.Group[] = [];
  private trackGroup = new THREE.Group();
  private zoneGroup = new THREE.Group();
  private marker: THREE.Mesh;
  private lengths: number[];
  private segments: TrackSegment[];
  private camTarget = new THREE.Vector3();
  private camPos = new THREE.Vector3();
  private hasCam = false;

  constructor(private result: SimResult) {
    this.group.name = 'track-sim-layer';
    this.group.renderOrder = 5;
    const pts = result.centerline.map((p) => new THREE.Vector3(p[0], p[1], p[2]));
    this.lengths = polylineLengths(result.centerline);
    // centreline: always visible, light
    const line = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(result.closed && pts.length ? [...pts, pts[0]] : pts),
      new THREE.LineBasicMaterial({ color: 0x9ad1ff, transparent: true, opacity: 0.85, depthTest: false })
    );
    line.renderOrder = 20;
    this.group.add(line, this.trackGroup, this.zoneGroup);
    this.segments = issueSegments(result.issues, result.length, result.closed);
    this.buildZones();
    for (const car of result.vehicle.cars) {
      const g = new THREE.Group();
      g.name = car.label;
      this.cars.push(g);
      this.group.add(g);
    }
    this.marker = new THREE.Mesh(
      new THREE.SphereGeometry(4, 16, 12),
      new THREE.MeshBasicMaterial({ color: 0xffe08a, depthTest: false, transparent: true, opacity: 0.9 })
    );
    this.marker.renderOrder = 22;
    this.marker.visible = false;
    this.group.add(this.marker);
  }

  /** Red / amber tubes over the zones with problems (seen through the track). */
  private buildZones() {
    disposeTree(this.zoneGroup);
    this.zoneGroup.clear();
    const c = this.result.centerline;
    for (const seg of this.segments) {
      const n = Math.max(2, Math.ceil((seg.to - seg.from) / 4));
      const pts: THREE.Vector3[] = [];
      for (let k = 0; k <= n; k++) {
        const p = pointAtLength(c, this.lengths, seg.from + ((seg.to - seg.from) * k) / n, this.result.closed);
        pts.push(new THREE.Vector3(p[0], p[1], p[2] + 1));
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const tube = new THREE.Mesh(
        new THREE.TubeGeometry(curve, Math.max(4, n * 2), 3.2, 8, false),
        new THREE.MeshBasicMaterial({ color: SEVERITY_COLOR[seg.severity], transparent: true, opacity: 0.55, depthTest: false })
      );
      tube.renderOrder = 21;
      this.zoneGroup.add(tube);
    }
  }

  setVehicleMeshes(meshes: Mesh[]) {
    const byId = new Map(meshes.map((m) => [m.id, m]));
    this.result.vehicle.cars.forEach((car, k) => {
      const g = this.cars[k];
      disposeTree(g);
      g.clear();
      for (const id of car.part_ids) {
        const m = byId.get(id);
        const o = m && meshObject(m);
        if (o) g.add(o);
      }
    });
  }

  setTrackMeshes(meshes: Mesh[], opacity = 1) {
    disposeTree(this.trackGroup);
    this.trackGroup.clear();
    for (const m of meshes) {
      const o = meshObject(m, opacity);
      if (o) this.trackGroup.add(o);
    }
  }

  set trackVisible(v: boolean) {
    this.trackGroup.visible = v;
  }

  get hasTrack() {
    return this.trackGroup.children.length > 0;
  }

  /** Pose the cars of ``frame``. */
  update(frame: InterpolatedFrame | null) {
    if (!frame) return;
    frame.cars.forEach((c, k) => {
      const g = this.cars[k];
      if (!g) return;
      g.position.set(c.p[0], c.p[1], c.p[2]);
      g.quaternion.set(c.q[0], c.q[1], c.q[2], c.q[3]);
    });
  }

  /** Highlight a point of the track (issue click). */
  mark(trackS: number | null) {
    if (trackS == null) {
      this.marker.visible = false;
      return;
    }
    const p = pointAtLength(this.result.centerline, this.lengths, trackS, this.result.closed);
    this.marker.position.set(p[0], p[1], p[2] + 6);
    this.marker.visible = true;
  }

  /** Chase / onboard camera following the lead car (smoothed). */
  follow(camera: THREE.PerspectiveCamera, controls: { target: THREE.Vector3; update(): void } | null, mode: FollowMode, frame: InterpolatedFrame | null, dt = 1 / 60) {
    if (mode === 'off' || !frame || !frame.cars.length) {
      this.hasCam = false;
      return;
    }
    const lead = frame.cars[0];
    const car = this.result.vehicle.cars[0];
    const q = new THREE.Quaternion(lead.q[0], lead.q[1], lead.q[2], lead.q[3]);
    const fwd = new THREE.Vector3(1, 0, 0).applyQuaternion(q);
    const up = new THREE.Vector3(0, 0, 1).applyQuaternion(q);
    const p = new THREE.Vector3(...lead.p);
    const len = Math.max(40, car?.length ?? 60);
    let pos: THREE.Vector3;
    let tgt: THREE.Vector3;
    if (mode === 'chase') {
      const flatUp = new THREE.Vector3(0, 0, 1);
      pos = p.clone().addScaledVector(fwd, -len * 2.6).addScaledVector(flatUp, len * 1.3);
      tgt = p.clone().addScaledVector(fwd, len * 0.6).addScaledVector(up, 15);
    } else {
      pos = p.clone().addScaledVector(fwd, (car?.front ?? 0) - 6).addScaledVector(up, 55);
      tgt = pos.clone().addScaledVector(fwd, 120).addScaledVector(up, -12);
    }
    const k = this.hasCam ? 1 - Math.exp(-dt * (mode === 'onboard' ? 20 : 6)) : 1;
    this.camPos.lerp(pos, k);
    this.camTarget.lerp(tgt, k);
    if (!this.hasCam) {
      this.camPos.copy(pos);
      this.camTarget.copy(tgt);
    }
    this.hasCam = true;
    camera.position.copy(this.camPos);
    if (mode === 'onboard') camera.up.copy(up);
    else camera.up.set(0, 0, 1);
    if (controls) {
      controls.target.copy(this.camTarget);
    }
    camera.lookAt(this.camTarget);
  }

  /** Bounding box of the circuit (for framing the view). */
  bounds(): THREE.Box3 {
    const b = new THREE.Box3();
    for (const p of this.result.centerline) b.expandByPoint(new THREE.Vector3(p[0], p[1], p[2]));
    return b;
  }

  dispose() {
    this.group.parent?.remove(this.group);
    disposeTree(this.group);
    this.group.clear();
  }
}
