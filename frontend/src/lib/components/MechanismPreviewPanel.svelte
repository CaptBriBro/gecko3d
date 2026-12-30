<script lang="ts">
  import type { MechanicalCommand, MechanicalResult } from '$lib/models/mechanical';
  import type { Mesh } from '$lib/models/project';
  import type { InterferenceReport } from '$lib/models/interference';
  import {
    buildPartLabels,
    getLayoutOptions,
    summarizeInterference,
    supportsAutoLivePreview,
    transformIrisMeshes,
    type LayoutMode
  } from '$lib/editor/irisHelpers';
  import PreviewInspector from './PreviewInspector.svelte';

  export interface PoseFrame {
    meshes: Mesh[];
    u: number;
    issues: number;
    complete: boolean;
  }

  let {
    command,
    result = null,
    preview = [],
    interference = null,
    busy = false,
    stale = false,
    error = '',
    livePreview = true,
    onLivePreviewChange,
    onLayoutChange,
    onActuationChange,
    onRecalculate,
    onCheckCollisions,
    checkingCollisions = false,
    renderedActuation = 0,
    poseFrames = [],
    poseIndex = 0,
    motionBusy = false,
    playing = false,
    motionError = '',
    onSampleMotion,
    onPlayMotion,
    onResetMotion,
    onPoseIndexChange
  }: {
    command: MechanicalCommand;
    result: MechanicalResult | null;
    preview: Mesh[];
    interference: InterferenceReport | null;
    busy: boolean;
    stale: boolean;
    error: string;
    livePreview: boolean;
    onLivePreviewChange: (enabled: boolean) => void;
    onLayoutChange: (mode: LayoutMode) => void;
    onActuationChange?: (u: number) => void;
    onRecalculate: () => void;
    onCheckCollisions?: () => void;
    checkingCollisions?: boolean;
    renderedActuation?: number;
    poseFrames?: PoseFrame[];
    poseIndex?: number;
    motionBusy?: boolean;
    playing?: boolean;
    motionError?: string;
    onSampleMotion?: () => void;
    onPlayMotion?: () => void;
    onResetMotion?: () => void;
    onPoseIndexChange?: (idx: number) => void;
  } = $props();

  let showAllIssues = $state(false);
  let ringsTransparent = $state(false);
  let layoutOptions = $derived(getLayoutOptions(command.kind));
  let isIris = $derived(command.kind === 'iris');
  let canAutoLive = $derived(supportsAutoLivePreview(command.kind));
  let currentLayout = $derived(
    'layout' in command && typeof command.layout === 'string' ? command.layout : 'assembly'
  );
  let partLabels = $derived(result ? buildPartLabels(result.objects) : {});
  let summary = $derived(summarizeInterference(interference, partLabels));
  let irisRingOpacities = $derived.by(() => {
    if (!isIris || !ringsTransparent || !result) return {};
    const map: Record<string, number> = {};
    for (const o of result.objects) {
      const n = o.name.toLowerCase();
      if (n.includes('disco attuatore') || n.includes('anello ritegno')) {
        map[o.id] = 0.24;
      }
    }
    return map;
  });
  let animatedPreview = $derived.by(() => {
    if (
      command.kind === 'iris' &&
      !command.servo_linkage &&
      (currentLayout === 'assembly' || currentLayout === 'exploded') &&
      !poseFrames.length &&
      preview.length
    ) {
      return transformIrisMeshes(
        preview,
        partLabels,
        command,
        renderedActuation,
        command.actuation ?? 0
      );
    }
    return preview;
  });
  let activeMeshes = $derived(
    poseFrames.length ? poseFrames[poseIndex]?.meshes ?? animatedPreview : animatedPreview
  );
  let previewTitle = $derived(
    isIris
      ? `Anteprima Iride · ${layoutOptions.find((o) => o.value === currentLayout)?.label ?? currentLayout}`
      : 'Anteprima 3D'
  );
  let visiblePairs = $derived(showAllIssues ? summary.pairs : summary.pairs.slice(0, 4));
  let actuationPct = $derived(
    command.kind === 'iris' ? Math.round((command.actuation ?? 0) * 100) : 0
  );
  let statusPill = $derived.by(() => {
    if (busy) return { cls: 'busy', text: 'Calcolo…' };
    if (error) return { cls: 'err', text: 'Errore' };
    if (stale) return { cls: 'warn', text: 'Da aggiornare' };
    if (!result) return { cls: 'idle', text: 'Pronto' };
    if (summary.state === 'warn') return { cls: 'err', text: summary.label };
    if (summary.state === 'incomplete') return { cls: 'warn', text: summary.label };
    if (summary.state === 'ok') return { cls: 'ok', text: summary.label };
    return { cls: 'idle', text: `${result.printable_ids.length} pezzi` };
  });
