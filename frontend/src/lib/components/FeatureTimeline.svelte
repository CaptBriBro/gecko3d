<script lang="ts">
  import type { FaceKind } from '$lib/models/face';
  import type { BodyTimeline, Feature, FeatureKind } from '$lib/models/parametric';
  import { feature, featureLabels, patternSource } from '$lib/models/parametric';
  import { uid } from '$lib/models/project';
  import { summarizeFeature, summarizeProfile } from '$lib/editor/inspectorHelpers';
  import FeatureEditor from './FeatureEditor.svelte';
  import DimensionInput from './DimensionInput.svelte';
  import SketchProfile from './SketchProfile.svelte';

  let {
    timeline,
    onChange,
    autoExpandId = '',
    collapseBase = false,
    openSketchNonce = 0,
    hideAddBar = false,
    onRequestAdd,
    onActiveFeatureChange,
    onOpenTool
  }: {
    timeline: BodyTimeline;
    onChange: (t: BodyTimeline) => void;
    autoExpandId?: string;
    collapseBase?: boolean;
    openSketchNonce?: number;
    hideAddBar?: boolean;
    onRequestAdd?: () => void;
    onActiveFeatureChange?: (featureId: string) => void;
    onOpenTool?: (tool: 'face-fastener' | 'face-grid' | 'face-opening' | 'face-hatch') => void;
  } = $props();

  let expanded = $state('');
  let kind = $state<Exclude<FeatureKind, FaceKind | 'face_coupling' | 'face_joint'>>('hole');
  let baseOpen = $state(false);
  let lastAuto = '';
  let lastSketchNonce = 0;

  $effect(() => {
    if (autoExpandId && autoExpandId !== lastAuto && timeline.features.some((f) => f.id === autoExpandId)) {
      lastAuto = autoExpandId;
      expanded = autoExpandId;
    }
  });

  $effect(() => {
    onActiveFeatureChange?.(expanded);
  });

  $effect(() => {
    if (openSketchNonce > 0 && openSketchNonce !== lastSketchNonce) {
      lastSketchNonce = openSketchNonce;
      baseOpen = true;
    }
  });

  function patch(f: Feature) {
    onChange({ ...timeline, features: timeline.features.map((x) => (x.id === f.id ? f : x)) });
  }

  function add() {
    if (timeline.features.length >= 80) return;
    const source = timeline.features.find((f) => f.enabled && patternSource(f));
    if (kind === 'feature_pattern' && !source) return;
    const f: Feature =
      kind === 'feature_pattern'
        ? {
            id: uid(),
            enabled: true,
            kind,
            source_id: source!.id,
            mode: 'linear',
            vector: [5, 0, 0],
            origin: [0, 0, 0],
            count: 2,
            angle_step: 90
          }
        : feature(kind);
    onChange({ ...timeline, features: [...timeline.features, f] });
    expanded = f.id;
  }

  function referenced(id: string) {
    return timeline.features.some((f) => f.kind === 'feature_pattern' && f.source_id === id);
  }

  function activeReference(id: string) {
    return timeline.features.some(
      (f) => f.kind === 'feature_pattern' && f.enabled && f.source_id === id
    );
  }

  function validOrder(a: Feature[]) {
    return a.every(
      (f, i) => f.kind !== 'feature_pattern' || a.slice(0, i).some((x) => x.id === f.source_id)
    );
  }

  function move(i: number, d: number) {
    const a = [...timeline.features];
    const j = i + d;
    if (j < 0 || j >= a.length) return;
    [a[i], a[j]] = [a[j], a[i]];
    if (!validOrder(a)) return;
    onChange({ ...timeline, features: a });
  }

  function isLockedKind(f: Feature) {
    return f.kind === 'face_hatch' || f.kind === 'face_cartridge' || f.kind === 'face_coupling';
  }
</script>

