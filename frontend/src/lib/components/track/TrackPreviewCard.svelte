<script lang="ts">
  import ProgressLoader from '../ProgressLoader.svelte';
  import type { Mesh } from '$lib/models/project';
  import type { TrackLayoutMode } from '$lib/models/track';
  import PreviewInspector from '../PreviewInspector.svelte';

  // 3D preview card: layout switch, live toggle, status, errors and backend notes.
  let {
    meshes,
    partLabels,
    title,
    busy,
    error,
    stale,
    hasResult,
    partCount,
    layout,
    live,
    height = 280,
    progressId = null,
    onCancel,
    busyText = 'Calcolo del modello 3D in corso… i pezzi curvi possono richiedere qualche secondo.',
    assemblyHint = 'Pezzi montati come nel circuito reale',
    refreshLabel = 'Aggiorna anteprima',
    showLive = true,
    onLayout,
    onLive,
    onRefresh
  }: {
    meshes: Mesh[];
    partLabels: Record<string, string>;
    title: string;
    busy: boolean;
    error: string;
    stale: boolean;
    hasResult: boolean;
    partCount: number;
    layout: TrackLayoutMode;
    live: boolean;
    height?: number;
    busyText?: string;
    /** id polled by the percent loader (requests sent with the same X-Progress-Id) */
    progressId?: string | null;
    /** abort the running request (shown as «Annulla» in the loader) */
    onCancel?: () => void;
    assemblyHint?: string;
    /** name of the caller's "calculate" button, quoted in the empty-state hint */
    refreshLabel?: string;
    /** hide the «Live» switch where the preview is always on demand (guided result) */
    showLive?: boolean;
    onLayout: (mode: TrackLayoutMode) => void;
    onLive: (on: boolean) => void;
    onRefresh: () => void;
  } = $props();

  let pill = $derived.by(() => {
    if (busy) return { cls: 'busy', text: 'Calcolo…' };
    if (error) return { cls: 'err', text: 'Errore' };
    if (stale) return { cls: 'warn', text: 'Da aggiornare' };
    if (!hasResult) return { cls: 'idle', text: 'Pronto' };
    return { cls: 'ok', text: `${partCount} ${partCount === 1 ? 'pezzo' : 'pezzi'}` };
  });
</script>

<div class="mech-preview-card tpc3">
  <div class="mech-mode-bar">
    <div class="mech-seg" role="group" aria-label="Disposizione">
      <button type="button" class:active={layout === 'assembly'} onclick={() => onLayout('assembly')} title={assemblyHint}>Montato</button>
      <button type="button" class:active={layout === 'print'} onclick={() => onLayout('print')} title="Pezzi separati e appoggiati sul piatto di stampa">Per la stampa</button>
    </div>
    <div class="mech-bar-right">
      {#if showLive}
        <label class="mech-live-toggle" title="Ricalcola l’anteprima 3D automaticamente a ogni modifica">
          <input type="checkbox" checked={live} onchange={(e) => onLive(e.currentTarget.checked)} />
          Live
        </label>
      {/if}
      <span class="mech-status-pill {pill.cls}">{pill.text}</span>
    </div>
  </div>

  {#if error}
    <div class="mech-inline-error" role="alert"><strong>Non riesco a generare il modello:</strong> {error}</div>
  {/if}

  {#if meshes.length}
    {#if (stale || error) && !busy}
      <div class="mech-stale-banner">
        <span>{error ? 'Mostro l’ultima versione valida: correggi l’errore per aggiornare.' : 'Mostro l’ultima anteprima: ci sono modifiche da calcolare.'}</span>
        {#if !error}<button type="button" class="mini" onclick={onRefresh}>Aggiorna ora</button>{/if}
      </div>
    {/if}
    {#if busy}<ProgressLoader {busy} {progressId} text={busyText} compact {onCancel} />{/if}
    <PreviewInspector {meshes} {partLabels} {title} {height} showExplodeSlider={false} />
  {:else if busy}
    <div class="mech-empty tpc3-busy" style="min-height:{Math.min(height, 160)}px">
      <ProgressLoader {busy} {progressId} text={busyText} {onCancel} />
    </div>
  {:else if !error}
    <div class="mech-empty" style="min-height:{Math.min(height, 120)}px">
      {live ? 'L’anteprima 3D compare qui appena la configurazione è completa.' : `Premi «${refreshLabel}» per vedere il modello 3D.`}
    </div>
  {/if}
</div>

<style>
  .tpc3 {
    margin-top: 0;
  }
  .tpc3-busy {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }
</style>
