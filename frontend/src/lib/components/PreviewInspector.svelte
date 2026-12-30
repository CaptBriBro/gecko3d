<script lang="ts">
  import type { FaceHit } from '$lib/models/face';
  import type { Mesh, Vec3 } from '$lib/models/project';
  import Viewport from './Viewport.svelte';

  let {
    meshes = [],
    partLabels = {},
    movableId = '',
    explodeDir = [0, 0, 1] as Vec3,
    explodeMm = 0,
    maxExplode = 40,
    title = 'Anteprima 3D',
    height = 240,
    showExplodeSlider = true,
    forcedOpacities = {},
    facePickActive = false,
    onFacePick
  }: {
    meshes: Mesh[];
    partLabels?: Record<string, string>;
    movableId?: string;
    explodeDir?: Vec3;
    explodeMm?: number;
    maxExplode?: number;
    title?: string;
    height?: number;
    showExplodeSlider?: boolean;
    forcedOpacities?: Record<string, number>;
    facePickActive?: boolean;
    onFacePick?: (hit: FaceHit) => void;
  } = $props();

  let expanded = $state(false);
  let selectedKey = $state('');
  let dragEnabled = $state(false);
  let hiddenKeys = $state<Set<string>>(new Set());
  let opacities = $state<Record<string, number>>({});
  let offsets = $state<Record<string, Vec3>>({});
  let currentExplode = $state(0);
  let initializedExplode = false;

  $effect(() => {
    if (!initializedExplode) {
      initializedExplode = true;
      currentExplode = explodeMm;
    }
  });

  // Compute stable keys per part (label + occurrence) so hide/transparency/offsets persist
  // even when live previews regenerate fresh UUIDs on every parameter change.
  let parts = $derived.by(() => {
    const seen = new Set<string>();
    const labelCounts = new Map<string, number>();
    const out: { id: string; key: string; label: string; color: string }[] = [];
    for (const m of meshes) {
      if (seen.has(m.id)) continue;
      seen.add(m.id);
      const rawLabel = partLabels[m.id];
      let key: string;
      let label: string;
      if (rawLabel) {
        const idx = labelCounts.get(rawLabel) ?? 0;
        labelCounts.set(rawLabel, idx + 1);
        key = `lbl:${rawLabel}#${idx}`;
        label = rawLabel;
      } else {
        label = `Pezzo ${out.length + 1}`;
        key = `idx:${out.length}`;
      }
      out.push({ id: m.id, key, label, color: m.color });
    }
    return out;
  });

  let keyById = $derived.by(() => {
    const map: Record<string, string> = {};
    for (const p of parts) map[p.id] = p.key;
    return map;
  });

  let partByKey = $derived.by(() => {
    const map: Record<string, { id: string; key: string; label: string; color: string }> = {};
    for (const p of parts) map[p.key] = p;
    return map;
  });

  let selectedId = $derived(selectedKey ? partByKey[selectedKey]?.id ?? '' : '');

  let effectiveMovableId = $derived(
    movableId && parts.some((p) => p.id === movableId)
      ? movableId
      : parts[1]?.id ?? parts[0]?.id ?? ''
  );

  let normDir = $derived.by<Vec3>(() => {
    const [dx, dy, dz] = explodeDir;
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-6) return [0, 0, 1];
    return [dx / len, dy / len, dz / len];
  });

  let viewMeshes = $derived.by(() => {
    return meshes
      .filter((m) => !hiddenKeys.has(keyById[m.id] ?? m.id))
      .map((m) => {
        const k = keyById[m.id] ?? m.id;
        const op = opacities[k] ?? forcedOpacities[m.id] ?? 1;
        const off = offsets[k] ?? [0, 0, 0];
        const ex = m.id === effectiveMovableId ? currentExplode : 0;
        const tx = off[0] + normDir[0] * ex;
        const ty = off[1] + normDir[1] * ex;
        const tz = off[2] + normDir[2] * ex;
        const moved = Math.abs(tx) > 1e-5 || Math.abs(ty) > 1e-5 || Math.abs(tz) > 1e-5;
        let next = op < 0.99 ? { ...m, opacity: op } : m;
        if (moved && next.vertices) {
          next = {
            ...next,
            vertices: next.vertices.map(([x, y, z]) => [x + tx, y + ty, z + tz])
          };
        }
        return next;
      });
  });

  let hasCustomState = $derived(
    hiddenKeys.size > 0 ||
      Object.values(opacities).some((v) => v < 0.99) ||
      Object.values(offsets).some((o) => Math.hypot(o[0], o[1], o[2]) > 1e-4) ||
      currentExplode !== 0
  );

  let activeOpacityKey = $derived(
    selectedKey && opacities[selectedKey] !== undefined && opacities[selectedKey] < 0.99
      ? selectedKey
      : parts.find((p) => (opacities[p.key] ?? 1) < 0.99)?.key ?? ''
  );

  function toggleHidden(key: string) {
    const next = new Set(hiddenKeys);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    hiddenKeys = next;
  }

  function toggleTransparent(key: string) {
    const cur = opacities[key] ?? 1;
    opacities = { ...opacities, [key]: cur < 0.99 ? 1 : 0.28 };
    selectedKey = key;
  }

  function resetAll() {
    hiddenKeys = new Set();
    opacities = {};
    offsets = {};
    currentExplode = 0;
    selectedKey = '';
  }

  function handleTransformEnd(payload: {
    id: string;
    mode: 'translate' | 'rotate' | 'scale';
    translate: Vec3;
  }) {
    if (payload.mode !== 'translate') return;
    const k = keyById[payload.id] ?? payload.id;
    const prev = offsets[k] ?? [0, 0, 0];
    offsets = {
      ...offsets,
      [k]: [
        prev[0] + payload.translate[0],
        prev[1] + payload.translate[1],
        prev[2] + payload.translate[2]
      ]
    };
  }
