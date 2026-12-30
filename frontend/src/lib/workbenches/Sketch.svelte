<script lang="ts">
  import type { CadObject } from '$lib/models/project';
  import { defaultProfile, newBody, type Profile } from '$lib/models/parametric';
  import { profileMetrics } from '$lib/editor/sketchCad';
  import CadSketchCanvas from '$lib/components/CadSketchCanvas.svelte';
  import CadSketchModal from '$lib/components/CadSketchModal.svelte';

  let { onCreate }: { onCreate: (o: CadObject) => void } = $props();

  let profile = $state<Profile>(defaultProfile('rectangle'));
  let tool = $state<'select' | 'rectangle' | 'circle' | 'polygon'>('select');
  let height = $state(4);
  let snap = $state(0.5);
  let modalOpen = $state(false);
  let fitNonce = $state(1);
  let error = $state('');

  let metrics = $derived(profileMetrics(profile));

  function fmt(n: number): string {
    return String(Number(n.toFixed(2)));
  }

  function finish() {
    if (!Number.isFinite(height) || height <= 0) {
      error = 'Inserisci un’altezza valida in millimetri.';
      return;
    }
    if (profile.kind === 'polygon' && profile.points.length < 3) {
      error = 'Il poligono richiede almeno 3 vertici.';
      return;
    }
    const body = newBody({ profile: structuredClone(profile), height, features: [] });
    body.name = 'Corpo da schizzo';
    onCreate(body);
    error = '';
  }
</script>

<div class="cad2d-inline-head">
  <select
    aria-label="Forma schizzo"
    value={profile.kind}
    onchange={(e) => {
      profile = defaultProfile(e.currentTarget.value as Profile['kind']);
      fitNonce += 1;
      tool = 'select';
    }}
  >
    <option value="rectangle">Rettangolo quotato</option>
    <option value="circle">Cerchio esatto</option>
    <option value="polygon">Poligono quotato</option>
  </select>
  <button type="button" class="mini primary" onclick={() => (modalOpen = true)}>
    Apri CAD 2D ⤢
  </button>
</div>

<div class="cad2d-tool-group" style="margin:6px 0">
  <button type="button" class="mini" class:toggled={tool === 'select'} onclick={() => (tool = 'select')}>Seleziona</button>
  <button type="button" class="mini" class:toggled={tool === 'rectangle'} onclick={() => (tool = 'rectangle')}>Rettangolo</button>
  <button type="button" class="mini" class:toggled={tool === 'circle'} onclick={() => (tool = 'circle')}>Cerchio</button>
  <button type="button" class="mini" class:toggled={tool === 'polygon'} onclick={() => (tool = 'polygon')}>Poligono</button>
</div>

<div class="cad2d-inline-canvas">
  <CadSketchCanvas
    {profile}
    {tool}
    {snap}
    snapEnabled={true}
    compact={true}
    {fitNonce}
    onChange={(p) => (profile = p)}
    onFinishTool={() => (tool = 'select')}
    onOpenFull={() => (modalOpen = true)}
  />
</div>

{#if metrics}
  <p class="muted compact-hint">
    Ingombro: <b>{fmt(metrics.width)} × {fmt(metrics.length)} mm</b> · Area: <b>{fmt(metrics.area)} mm²</b>
  </p>
{/if}

<div class="dim-grid cols-2" style="margin:6px 0">
  <label>
    Altezza estrusione (mm)
    <input type="number" min="0.1" step="0.5" bind:value={height} />
  </label>
  <label>
    Snap griglia (mm)
    <select bind:value={snap}>
      {#each [0.1, 0.25, 0.5, 1, 2, 5] as s (s)}
        <option value={s}>{s} mm</option>
      {/each}
    </select>
  </label>
</div>

<button type="button" class="primary" style="width:100%" onclick={finish}>
  Crea corpo parametrico 3D
</button>
{#if error}
  <p class="error">{error}</p>
{/if}

{#if modalOpen}
  <CadSketchModal
    {profile}
    allowConstraints={true}
    title="Editor CAD 2D · Nuovo solido"
    onChange={(p) => (profile = p)}
    onClose={() => {
      modalOpen = false;
      fitNonce += 1;
    }}
  />
{/if}