</script>

<div class="mech-preview-card">
  {#if layoutOptions.length > 0 || canAutoLive}
    <div class="mech-mode-bar">
      {#if layoutOptions.length > 0}
        <div class="mech-seg" role="group" aria-label="Modalità vista">
          {#each layoutOptions as opt (opt.value)}
            <button
              type="button"
              class:active={currentLayout === opt.value}
              onclick={() => onLayoutChange(opt.value)}
              disabled={busy && currentLayout === opt.value}
            >
              {opt.label}
            </button>
          {/each}
        </div>
      {/if}
      <div class="mech-bar-right">
        {#if canAutoLive}
          <label class="mech-live-toggle" title="Ricalcola automaticamente quando cambi quote o corsa">
            <input
              type="checkbox"
              checked={livePreview}
              onchange={(e) => onLivePreviewChange(e.currentTarget.checked)}
            />
            Live
          </label>
        {/if}
        <span class="mech-status-pill {statusPill.cls}">{statusPill.text}</span>
      </div>
    </div>
  {/if}

  {#if error}
    <div class="mech-inline-error" role="alert">
      <strong>Errore di calcolo:</strong> {error}
    </div>
  {/if}

  {#if result}
    {#if stale && !busy}
      <div class="mech-stale-banner">
        <span>Mostra l’ultima anteprima valida.</span>
        <button type="button" class="mini" onclick={onRecalculate}>Aggiorna ora</button>
      </div>
    {/if}

    <PreviewInspector
      meshes={activeMeshes}
      {partLabels}
      title={previewTitle}
      height={280}
      showExplodeSlider={!isIris}
      forcedOpacities={irisRingOpacities}
    />

    {#if isIris && command.kind === 'iris'}
      <div class="iris-actuation-bar">
        <div class="iris-slider-head">
          <span><b>Corsa iride</b> (aperta → chiusa): <b>{actuationPct}%</b></span>
          <div style="display:flex;gap:4px">
            <button
              type="button"
              class="mini"
              class:toggled={ringsTransparent}
              onclick={() => (ringsTransparent = !ringsTransparent)}
              title="Rende trasparenti disco attuatore e anello di ritegno per vedere le lamelle"
            >
              {ringsTransparent ? 'Anelli opachi' : 'Vedi lamelle'}
            </button>
            {#if currentLayout !== 'assembly' && currentLayout !== 'exploded'}
              <button type="button" class="mini" onclick={() => onLayoutChange('assembly')}>
                Apri in funzione
              </button>
            {/if}
          </div>
        </div>
        <input
          type="range"
          min="0"
          max="1"
          step="0.01"
          value={command.actuation ?? 0}
          aria-label="Frazione corsa iride"
          oninput={(e) => onActuationChange?.(Number(e.currentTarget.value))}
        />
        <div class="iris-motion-actions">
          <button type="button" class="mini" disabled={motionBusy || stale || !!error} onclick={onSampleMotion}>
            {motionBusy ? 'Verifica pose…' : 'Verifica 5 pose'}
          </button>
          {#if poseFrames.length}
            <button type="button" class="mini" onclick={onPlayMotion}>
              {playing ? 'Pausa' : 'Riproduci'}
            </button>
            <button type="button" class="mini" onclick={onResetMotion}>
              Esci da animazione
            </button>
          {/if}
        </div>
        {#if motionError}
          <p class="error" style="margin:0">{motionError}</p>
        {/if}
        {#if poseFrames.length}
          <div class="pose-strip">
            <div class="pose-dots" role="group" aria-label="Pose campionate">
              {#each poseFrames as frame, idx}
                <button
                  type="button"
                  class="pose-dot"
                  class:selected={idx === poseIndex}
                  class:ok={frame.complete && frame.issues === 0}
                  class:bad={frame.issues > 0}
                  class:inc={!frame.complete && frame.issues === 0}
                  onclick={() => onPoseIndexChange?.(idx)}
                  title={`Corsa ${Math.round(frame.u * 100)}% · ${frame.complete ? `${frame.issues} collisioni` : 'verifica incompleta'}`}
                >
                  {Math.round(frame.u * 100)}%
                </button>
              {/each}
            </div>
            <span class="muted" style="font-size:10px">
              Posa {poseIndex + 1}/{poseFrames.length}: corsa {Math.round(poseFrames[poseIndex].u * 100)}% ·
              {poseFrames[poseIndex].complete ? `${poseFrames[poseIndex].issues} segnalazioni` : 'verifica incompleta'}
              (campionata, non continua).
            </span>
          </div>
        {/if}
      </div>
    {/if}

    {#if summary.state === 'warn' || summary.state === 'incomplete'}
      <div class="mech-collision-box" class:incomplete={summary.state === 'incomplete'}>
        <div class="mech-collision-head">
          <strong>{summary.label}</strong>
          <span class="muted" style="font-size:10px">
            {summary.testedPairs} coppie verificate{summary.skippedCount ? ` · ${summary.skippedCount} saltate` : ''}
          </span>
        </div>
        {#if summary.pairs.length}
          <ul class="mech-collision-list">
            {#each visiblePairs as pair}
              <li>
                <span><b>{pair.firstName}</b> ↔ <b>{pair.secondName}</b></span>
                {#if pair.volumeMm3 !== null && pair.volumeMm3 !== undefined}
                  <span class="vol">{pair.volumeMm3.toFixed(2)} mm³</span>
                {:else}
                  <span class="vol">{pair.status}</span>
                {/if}
              </li>
            {/each}
          </ul>
          {#if summary.pairs.length > 4}
            <button type="button" class="mini" onclick={() => (showAllIssues = !showAllIssues)}>
              {showAllIssues ? 'Mostra meno' : `Mostra tutte (${summary.pairs.length})`}
            </button>
          {/if}
        {/if}
      </div>
    {:else if summary.state === 'ok'}
      <div class="mech-ok-box">
        ✓ Nessuna interferenza nominale tra i pezzi ({summary.testedPairs} coppie verificate in questa posa).
      </div>
    {:else if summary.state === 'unknown' && onCheckCollisions && !stale && !busy && !error}
      <div class="row" style="margin:0;align-items:center;justify-content:space-between">
        <span class="muted" style="font-size:10.5px">Anteprima veloce (collisioni non ancora verificate).</span>
        <button type="button" class="mini" disabled={checkingCollisions} onclick={onCheckCollisions}>
          {checkingCollisions ? 'Verifica…' : 'Verifica collisioni'}
        </button>
      </div>
    {/if}
  {:else if !busy && !error}
    <div class="mech-empty">
      Premi <b>Calcola anteprima</b> per generare e ispezionare i pezzi in 3D.
    </div>
  {:else if busy && !result}
    <div class="mech-empty">Calcolo geometria 3D in corso…</div>
  {/if}
</div>
