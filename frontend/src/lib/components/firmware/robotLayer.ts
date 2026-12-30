/** Shows the robots of the scene in the pose their program has reached. It only moves the drawn meshes:
 *  the parts of the project stay where they are and go back in place when the program is stopped. */
import * as THREE from 'three';
import type { OverlayHost } from '../viewportOverlay';
import type { DeviceStates } from '$lib/models/firmware';
import { mul, type Rigid, type Robot } from '$lib/editor/robotMotion';

export class RobotLayer {
  host: OverlayHost | null = null;
  private robots: Robot[] = [];
  private byId = new Map<string, Robot>();
  private moved = new Set<THREE.Object3D>();
  /** the camera goes with the robot that walks */
  follow = true;
  private at: [number, number] = [0, 0];
  private gone: [number, number] = [0, 0];

  get walks() { return this.robots.some((r) => r.walks); }
  get steady() { return this.robots.every((r) => r.steady); }
  set(robots: Robot[]) {
    this.robots = robots;
    this.byId = new Map(robots.flatMap((r) => r.ids().map((id) => [id, r] as const)));
  }
  step(states: DeviceStates, ms: number) { for (const r of this.robots) r.step(states, ms); }

  private track(active: boolean) {
    const t = active ? this.robots.find((r) => r.walks)?.body.t : undefined;
    const goal: [number, number] = t ? [t[0], t[1]] : [0, 0];
    // when it is stopped the robot is back at its place, and the view gives back only what it had followed
    const d = t ? [goal[0] - this.at[0], goal[1] - this.at[1]] : [-this.gone[0], -this.gone[1]];
    this.at = goal;
    if (!this.host || (!d[0] && !d[1]) || (t && !this.follow)) return;
    this.gone = t ? [this.gone[0] + d[0], this.gone[1] + d[1]] : [0, 0];
    this.host.camera.position.x += d[0];
    this.host.camera.position.y += d[1];
    this.host.controls.target.x += d[0];
    this.host.controls.target.y += d[1];
  }

  draw(active: boolean) {
    this.track(active);
    if (!active || !this.byId.size) {
      for (const o of this.moved) { o.matrixAutoUpdate = true; o.updateMatrix(); }
      this.moved.clear();
      return;
    }
    const seen = new Set<THREE.Object3D>();
    for (const top of this.host?.scene.children ?? []) if (top.name !== 'firmware') top.traverse((o) => {
      const id = o.userData.id;
      const r = typeof id === 'string' ? this.byId.get(id) : undefined;
      if (!r) return;
      // vertices are in scene coordinates; a selected part sits in a group shifted to its centre
      const m: Rigid = mul({ r: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [o.position.x, o.position.y, o.position.z] }, r.move(id));
      o.matrixAutoUpdate = false;
      o.matrix.set(m.r[0], m.r[1], m.r[2], m.t[0], m.r[3], m.r[4], m.r[5], m.t[1], m.r[6], m.r[7], m.r[8], m.t[2], 0, 0, 0, 1);
      o.matrixWorldNeedsUpdate = true;
      seen.add(o);
    });
    this.moved = seen;
  }
}
