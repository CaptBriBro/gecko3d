/** Parts of the circuit in the 3D scene: simple models that light up, turn and show text while the
 *  program runs. Only visual: never part of the project's solids, of prints or of exports. */
import * as THREE from 'three';
import type { OverlayHost } from '../viewportOverlay';
import type { DevicePose, DeviceState, DeviceStates, ParamValue, VisualKind } from '$lib/models/firmware';
import type { Vec3 } from '$lib/models/project';
import { LIT_KINDS, averageColor, displayDots, glow, seen, strongest } from '$lib/editor/firmwarePlan';
import { box, put, rod, std } from './meshKit';
import { buildBoard } from './boardModel';
import { buildBattery, buildModule } from './moduleModel';
import { buildPropMotor, buildServo, buildStepper, type Shape } from './motorModel';

export interface LayerDevice {
  id: string;
  label: string;
  kind: VisualKind;
  /** catalogue model, to draw a known board as it really looks */
  model?: string;
  /** values of the part (a battery's capacity…) */
  params?: Record<string, ParamValue>;
  /** measures of the real part that shape the model (servo ears, shaft offset…) */
  shape?: Shape | null;
  color: string;
  size: Vec3;
  pose: DevicePose | null;
  /** place on the bench when it has no pose yet */
  bench: Vec3;
}

const MAX_LIGHTS = 8;
const Z = new THREE.Vector3(0, 0, 1);
const mm = (v: number, min: number) => Math.max(min, v || 0);

type Lit = THREE.MeshStandardMaterial;
interface Model {
  group: THREE.Group;
  kind: VisualKind;
  size: Vec3;
  /** materials that shine with the part's colour, one per pixel for strips */
  glass: Lit[];
  halos: THREE.Sprite[];
  turning?: THREE.Object3D;
  mark?: THREE.Object3D;
  screen?: { texture: THREE.CanvasTexture; canvas: HTMLCanvasElement; bits: string };
  rpm: number;
  /** colour of the pilot light when the part is powered (a board's power LED) */
  power?: string;
  /** a board's own LED, driven by its GPIO */
  user?: { material: Lit; halo: THREE.Sprite; color: string };
  /** LEDs of a module, each lit when the part reports its colour */
  leds?: { material: Lit; halo: THREE.Sprite; color: string; power?: boolean }[];
}
interface Borrowed { mesh: THREE.Mesh; color: THREE.Color; intensity: number }

let haloMap: THREE.Texture | null = null;
function haloTexture() {
  if (haloMap) return haloMap;
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  const r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, 'rgba(255,255,255,1)');
  r.addColorStop(0.18, 'rgba(255,255,255,.55)');
  r.addColorStop(0.5, 'rgba(255,255,255,.13)');
  r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r;
  g.fillRect(0, 0, 128, 128);
  haloMap = new THREE.CanvasTexture(c);
  return haloMap;
}

function glowSprite(parent: THREE.Object3D, size: number, x: number, y: number, z: number) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTexture(), blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, opacity: 0 }));
  s.scale.set(size, size, 1);
  s.position.set(x, y, z);
  s.visible = false;
  s.raycast = () => {};
  parent.add(s);
  return s;
}
function halo(m: Model, parent: THREE.Object3D, size: number, z: number, x = 0) {
  m.halos.push(glowSprite(parent, size, x, 0, z));
}

