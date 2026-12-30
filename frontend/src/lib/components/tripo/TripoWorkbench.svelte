<script lang="ts">
  // Dedicated Tripo3D (AI) workbench for the "Modelli 3D → Tripo3D (AI)" menu entries:
  // wraps the existing TripoPanel (same api.ts calls), opened on the right section.
  import type { Project } from '$lib/models/project';
  import type { OrganicAsset } from '$lib/models/organic';
  import { TRIPO_TAB_BY_TOOL, type StudioToolId } from '$lib/editor/studioMenu';
  import TripoPanel from './TripoPanel.svelte';

  let {
    project,
    tool,
    onOpenTool
  }: {
    project: Project;
    tool: StudioToolId;
    onOpenTool?: (tool: StudioToolId) => void;
  } = $props();

  let imported = $state<OrganicAsset | null>(null);
  let tab = $derived(TRIPO_TAB_BY_TOOL[tool] ?? 'nuovo');
  let multiView = $derived(tool === 'tripo-views');
  let title = $derived(
    tool === 'tripo-views' ? 'Modello 3D da più viste' : tool === 'tripo-library' ? 'I miei modelli Tripo3D' : tool === 'tripo-settings' ? 'Connessione e impostazioni Tripo3D' : 'Genera un modello 3D con Tripo3D'
  );
</script>

<section class="tripo-workbench">
  <p class="tw-intro">
    Tripo3D è un servizio AI esterno: ogni generazione chiede conferma e usa i crediti del tuo account. Il modello importato finisce
    nell'archivio GLB del progetto, dove puoi scalarlo, svuotarlo e metterlo in scena.
  </p>
  {#key project.id}
    <TripoPanel {project} initialTab={tab} {multiView} {title} onImported={(a) => (imported = a)} />
  {/key}
  {#if imported}
    <div class="tw-done" role="status">
      <span>Importato «{imported.name}».</span>
      {#if onOpenTool}
        <button type="button" class="primary" onclick={() => onOpenTool?.('organic')}>Apri nell'archivio GLB e lavorazioni</button>
      {/if}
    </div>
  {/if}
</section>

<style>
  .tripo-workbench {
    max-width: 900px;
  }
  .tw-intro {
    margin: 4px 0 8px;
    opacity: 0.85;
    font-size: 0.92em;
  }
  .tw-done {
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    border: 1px solid #3a76;
    border-radius: 8px;
    padding: 8px 10px;
  }
</style>