</script>

{#snippet controlsBody(isModal: boolean)}
  <div class="pi-toolbar">
    <div class="pi-parts">
      {#each parts as p (p.key)}
        {@const isHid = hiddenKeys.has(p.key)}
        {@const isTrans = (opacities[p.key] ?? 1) < 0.99}
        <div
          class="pi-part-pill"
          class:selected={selectedKey === p.key}
          class:hidden-item={isHid}
        >
          <button
            type="button"
            class="pi-part-name"
            onclick={() => (selectedKey = p.key)}
            title={`Seleziona ${p.label}`}
          >
            <span class="swatch" style:background={p.color}></span>
            <span>{p.label}</span>
          </button>
          <button
            type="button"
            class="icon-btn"
            class:active-trans={isTrans}
            onclick={() => toggleTransparent(p.key)}
            title={isTrans ? 'Rendi opaco (100%)' : 'Rendi trasparente (28%)'}
            aria-label={`Trasparenza ${p.label}`}
          >
            <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">
              <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="1.3" />
              <path d="M8 2.5A5.5 5.5 0 0 1 8 13.5Z" fill="currentColor" />
            </svg>
          </button>
          <button
            type="button"
            class="icon-btn"
            class:active-vis={isHid}
            onclick={() => toggleHidden(p.key)}
            title={isHid ? 'Mostra' : 'Nascondi'}
            aria-label={`${isHid ? 'Mostra' : 'Nascondi'} ${p.label}`}
          >
            {#if !isHid}
              <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">
                <path d="M1.5 8s2.4-4 6.5-4 6.5 4 6.5 4-2.4 4-6.5 4S1.5 8 1.5 8Z" fill="none" stroke="currentColor" stroke-width="1.3" />
                <circle cx="8" cy="8" r="1.9" fill="currentColor" />
              </svg>
            {:else}
              <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">
                <path d="M2 2l12 12M6.2 4.3A6.9 6.9 0 0 1 8 4c4.1 0 6.5 4 6.5 4a11 11 0 0 1-2.2 2.6M4.2 5.9A11.3 11.3 0 0 0 1.5 8s2.4 4 6.5 4a6.6 6.6 0 0 0 2.5-.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
              </svg>
            {/if}
          </button>
        </div>
      {/each}
    </div>

    <div class="pi-actions">
      <button
        type="button"
        class="mini"
        class:toggled={dragEnabled}
        onclick={() => {
          dragEnabled = !dragEnabled;
          if (dragEnabled && !selectedKey && effectiveMovableId) selectedKey = keyById[effectiveMovableId] ?? '';
        }}
        title="Trascina i pezzi solo per ispezionarli (non modifica la posizione finale)"
      >
        Sposta
      </button>
      {#if hasCustomState}
        <button type="button" class="mini" onclick={resetAll} title="Ripristina vista anteprima">
          Reset
        </button>
      {/if}
      <button
        type="button"
        class="mini primary"
        onclick={() => (expanded = !isModal)}
        title={isModal ? 'Chiudi anteprima ingrandita' : 'Ingrandisci anteprima a schermo intero'}
      >
        {isModal ? 'Riduci' : 'Ingrandisci ⤢'}
      </button>
    </div>
  </div>

  <div class="pi-viewport" style={isModal ? 'flex:1;min-height:0' : `height:${height}px`}>
    <Viewport
      meshes={viewMeshes}
      selected={selectedId}
      transformMode={dragEnabled ? 'translate' : 'select'}
      canTransform={dragEnabled && !!selectedId}
      transformLimits={{ translateZ: true, rotateXY: false, scale: false }}
      facePickActive={!dragEnabled && facePickActive}
      onSelect={(id) => (selectedKey = keyById[id] ?? '')}
      onTransformEnd={handleTransformEnd}
      onFacePick={!dragEnabled && facePickActive ? onFacePick : undefined}
    />
  </div>

  {#if showExplodeSlider || activeOpacityKey}
    <div class="pi-sliders">
      {#if showExplodeSlider}
        <label class="opacity-row compact-opacity">
          <span>Separa / Esplodi: <b>{currentExplode} mm</b></span>
          <input type="range" min="0" max={maxExplode} step="1" bind:value={currentExplode} />
        </label>
      {/if}
      {#if activeOpacityKey}
        <label class="opacity-row compact-opacity">
          <span>Opacità ({partByKey[activeOpacityKey]?.label ?? 'pezzo'}): <b>{Math.round((opacities[activeOpacityKey] ?? 1) * 100)}%</b></span>
          <input
            type="range"
            min="0.1"
            max="1"
            step="0.05"
            value={opacities[activeOpacityKey] ?? 1}
            oninput={(e) => {
              opacities = { ...opacities, [activeOpacityKey]: Number(e.currentTarget.value) };
            }}
          />
        </label>
      {/if}
    </div>
  {/if}
{/snippet}

{#if !expanded}
  <div class="pi-inline">
    {@render controlsBody(false)}
  </div>
{:else}
  <div class="pi-inline-placeholder">
    <span class="muted">{title} aperta a schermo intero.</span>
    <button type="button" class="mini" onclick={() => (expanded = false)}>Chiudi ⤢</button>
  </div>
  <div class="cad2d-backdrop" role="dialog" aria-modal="true" aria-label={title}>
    <div class="cad2d-modal pi-modal">
      <div class="cad2d-toolbar">
        <strong>{title}</strong>
        <span class="muted" style="font-size:11px">
          Usa <b>Sposta</b>, <b>Separa / Esplodi</b>, occhio e trasparenza per ispezionare l’incastro (solo vista).
        </span>
      </div>
      <div class="pi-modal-body">
        {@render controlsBody(true)}
      </div>
    </div>
  </div>
{/if}
