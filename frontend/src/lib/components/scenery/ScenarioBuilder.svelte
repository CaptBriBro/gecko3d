<script lang="ts">
  import type { Project } from '$lib/models/project';
  import type { Scenario, SceneryCatalog } from '$lib/models/scenery';
  import { sceneryCatalog, sceneTracks } from '$lib/editor/mousePlacing.svelte';
  import { scenarioRun as run } from '$lib/editor/scenarioRun.svelte';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { TRACK_FAMILY_META } from '$lib/models/track';
  import { getGroupKey } from '$lib/editor/groupHelpers';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // A whole theme around the track (or on its own), different every time.
  let { project, onMouse }: { project: Project; onMouse: () => void } = $props();
  let catalog = $state.raw<SceneryCatalog | null>(null);
  let failed = $state('');
  let rich = $state(1), margin = $state(160), width = $state(600), depth = $state(450);
  let theme = $state.raw<Scenario | null>(null);
  let tracks = $state.raw<string[]>([]);
  void load();
  async function load() {
    failed = '';
    try { catalog = await sceneryCatalog(); } catch (e) { failed = formatMechanicalError(e); }
  }
  $effect(() => {
    let old = false;
    void sceneTracks(project).then((r) => { if (!old) tracks = [...new Set(r.map((x) => TRACK_FAMILY_META[x.family].label))]; }).catch(() => {});
    return () => { old = true; };
  });
  let again = $derived(run.last.length > 0 && project.cad_objects.some((o) => run.last.includes(getGroupKey(o) ?? o.id)));
  const make = (s: Scenario, instead = false) => { theme = s; void run.make(s, { rich, margin, width, depth }, instead); };
</script>

{#if failed}
  <div class="mech-inline-error" role="alert">Catalogo non disponibile: {failed} <button type="button" class="mini" onclick={() => void load()}>Riprova</button></div>
{:else if !catalog}
  <div class="mech-empty">Caricamento del catalogo…</div>
{:else}
  <div class="sc">
    <p class="muted">{tracks.length ? `Lo scenario va intorno a: ${tracks.join(', ')}. Archi e portali vanno sui tratti dritti a terra.` : 'Nella scena non c’è una pista: lo scenario sta da solo. Se prima aggiungi un trenino, le montagne russe o l’acqua, gli va intorno.'}</p>
    <CastleSlider label="Quanti pezzi" min={0.4} max={2} step={0.1} value={rich} display={rich < 0.8 ? 'pochi' : rich > 1.3 ? 'tanti' : 'giusti'} onChange={(v) => (rich = v)} />
    {#if tracks.length}
      <CastleSlider label="Spazio intorno alla pista" min={80} max={400} step={10} value={margin} display="{margin} mm" onChange={(v) => (margin = v)} />
    {:else}
      <CastleSlider label="Larghezza" min={250} max={1500} step={10} value={width} display="{width} mm" onChange={(v) => (width = v)} />
      <CastleSlider label="Profondità" min={250} max={1200} step={10} value={depth} display="{depth} mm" onChange={(v) => (depth = v)} />
    {/if}
    <div class="grid">
      {#each catalog.props.scenarios as s (s.theme)}<button type="button" class:active={theme === s} disabled={run.busy} onclick={() => make(s)}><strong>{s.label}</strong><small>{s.hint}</small></button>{/each}
    </div>
    {#if run.busy}
      <div class="go" role="status"><progress max={run.total || 1} value={run.done}></progress><span>Preparo i pezzi: {run.done} di {run.total || '…'}</span><button type="button" class="mini" onclick={() => run.cancel()}>Annulla</button></div>
    {/if}
    {#if run.error}<p class="err" role="alert">{run.error}</p>{/if}
    {#if run.said}<p role="status">{run.said}</p>{/if}
    {#if theme && again && !run.busy}<button type="button" onclick={() => theme && make(theme, true)}>🎲 Rifallo diverso</button>{/if}
    <button type="button" class="mini" onclick={onMouse}>Aggiungi o sposta pezzi con il mouse…</button>
    <p class="muted">Ogni pezzo resta separato: puoi spostarlo, cambiarlo, toglierlo e stamparlo da solo.</p>
  </div>
{/if}

<style>
  .sc { display: flex; flex-direction: column; gap: 8px; --c-gold: #a9cf6d; --c-border: #44543a; --c-text-dim: #cfd9c2; --c-muted: #9dab8e; --c-stone: #e6eedb; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 6px; }
  .grid button { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; text-align: left; }
  .active { border-color: #a9cf6d; }
  .go { display: flex; align-items: center; gap: 8px; font-size: 11.5px; }
  progress { flex: 1; }
  p { margin: 0; font-size: 11.5px; }
  .err { color: #f4d38d; }
</style>
