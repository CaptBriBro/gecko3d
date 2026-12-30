// Transient 3D overlays on the main viewport (e.g. the run simulator animation).
// The Studio viewport registers its scene here (Viewport prop `overlayHost`); tools add a
// THREE.Group and per-frame callbacks without touching project objects or the mesh list.
import type * as THREE from 'three';

export interface OverlayHost {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  /** OrbitControls (target is a Vector3) */
  controls: { target: THREE.Vector3; update(): void; enabled: boolean };
  dom: HTMLElement;
}

type FrameHook = (dt: number) => void;

let host: OverlayHost | null = null;
const listeners = new Set<(h: OverlayHost | null) => void>();
const hooks = new Set<FrameHook>();

export function registerOverlayHost(h: OverlayHost): () => void {
  host = h;
  for (const l of listeners) l(h);
  return () => {
    if (host === h) {
      host = null;
      for (const l of listeners) l(null);
    }
  };
}

export function overlayHost(): OverlayHost | null {
  return host;
}

/** Called now and whenever the host appears / disappears. Returns an unsubscribe. */
export function watchOverlayHost(cb: (h: OverlayHost | null) => void): () => void {
  listeners.add(cb);
  cb(host);
  return () => listeners.delete(cb);
}

/** Per-frame callback run by the host render loop (dt in seconds). */
export function onOverlayFrame(cb: FrameHook): () => void {
  hooks.add(cb);
  return () => hooks.delete(cb);
}

let last = 0;
export function runOverlayFrame(now = performance.now()) {
  const dt = last ? Math.min(0.1, (now - last) / 1000) : 0;
  last = now;
  for (const h of hooks) {
    try {
      h(dt);
    } catch (e) {
      console.error(e);
    }
  }
}
