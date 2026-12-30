<script lang="ts">
  import type { Feature, Profile } from '$lib/models/parametric';
  import { defaultProfile } from '$lib/models/parametric';
  import { profileMetrics } from '$lib/editor/sketchCad';
  import CadSketchCanvas from './CadSketchCanvas.svelte';
  import CadSketchModal from './CadSketchModal.svelte';
  import DimensionInput from './DimensionInput.svelte';
  import MixedSketchEditor from './MixedSketchEditor.svelte';
  import SketchConstraints from './SketchConstraints.svelte';

  let {
    profile,
    features = [],
    onChange,
    allowConstraints = false
  }: {
    profile: Profile;
    features?: Feature[];
    onChange: (p: Profile) => void;
    allowConstraints?: boolean;
  } = $props();

  let constrained = $derived(profile.kind === 'polygon' && !!profile.constraints?.length);
  let modalOpen = $state(false);
  let fitNonce = $state(0);
  let snap = $state(0.5);
  let metrics = $derived(profileMetrics(profile));

  function set(key: string, value: number) {
    onChange({ ...profile, [key]: value } as Profile);
  }

  function fmt(n: number): string {
    return String(Number(n.toFixed(2)));
  }
</script>

<div class="cad2d-inline-head">
  <select
    disabled={constrained}
    aria-label="Tipo profilo"
    value={profile.kind}
    onchange={(e) => {
      onChange(defaultProfile(e.currentTarget.value as Profile['kind']));
      fitNonce += 1;
    }}
  >
    <option value="rectangle">Rettangolo quotato</option>
    <option value="circle">Cerchio esatto</option>
    <option value="polygon">Poligono quotato</option>
    {#if allowConstraints}
      <option value="mixed">Profilo misto (linee & archi)</option>
    {/if}
  </select>
  <button
    type="button"
    class="mini primary"
    onclick={() => (modalOpen = true)}
    title="Apri lo schizzo in un vero Editor CAD 2D a schermo intero"
  >
    Apri CAD 2D ⤢
  </button>
</div>

{#if profile.kind === 'mixed'}
  <MixedSketchEditor {profile} onChange={(p) => onChange(p)} />
{:else}
  <div class="cad2d-inline-canvas">
    <CadSketchCanvas
      {profile}
      {features}
      tool="select"
      {snap}
      snapEnabled={true}
      {constrained}
      compact={true}
      {fitNonce}
      {onChange}
      onOpenFull={() => (modalOpen = true)}
    />
  </div>

  {#if profile.kind === 'rectangle'}
    <div class="dim-grid cols-2">
      <DimensionInput label="Larghezza mm" value={profile.width} min={0.2} onChange={(v) => set('width', v)} />
      <DimensionInput label="Lunghezza mm" value={profile.length} min={0.2} onChange={(v) => set('length', v)} />
      <DimensionInput label="Centro X" value={profile.x} onChange={(v) => set('x', v)} />
      <DimensionInput label="Centro Y" value={profile.y} onChange={(v) => set('y', v)} />
    </div>
  {:else if profile.kind === 'circle'}
    <div class="dim-grid cols-2">
      <DimensionInput label="Raggio mm" value={profile.radius} min={0.2} onChange={(v) => set('radius', v)} />
      <DimensionInput label="Diametro mm" value={Number((profile.radius * 2).toFixed(3))} min={0.4} onChange={(v) => set('radius', Number((v / 2).toFixed(3)))} />
      <DimensionInput label="Centro X" value={profile.x} onChange={(v) => set('x', v)} />
      <DimensionInput label="Centro Y" value={profile.y} onChange={(v) => set('y', v)} />
    </div>
  {:else}
    <div class="profile-summary-row" style="margin-top:6px">
      <span class="profile-chip">
        {profile.points.length} vertici{#if metrics} · {fmt(metrics.width)} × {fmt(metrics.length)} mm{/if}
      </span>
      <button type="button" class="mini" onclick={() => (modalOpen = true)}>
        Modifica vertici…
      </button>
    </div>
    {#if constrained}
      <p class="muted compact-hint">
        Profilo vincolato: modifica le quote dal pannello vincoli sotto.
      </p>
    {/if}
  {/if}

  {#if allowConstraints && profile.kind === 'polygon'}
    <SketchConstraints {profile} {onChange} />
  {/if}
{/if}

{#if modalOpen}
  <CadSketchModal
    {profile}
    {features}
    {allowConstraints}
    {onChange}
    onClose={() => {
      modalOpen = false;
      fitNonce += 1;
    }}
  />
{/if}