<div class="timeline">
  {#if collapseBase}
    <details class="base-details" bind:open={baseOpen}>
      <summary>
        <span>Forma di base (schizzo XY)</span>
        <small>{summarizeProfile(timeline)}</small>
      </summary>
      <div class="base-inner">
        <strong>01 · Forma iniziale (base XY)</strong>
        <p class="muted compact-hint">
          Definisce la forma 2D di partenza dell’oggetto. Per aggiungere lavorazioni sopra usa Modificatori.
        </p>
        <SketchProfile
          allowConstraints={true}
          profile={timeline.profile}
          features={timeline.features}
          onChange={(profile) => onChange({ ...timeline, profile })}
        />
        <div class="base-extrude">
          <strong>02 · Altezza solido base (+Z)</strong>
          <p class="muted compact-hint">
            Cambia l’altezza del solido iniziale. Per nuove estrusioni/aggiunte usa Modifica → Tutte le modifiche.
          </p>
          <DimensionInput
            label="Altezza mm"
            value={timeline.height}
            min={0.001}
            onChange={(height) => onChange({ ...timeline, height })}
          />
          {#if timeline.profile.kind === 'polygon'}
            <DimensionInput
              label="Torsione °"
              value={timeline.twist_degrees ?? 0}
              min={-90}
              max={90}
              onChange={(twist_degrees) => onChange({ ...timeline, twist_degrees })}
            />
            <DimensionInput
              label="Scala superiore"
              value={timeline.top_scale ?? 1}
              min={0.2}
              max={2}
              step={0.05}
              onChange={(top_scale) => onChange({ ...timeline, top_scale })}
            />
          {/if}
        </div>
      </div>
    </details>
  {:else}
    <div class="base">
      <strong>01 · Forma iniziale (base XY)</strong>
      <p class="muted compact-hint">
        Definisce la forma 2D di partenza dell’oggetto. Per aggiungere lavorazioni sopra usa Modificatori.
      </p>
      <SketchProfile
        allowConstraints={true}
        profile={timeline.profile}
        features={timeline.features}
        onChange={(profile) => onChange({ ...timeline, profile })}
      />
    </div>
    <div class="base">
      <strong>02 · Altezza solido base (+Z)</strong>
      <p class="muted compact-hint">
        Cambia l’altezza del solido iniziale. Per nuove estrusioni/aggiunte usa Modifica → Tutte le modifiche.
      </p>
      <DimensionInput
        label="Altezza mm"
        value={timeline.height}
        min={0.001}
        onChange={(height) => onChange({ ...timeline, height })}
      />
      {#if timeline.profile.kind === 'polygon'}
        <DimensionInput
          label="Torsione °"
          value={timeline.twist_degrees ?? 0}
          min={-90}
          max={90}
          onChange={(twist_degrees) => onChange({ ...timeline, twist_degrees })}
        />
        <DimensionInput
          label="Scala superiore"
          value={timeline.top_scale ?? 1}
          min={0.2}
          max={2}
          step={0.05}
          onChange={(top_scale) => onChange({ ...timeline, top_scale })}
        />
      {/if}
    </div>
  {/if}

  {#each timeline.features as f, i (f.id)}
    <div class="step" class:suppressed={!f.enabled}>
      <div class="stepbar">
        <button
          type="button"
          class="stepname"
          onclick={() => (expanded = expanded === f.id ? '' : f.id)}
        >
          <span class="step-title">
            {String(i + 3).padStart(2, '0')} · {f.label ?? featureLabels[f.kind]}{f.id.startsWith('auto-') ? ' · auto' : ''}
          </span>
          <small class="step-summary">{summarizeFeature(f)}</small>
          <span class="step-caret">{expanded === f.id ? '▴' : '▾'}</span>
        </button>
        <button
          type="button"
          class="icon-btn"
          class:active-vis={!f.enabled}
          disabled={isLockedKind(f) || (f.enabled && activeReference(f.id))}
          title={f.enabled ? 'Sospendi lavorazione' : 'Attiva lavorazione'}
          aria-label={f.enabled ? 'Sospendi lavorazione' : 'Attiva lavorazione'}
          onclick={() => patch({ ...f, enabled: !f.enabled })}
        >
          {#if f.enabled}
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
          {:else}
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M9.88 9.88a3 3 0 1 0 4.24 4.24" />
              <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c6.5 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
              <path d="M6.61 6.61A13.52 13.52 0 0 0 2 12s3.5 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
              <line x1="2" x2="22" y1="2" y2="22" />
            </svg>
          {/if}
        </button>
        <button
          type="button"
          title="Sposta prima"
          disabled={i === 0 || isLockedKind(f)}
          onclick={() => move(i, -1)}
        >
          ↑
        </button>
        <button
          type="button"
          title="Sposta dopo"
          disabled={i === timeline.features.length - 1 || isLockedKind(f)}
          onclick={() => move(i, 1)}
        >
          ↓
        </button>
        <button
          type="button"
          disabled={isLockedKind(f) || referenced(f.id)}
          title="Rimuovi lavorazione"
          onclick={() => onChange({ ...timeline, features: timeline.features.filter((x) => x.id !== f.id) })}
        >
          ×
        </button>
      </div>
      {#if expanded === f.id}
        <div class="detail">
          <FeatureEditor
            feature={f}
            {timeline}
            {onOpenTool}
            sources={timeline.features.slice(0, i).filter((x) => patternSource(x) && x.enabled)}
            onChange={patch}
          />
        </div>
      {/if}
    </div>
  {/each}

  {#if hideAddBar}
    {#if onRequestAdd}
      <button type="button" class="add-mod-btn" onclick={onRequestAdd}>
        + Aggiungi modificatore
      </button>
    {/if}
  {:else}
    <div class="row">
      <select aria-label="Nuova lavorazione" bind:value={kind}>
        {#each Object.entries(featureLabels).filter(([k]) => !k.startsWith('face_')) as [k, l]}
          <option value={k}>{l}</option>
        {/each}
      </select>
      <button
        type="button"
        class="primary"
        disabled={
          timeline.features.length >= 80 ||
          (kind === 'feature_pattern' && !timeline.features.some((f) => f.enabled && patternSource(f)))
        }
        onclick={add}
      >
        + Lavorazione
      </button>
    </div>
    <p class="muted">
      Fori, tasche e supporti standard operano dal piano superiore. Gli utensili XYZ hanno una base Z esplicita, in coordinate locali. Le lavorazioni auto vengono ripristinate al prossimo aggiornamento del case. Il kernel ricostruisce le lavorazioni nell’ordine indicato.
    </p>
  {/if}
</div>

<style>
  .timeline {
    display: grid;
    gap: 7px;
  }
  .base,
  .step {
    border: 1px solid #38495c;
    border-radius: 6px;
    padding: 7px 8px;
    background: #1b2530;
  }
  .base strong {
    font-size: 11px;
    color: #90d2c4;
  }
  .base-extrude {
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px solid #2b3a4b;
  }
  .base-extrude strong {
    font-size: 11px;
    color: #90d2c4;
  }
  .stepbar {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .stepbar button {
    padding: 4px 5px;
    font-size: 11px;
  }
  .stepname {
    flex: 1;
    min-width: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 1px 6px;
    align-items: center;
    text-align: left;
    background: transparent;
    border-color: transparent;
    padding: 2px 4px;
  }
  .stepname:hover {
    background: #243140;
  }
  .step-title {
    font-size: 11px;
    font-weight: 600;
    color: #dce7f2;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .step-caret {
    grid-row: span 2;
    color: #8ea4ba;
    font-size: 10px;
  }
  .step-summary {
    font-size: 10px;
    color: #8fb8c9;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .suppressed {
    opacity: 0.55;
  }
  .detail {
    padding-top: 6px;
    margin-top: 5px;
    border-top: 1px solid #2b3a4b;
  }
  .add-mod-btn {
    width: 100%;
    padding: 6px 10px;
    font-size: 11px;
    background: #20313d;
    border-style: dashed;
    border-color: #4a6b7d;
    color: #cbe6e2;
  }
  .add-mod-btn:hover {
    background: #263f47;
    border-color: #69c7b2;
  }
</style>
