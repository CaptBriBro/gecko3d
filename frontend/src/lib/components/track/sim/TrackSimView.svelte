<script lang="ts">
  // Small self-contained 3D view for the run simulator (used when the main viewport is
  // hidden, e.g. full-screen builder, or on request).
  import { onMount } from 'svelte';
  import * as THREE from 'three';
  import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
  import type { TrackSimLayer } from './trackSimLayer';

  let {
    layer,
    height = 300,
    onFrame,
    onReady
  }: {
    layer: TrackSimLayer | null;
    height?: number;
    onFrame: (dt: number, camera: THREE.PerspectiveCamera, controls: OrbitControls) => void;
    onReady?: (camera: THREE.PerspectiveCamera, controls: OrbitControls) => void;
  } = $props();

  let host: HTMLDivElement;
  let scene: THREE.Scene | null = null;
  let camera: THREE.PerspectiveCamera;
  let controls: OrbitControls;
  let attached: TrackSimLayer | null = null;
  let error = $state('');

  function fit() {
    if (!attached || !camera) return;
    const b = attached.bounds();
    if (b.isEmpty()) return;
    const c = b.getCenter(new THREE.Vector3());
    const d = Math.max(b.getSize(new THREE.Vector3()).length(), 100);
    controls.target.copy(c);
    camera.position.copy(c).add(new THREE.Vector3(0.6, -0.9, 0.7).multiplyScalar(d * 0.8));
    camera.up.set(0, 0, 1);
    controls.update();
  }

  $effect(() => {
    const l = layer;
    if (!scene) return;
    if (attached && attached !== l) scene.remove(attached.group);
    if (l && attached !== l) {
      scene.add(l.group);
      attached = l;
      fit();
    } else if (!l) attached = null;
  });

  onMount(() => {
    let frame = 0;
    let last = performance.now();
    try {
      const renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
      renderer.setClearColor(0x131b25);
      host.append(renderer.domElement);
      const sc = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(45, 1, 1, 20000);
      camera.up.set(0, 0, 1);
      controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      sc.add(new THREE.HemisphereLight(0xe4f0ff, 0x596275, 2.4));
      const light = new THREE.DirectionalLight(0xffffff, 2.3);
      light.position.set(300, -400, 700);
      sc.add(light);
      const grid = new THREE.GridHelper(4000, 80, 0x3c4b5d, 0x263240);
      grid.rotation.x = Math.PI / 2;
      sc.add(grid);
      scene = sc;
      if (layer) {
        sc.add(layer.group);
        attached = layer;
        fit();
      }
      onReady?.(camera, controls);
      const resize = new ResizeObserver(() => {
        const w = host.clientWidth || 300;
        const h = host.clientHeight || height;
        renderer.setSize(w, h, false);
        renderer.domElement.style.width = '100%';
        renderer.domElement.style.height = '100%';
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
      });
      resize.observe(host);
      const tick = (now: number) => {
        frame = requestAnimationFrame(tick);
        const dt = Math.min(0.1, (now - last) / 1000);
        last = now;
        onFrame(dt, camera, controls);
        controls.update();
        renderer.render(sc, camera);
      };
      frame = requestAnimationFrame(tick);
      return () => {
        cancelAnimationFrame(frame);
        resize.disconnect();
        if (attached) sc.remove(attached.group);
        controls.dispose();
        renderer.dispose();
        renderer.domElement.remove();
        scene = null;
      };
    } catch (e) {
      error = String(e);
    }
  });
</script>

<div class="tsv" style="height:{height}px" bind:this={host}>
  {#if error}<p class="tsv-err">Vista 3D non disponibile: {error}</p>{/if}
  <button type="button" class="mini tsv-fit" onclick={fit} title="Inquadra tutto il circuito">Inquadra</button>
</div>

<style>
  .tsv {
    position: relative;
    width: 100%;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid #2a3e52;
    background: #131b25;
  }
  .tsv-fit {
    position: absolute;
    top: 6px;
    right: 6px;
  }
  .tsv-err {
    color: #ffd0d3;
    font-size: 11px;
    padding: 8px;
  }
</style>