/** Model resting on z = 0 and looking up. */
function build(d: LayerDevice, pixels: number): Model {
  const group = new THREE.Group();
  const m: Model = { group, kind: d.kind, size: d.size, glass: [], halos: [], rpm: 0 };
  const [w, l, h] = [mm(d.size[0], 2), mm(d.size[1], 2), mm(d.size[2], 1)];
  const shine = (color: string, opacity = 0.82) => {
    const g = std(color, { transparent: opacity < 1, opacity, roughness: 0.2, emissive: '#000000' });
    m.glass.push(g);
    return g;
  };
  if (d.kind === 'led' || d.kind === 'rgb') {
    const r = Math.min(w, l) / 2, body = Math.max(0.5, h - r);
    const g = shine(d.kind === 'rgb' ? '#eef3f7' : d.color);
    put(group, rod(r * 1.16, h * 0.12), g, 0, 0, h * 0.06);
    put(group, rod(r, body), g, 0, 0, body / 2);
    const dome = new THREE.SphereGeometry(r, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2);
    dome.rotateX(Math.PI / 2);
    put(group, dome, g, 0, 0, body);
    halo(m, group, r * 14, body);
  } else if (d.kind === 'pixel_strip') {
    const n = Math.max(1, Math.min(300, pixels));
    put(group, box(w, l, 0.6), std('#1d2227'), 0, 0, 0.3);
    const side = Math.min(5, l * 0.6, (w / n) * 0.75);
    for (let i = 0; i < n; i++) {
      const x = -w / 2 + (w / n) * (i + 0.5);
      put(group, box(side, side, 1.4), shine('#f4f6f8', 1), x, 0, 1.3);
      if (n <= 60) halo(m, group, side * 6, 2.2, x);
    }
  } else if (d.kind === 'lamp') {
    if (Math.max(w, l) > 2.5 * Math.min(w, l)) {
      const along = w >= l, r = Math.min(w, l) / 2, len = Math.max(w, l);
      const tube = new THREE.CylinderGeometry(r * 0.85, r * 0.85, len * 0.94, 20);
      if (along) tube.rotateZ(Math.PI / 2);
      put(group, tube, shine(d.color || '#f4f7e8', 1), 0, 0, r);
      for (const s of [-1, 1]) {
        const cap = new THREE.CylinderGeometry(r, r, len * 0.04, 20);
        if (along) cap.rotateZ(Math.PI / 2);
        put(group, cap, std('#8c959e'), along ? s * len * 0.48 : 0, along ? 0 : s * len * 0.48, r);
      }
      halo(m, group, len * 0.9, r);
    } else {
      const r = Math.min(w, l) / 2;
      put(group, rod(r * 0.45, h * 0.35), std('#8c959e'), 0, 0, h * 0.175);
      put(group, new THREE.SphereGeometry(Math.min(r, h * 0.36), 24, 16), shine(d.color || '#fff4d8', 0.95), 0, 0, h * 0.62);
      halo(m, group, r * 7, h * 0.62);
    }
  } else if (d.kind === 'strip') {
    put(group, box(w, l, h * 0.4), std('#e8ebee'), 0, 0, h * 0.2);
    put(group, box(w * 0.98, l * 0.55, h * 0.6), shine(d.color || '#fff2b0', 1), 0, 0, h * 0.7);
    halo(m, group, Math.min(w * 0.6, 220), h);
  } else if (d.kind === 'stepper') {
    m.turning = buildStepper(group, d.model, [w, l, h], d.shape);
  } else if (d.kind === 'propeller') {
    m.turning = buildPropMotor(group, d.model, [w, l, h], d.color, d.shape);
  } else if (d.kind === 'servo') {
    m.turning = buildServo(group, [w, l, h], d.color || '#2f6fb5', d.shape, (d.model ?? '').replace(/^servo_/, '').toUpperCase() || d.label);
  } else if (d.kind === 'fan') {
    const s = Math.min(w, l);
    const ring = new THREE.TorusGeometry(s * 0.46, s * 0.04, 10, 36);
    put(group, ring, std(d.color || '#2b3036'), 0, 0, h / 2);
    for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) put(group, box(s * 0.12, s * 0.12, h), std(d.color || '#2b3036'), x * s * 0.42, y * s * 0.42, h / 2);
    const hub = new THREE.Group();
    hub.position.z = h / 2;
    put(hub, rod(s * 0.13, h * 0.8), std('#565f68'));
    for (let i = 0; i < 7; i++) {
      const arm = new THREE.Group();
      arm.rotation.z = (i / 7) * Math.PI * 2;
      put(arm, box(s * 0.3, s * 0.13, h * 0.12), std(i ? '#69747e' : '#cfd8df'), s * 0.27, 0, 0).rotation.x = 0.5;
      hub.add(arm);
    }
    group.add(hub);
    m.turning = hub;
  } else if (d.kind === 'display') {
    put(group, box(w, l, h * 0.6), std('#1b3f63'), 0, 0, h * 0.3);
    const canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 64;
    canvas.getContext('2d')!.fillRect(0, 0, 128, 64);
    const texture = new THREE.CanvasTexture(canvas);
    texture.magFilter = THREE.NearestFilter;
    texture.colorSpace = THREE.SRGBColorSpace;
    put(group, new THREE.PlaneGeometry(w * 0.86, Math.min(l * 0.7, w * 0.43)), new THREE.MeshBasicMaterial({ map: texture }), 0, 0, h * 0.6 + 0.15);
    m.screen = { texture, canvas, bits: '' };
  } else if (d.kind === 'button') {
    put(group, box(w, l, h * 0.6), std('#2b3036'), 0, 0, h * 0.3);
    m.turning = put(group, rod(Math.min(w, l) * 0.29, h * 0.4), std(d.color || '#d9534f'), 0, 0, h * 0.8);
  } else if (d.kind === 'knob') {
    put(group, box(w, l, h * 0.4), std('#3b6ea0'), 0, 0, h * 0.2);
    const k = new THREE.Group();
    k.position.z = h * 0.7;
    const r = Math.min(w, l) * 0.34;
    put(k, rod(r, h * 0.6), std('#dfe5ea'));
    put(k, box(r * 0.95, r * 0.18, h * 0.08), std('#c0392b'), r * 0.45, 0, h * 0.32);
    group.add(k);
    m.turning = k;
  } else if (d.kind === 'module') {
    m.leds = buildModule(group, d.model, [w, l, h]).leds.map((b) => ({ material: b.material, halo: glowSprite(group, b.size * 6, b.at.x, b.at.y, b.at.z), color: b.color.toLowerCase(), power: b.power }));
  } else if (d.kind === 'battery') {
    buildBattery(group, d.model, [w, l, h], d.params);
  } else if (d.kind === 'board') {
    const b = buildBoard(group, d.model, [w, l, h]);
    if (b.power) {
      m.glass.push(b.power.material);
      m.halos.push(glowSprite(group, b.power.size * 5, b.power.at.x, b.power.at.y, b.power.at.z));
      m.power = b.power.color;
    }
    if (b.user) m.user = { material: b.user.material, halo: glowSprite(group, b.user.size * 6, b.user.at.x, b.user.at.y, b.user.at.z), color: b.user.color };
  } else {
    // relays, sensors, buzzers, pumps, heaters: body plus a pilot light when it says something
    const flat = d.kind === 'sensor' || d.kind === 'relay';
    if (d.kind === 'buzzer') put(group, rod(Math.min(w, l) / 2, h), std('#22272c'), 0, 0, h / 2);
    else if (flat) {
      put(group, box(w, l, Math.min(1.6, h * 0.4)), std(d.color || '#1f5f4a'), 0, 0, Math.min(1.6, h * 0.4) / 2);
      const base = Math.min(1.6, h * 0.4), top = Math.max(0.6, h - base);
      put(group, box(w * 0.55, l * 0.45, top), std(d.kind === 'relay' ? '#2f6fb5' : '#eceff1'), 0, l * 0.1, base + top / 2);
    } else put(group, box(w, l, h), std(d.color || '#7a8690'), 0, 0, h / 2);
    if (d.kind !== 'part') {
      const r = Math.max(0.6, Math.min(w, l) * 0.05), p = Math.min(1.6, h * 0.4);
      const at = flat ? ([w * 0.38, -l * 0.3, p + r * 0.4] as const) : ([w * 0.3, 0, h + r * 0.3] as const);
      put(group, new THREE.SphereGeometry(r, 14, 10), shine('#5d666e', 1), ...at);
      halo(m, group, r * 9, at[2]);
      m.halos[0].position.x = at[0];
      m.halos[0].position.y = at[1];
    }
  }
  const cross = new THREE.Group();
  const arm = Math.max(w, l, h) * 0.9;
  for (const a of [-1, 1]) {
    const bar = put(cross, box(arm, arm * 0.13, arm * 0.13), new THREE.MeshBasicMaterial({ color: '#ff5a4d' }));
    bar.rotation.z = (a * Math.PI) / 4;
  }
  cross.position.z = h + arm * 0.12;
  cross.visible = false;
  group.add(cross);
  m.mark = cross;
  return m;
}

