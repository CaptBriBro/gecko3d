<script lang="ts">
  import type { CadObject, Project } from '$lib/models/project';
  import type { SceneryCatalog, SceneryCommand } from '$lib/models/scenery';
  import { mousePlacing as mouse, randomSeed, sceneryCatalog } from '$lib/editor/mousePlacing.svelte';
  import { keepDraft } from '$lib/editor/sceneryDesign.svelte';
  import { SEEDS, sceneryPalette, writePath, type PaletteItem } from '$lib/editor/sceneryFields';
  import { getGroupKey, getGroupLabel } from '$lib/editor/groupHelpers';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import PiecePicker from './PiecePicker.svelte';

  // Pick a piece, then click in the scene where it goes.
  let { project, selectedId = '', onDetails }: { project: Project; selectedId?: string; onDetails: (c: SceneryCommand) => void } = $props();
  let catalog = $state.raw<SceneryCatalog | null>(null);
  let failed = $state('');
  let chosen = $state.raw<PaletteItem | null>(null);
  void load();
  async function load() {
    failed = '';
    try { catalog = await sceneryCatalog(); } catch (e) { failed = formatMechanicalError(e); }
  }
  let groups = $derived(catalog ? sceneryPalette(catalog) : []);
  let group = $derived.by<CadObject[]>(() => {
    const o = project.cad_objects.find((x) => x.id === selectedId);
    const key = o && getGroupKey(o);
    return o ? (key ? project.cad_objects.filter((x) => getGroupKey(x) === key) : [o]) : [];
  });
  function take(i: PaletteItem) {
    chosen = i;
    const seed = SEEDS[i.command.element];
    void mouse.take(i.label, seed ? writePath(i.command, seed, randomSeed()) : i.command);
  }
  function details() {
    const c = mouse.hand?.command ?? chosen?.command;
    if (!c) return;
    keepDraft(project.id, c);
    mouse.stop();
    onDetails(c);
  }
</script>

{#if failed}
  <div class="mech-inline-error" role="alert">Catalogo non disponibile: {failed} <button type="button" class="mini" onclick={() => void load()}>Riprova</button></div>
{:else if !catalog}
  <div class="mech-empty">Caricamento del catalogo…</div>
{:else}
  <div class="mp">
    <p class="muted">Scegli un pezzo, poi clicca nella scena dove lo vuoi. Archi e portali si agganciano da soli ai binari.</p>
    <PiecePicker {groups} chosen={mouse.active ? chosen?.id : ''} onPick={take} />
    {#if mouse.active}
      <div class="row">
        {#if chosen}<button type="button" onclick={details}>Cambia misure e stile…</button>{/if}
        <button type="button" onclick={() => mouse.stop()}>Ho finito</button>
      </div>
    {/if}
    {#if group.length}
      <button type="button" disabled={mouse.active} onclick={() => { chosen = null; mouse.pickUp(group.map((o) => o.id), getGroupLabel(group)); }}>✋ Prendi e sposta «{getGroupLabel(group)}»</button>
    {/if}
    <details><summary>Comandi</summary>
      <ul>
        <li>Clic: posa. Trascina: giri la vista.</li>
        <li>Frecce ← →, oppure Maiusc e rotella: gira di 15°. R: gira di 90°.</li>
        <li>V: un’altra forma. Esc: hai finito.</li>
        <li>Rosso: lì passano i veicoli. Arancione: forse tocca qualcosa.</li>
      </ul>
    </details>
  </div>
{/if}

<style>
  .mp { display: flex; flex-direction: column; gap: 8px; }
  .row { display: flex; gap: 6px; }
  .row button { flex: 1; }
  summary { cursor: pointer; font-size: 12px; font-weight: 600; }
  ul { margin: 4px 0 0; padding-left: 18px; font-size: 11.5px; }
</style>