function free(o: THREE.Object3D) {
  o.traverse((x) => {
    if (x instanceof THREE.Mesh || x instanceof THREE.Sprite) {
      if (x instanceof THREE.Mesh) x.geometry.dispose();
      const mats = Array.isArray(x.material) ? x.material : [x.material];
      for (const m of mats) {
        const map = (m as THREE.MeshBasicMaterial).map;
        if (map && map !== haloMap) map.dispose();
        m.dispose();
      }
    }
  });
}

export class FirmwareLayer {
  private root = new THREE.Group();
  private models = new Map<string, Model & { key: string }>();
  private devices: LayerDevice[] = [];
  private lights: THREE.PointLight[] = [];
  private borrowed = new Map<string, Borrowed[]>();
  private hidden = new Set<THREE.Object3D>();
  private room = new Map<THREE.Light, number>();
  private byId = new Map<string, THREE.Mesh[]>();
  private sceneMark = '';
  private background: THREE.Scene['background'] | undefined;

  constructor(private host: OverlayHost) {
    this.root.name = 'firmware';
    host.scene.add(this.root);
  }

  /** What to show; ``running`` keeps the pool of real lights in the scene only when it is needed. */
  sync(devices: LayerDevice[], states: DeviceStates) {
    this.devices = devices;
    const seenIds = new Set<string>();
    for (const d of devices) {
      seenIds.add(d.id);
      const pixels = states[d.id]?.pixels?.length ?? 8;
      const key = JSON.stringify([d.kind, d.model ?? '', d.color, d.size, d.kind === 'pixel_strip' ? pixels : 0, d.kind === 'battery' ? d.params ?? {} : 0]);
      const old = this.models.get(d.id);
      if (old && old.key !== key) this.drop(d.id);
      if (!this.models.has(d.id)) {
        const m = { ...build(d, pixels), key };
        m.group.traverse((o) => (o.userData.firmware = d.id));
        this.root.add(m.group);
        this.models.set(d.id, m);
      }
    }
    for (const id of [...this.models.keys()]) if (!seenIds.has(id)) this.drop(id);
    this.sceneMark = '';
  }

  private drop(id: string) {
    const m = this.models.get(id);
    if (!m) return;
    this.root.remove(m.group);
    free(m.group);
    this.models.delete(id);
  }

  /** Meshes of the scene by object id; rebuilt when the viewport has redrawn them. */
  private index() {
    let mark = '';
    const groups = this.host.scene.children.filter((c) => c !== this.root && c instanceof THREE.Group);
    for (const g of groups) mark += `${g.children.length}:${g.children[0]?.id ?? 0}:${g.children[g.children.length - 1]?.id ?? 0};`;
    if (mark === this.sceneMark) return;
    this.sceneMark = mark;
    this.giveBack();
    this.byId.clear();
    for (const g of groups)
      g.traverse((o) => {
        const id = o.userData.id;
        if (!(o instanceof THREE.Mesh) || typeof id !== 'string') return;
        const base = id.split('::')[0];
        this.byId.set(base, [...(this.byId.get(base) ?? []), o]);
      });
    for (const d of this.devices) this.settle(d);
  }

  /** Put the model on its surface, on the scene part it stands for, or on the bench. */
  private settle(d: LayerDevice) {
    const m = this.models.get(d.id);
    if (!m) return;
    const own = this.byId.get(d.id) ?? [];
    const linked = d.pose?.object_id ? this.byId.get(d.pose.object_id) : undefined;
    m.group.visible = !linked;
    for (const o of own) {                 // the plain box of the 3D assembly gives way to the model
      o.visible = false;
      if (d.pose) o.layers.set(31);        // shown elsewhere: the old box must not catch clicks either
      this.hidden.add(o);
    }
    if (d.pose) {
      m.group.position.set(...d.pose.position);
      m.group.quaternion.setFromUnitVectors(Z, new THREE.Vector3(...d.pose.normal).normalize());
      m.group.quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(Z, (d.pose.spin * Math.PI) / 180));
    } else {
      m.group.position.set(...d.bench);
      m.group.quaternion.identity();
      if (own.length) {
        const b = new THREE.Box3();
        for (const o of own) b.expandByObject(o);
        const c = b.getCenter(new THREE.Vector3());
        m.group.position.set(c.x, c.y, b.min.z);
      }
    }
    m.group.updateMatrixWorld(true);
  }

  private giveBack() {
    for (const list of this.borrowed.values())
      for (const b of list) {
        const mat = b.mesh.material as Lit;
        mat.emissive?.copy(b.color);
        mat.emissiveIntensity = b.intensity;
      }
    this.borrowed.clear();
    for (const o of this.hidden) { o.visible = true; o.layers.set(0); }
    this.hidden.clear();
  }

  private lend(id: string): Borrowed[] {
    let list = this.borrowed.get(id);
    if (!list) {
      list = (this.byId.get(id) ?? []).flatMap((mesh) => {
        const mat = mesh.material as Lit;
        return mat?.emissive ? [{ mesh, color: mat.emissive.clone(), intensity: mat.emissiveIntensity }] : [];
      });
      this.borrowed.set(id, list);
    }
    return list;
  }

  setDark(dark: boolean) {
    if (dark && !this.room.size) {
      this.host.scene.traverse((o) => {
        if ((o instanceof THREE.HemisphereLight || o instanceof THREE.DirectionalLight)) this.room.set(o, o.intensity);
      });
      this.background = this.host.scene.background;
      this.host.scene.background = new THREE.Color('#05070a');
      for (const [l, i] of this.room) l.intensity = i * 0.1;
    } else if (!dark && this.room.size) {
      for (const [l, i] of this.room) l.intensity = i;
      this.room.clear();
      this.host.scene.background = this.background ?? null;
    }
  }

  frame(states: DeviceStates, dt: number, running: boolean) {
    this.index();
    const wanted: { power: number; color: string; at: THREE.Vector3; reach: number }[] = [];
    for (const d of this.devices) {
      const m = this.models.get(d.id);
      if (!m) continue;
      const s = states[d.id] as DeviceState | undefined;
      const linked = d.pose?.object_id && this.byId.get(d.pose.object_id) ? d.pose.object_id : null;
      const lit = LIT_KINDS.has(d.kind);
      let level = glow(s), color = s?.color ?? d.color ?? '#ffffff';
      if (!lit && s) { level = s.on && !s.damaged ? 1 : 0; color = d.kind === 'board' ? (m.power ?? '#4fe08a') : '#ffb347'; }
      if (s?.pixels?.length && !s.damaged) {
        const avg = averageColor(s.pixels);
        color = avg.color;
        level = s.on ? Math.max(0, Math.min(1, avg.level * (s.brightness > 0 ? 1 : 0))) : 0;
      }
      const shown = seen(level);
      if (linked) {
        for (const b of this.lend(linked)) {
          const mat = b.mesh.material as Lit;
          if (shown > 0 && (lit || running)) { mat.emissive.set(color); mat.emissiveIntensity = (lit ? 1.6 : 0.35) * shown; }
          else { mat.emissive.copy(b.color); mat.emissiveIntensity = b.intensity; }
        }
      } else {
        m.glass.forEach((g, i) => {
          const px = d.kind === 'pixel_strip' ? s?.pixels?.[i] : null;
          const c = px ? '#' + px.replace('#', '') : color;
          const k = px ? (level > 0 ? 1 : 0) : shown;
          g.emissive.set(k > 0 ? c : '#000000');
          g.emissiveIntensity = (px ? 1.7 : 1.9) * k;
          if (s?.damaged) g.color.set('#1a1512');
          else if (lit && d.kind !== 'pixel_strip') g.color.set(d.kind === 'rgb' ? '#eef3f7' : d.color || '#f4f6f8');
          const h = m.halos[i];
          if (h) {
            const on = px ? (parseInt(px.replace('#', ''), 16) ? k * 0.55 : 0) : k * (lit ? 0.9 : 0.6);
            h.visible = on > 0.01;
            const hm = h.material;
            hm.opacity = on;
            hm.color.set(c);
          }
        });
        if (m.user) {                          // the board's own LED follows its GPIO
          const u = s && s.on && !s.damaged ? seen(Math.min(1, Math.max(0, s.brightness))) : 0;
          const c = s?.color ?? m.user.color;
          m.user.material.emissive.set(u > 0 ? c : '#000000');
          m.user.material.emissiveIntensity = 2.2 * u;
          m.user.halo.visible = u > 0.01;
          m.user.halo.material.opacity = 0.75 * u;
          m.user.halo.material.color.set(c);
        }
        for (const led of m.leds ?? []) {           // a module lights the LED of the colour it reports
          const on = !!s && s.on && !s.damaged && (led.power || (s.color ?? '').toLowerCase() === led.color);
          led.material.emissive.set(on ? led.color : '#000000');
          led.material.emissiveIntensity = on ? 2.2 : 0;
          led.halo.visible = on;
          led.halo.material.opacity = on ? 0.75 : 0;
          led.halo.material.color.set(led.color);
        }
      }
      if (m.mark) m.mark.visible = !!s?.damaged && !linked;
      if (m.turning) {
        if (d.kind === 'servo' || d.kind === 'knob') m.turning.rotation.z = (((s?.angle ?? 90) - 90) * Math.PI) / 180;
        else if (d.kind === 'stepper') m.turning.rotation.z = ((s?.angle ?? 0) * Math.PI) / 180;
        else if (d.kind === 'fan' || d.kind === 'propeller') m.turning.rotation.z -= Math.min(0.9, ((s?.rpm ?? 0) / 60) * Math.PI * 2 * dt);
        else if (d.kind === 'button') m.turning.position.z = d.size[2] * (s?.on ? 0.68 : 0.8);
      }
      if (m.screen && s?.display && m.screen.bits !== s.display.bits) this.draw(m.screen, s.display);
      else if (m.screen && !s && m.screen.bits) {
        m.screen.bits = '';
        m.screen.canvas.getContext('2d')!.clearRect(0, 0, m.screen.canvas.width, m.screen.canvas.height);
        m.screen.texture.needsUpdate = true;
      }
      if (lit && level > 0) this.spots(d, m, linked, level, color, s?.pixels ?? null, wanted);
    }
    this.shine(strongest(wanted, MAX_LIGHTS), running);
  }

  /** Points the light comes from: one for a LED, up to three along a tube. */
  private spots(d: LayerDevice, m: Model, linked: string | null, level: number, color: string, pixels: string[] | null, out: { power: number; color: string; at: THREE.Vector3; reach: number }[]) {
    if (linked) {
      const b = new THREE.Box3();
      for (const o of this.byId.get(linked) ?? []) b.expandByObject(o);
      const size = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3());
      const axis = size.x >= size.y && size.x >= size.z ? 0 : size.y >= size.z ? 1 : 2;
      const long = size.getComponent(axis), n = Math.min(3, Math.max(1, Math.round(long / 160)));
      for (let i = 0; i < n; i++) {
        const at = c.clone();
        at.setComponent(axis, c.getComponent(axis) + long * ((i + 0.5) / n - 0.5));
        if (axis !== 2) at.z = b.min.z - 0.15 * long;          // lamps hang from the ceiling and light what is below
        out.push({ power: level / Math.sqrt(n), color, at, reach: Math.max(120, long * 0.6) });
      }
      return;
    }
    const reach = d.kind === 'led' || d.kind === 'rgb' ? 60 : Math.max(90, Math.max(d.size[0], d.size[1]) * 0.8);
    const up = d.size[2] * 1.5 + reach * 0.12;
    const n = pixels && pixels.length > 5 ? 3 : 1;             // a strip lights with the colour of each stretch
    for (let i = 0; i < n; i++) {
      const part = pixels ? averageColor(pixels.slice(Math.floor((i * pixels.length) / n), Math.floor(((i + 1) * pixels.length) / n))) : { color, level };
      if (part.level > 0) out.push({ power: part.level / n, color: part.color, at: m.group.localToWorld(new THREE.Vector3(d.size[0] * ((i + 0.5) / n - 0.5), 0, up)), reach });
    }
  }

  private shine(list: { power: number; color: string; at: THREE.Vector3; reach: number }[], running: boolean) {
    if (running && !this.lights.length)              // a fixed pool: adding lights later would rebuild every material
      for (let i = 0; i < MAX_LIGHTS; i++) {
        const l = new THREE.PointLight('#ffffff', 0, 0, 2);
        this.lights.push(l);
        this.root.add(l);
      }
    this.lights.forEach((l, i) => {
      const w = list[i];
      l.intensity = w ? 0.5 * w.power * w.reach * w.reach : 0;
      if (!w) return;
      l.color.set(w.color);
      l.position.copy(w.at);
    });
  }

  private draw(screen: NonNullable<Model['screen']>, d: { width: number; height: number; bits: string }) {
    const { canvas } = screen;
    if (canvas.width !== d.width || canvas.height !== d.height) { canvas.width = d.width; canvas.height = d.height; screen.texture.dispose(); }
    paintDisplay(canvas, d);
    screen.bits = d.bits;
    screen.texture.needsUpdate = true;
  }

  dispose() {
    this.giveBack();
    this.setDark(false);
    for (const id of [...this.models.keys()]) this.drop(id);
    for (const l of this.lights) l.dispose();
    this.lights = [];
    this.host.scene.remove(this.root);
  }
}

export function paintDisplay(canvas: HTMLCanvasElement, d: { width: number; height: number; bits: string }) {
  const g = canvas.getContext('2d')!;
  const img = g.createImageData(d.width, d.height);
  displayDots(d).forEach((on, i) => {
    img.data.set(on ? [143, 216, 255, 255] : [6, 10, 16, 255], i * 4);
  });
  g.putImageData(img, 0, 0);
}
