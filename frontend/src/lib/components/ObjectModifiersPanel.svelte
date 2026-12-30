<script lang="ts">
  import { featureLabels } from '$lib/models/parametric';
  import type { CadObject, Project } from '$lib/models/project';
  import type { ModifierKind, StudioToolId } from '$lib/editor/studioMenu';
  import { MODIFIER_CATEGORIES, QUICK_MODIFIER_KINDS } from '$lib/editor/inspectorHelpers';

  let {
    project,
    current,
    canParametricModify,
    onAddModifier,
    onAddPresetHole,
    onAddBooleanHole,
    onCut,
    onPatchCad,
    onOpenTool
  }: {
    project: Project;
    current: CadObject;
    canParametricModify: boolean;
    onAddModifier: (id: string, kind: ModifierKind) => void;
    onAddPresetHole?: (id: string, diameter: number) => void;
    onAddBooleanHole: (id: string) => void;
    onCut: (targetId: string, cutterId: string) => void;
    onPatchCad: (id: string, patch: Partial<CadObject>) => void;
    onOpenTool: (tool: StudioToolId) => void;
  } = $props();

  const extraModifierChoices = (Object.entries(featureLabels) as [string, string][]).filter(
    ([k]) =>
      !k.startsWith('face_') &&
      k !== 'feature_pattern' &&
      !QUICK_MODIFIER_KINDS.has(k as ModifierKind)
  ) as [ModifierKind, string][];

  const holePresets = [
    { label: 'M2', d: 2.2 },
    { label: 'M3', d: 3.2 },
    { label: 'M4', d: 4.2 },
    { label: 'M5', d: 5.2 }
  ];

  let extraModifier = $state<ModifierKind>(extraModifierChoices[0]?.[0] ?? 'prism_cut');
  let cutter = $state('');
  let cutCandidates = $derived(
    project.cad_objects.filter((o) => o.id !== current.id && o.type !== 'line')
  );
</script>

{#if canParametricModify}
  {#if current.type !== 'parametric'}
    <p class="muted compact-hint">
      Al primo modificatore il solido diventa parametrico mantenendo la posizione.
    </p>
  {/if}

  {#each MODIFIER_CATEGORIES as cat (cat.id)}
    <div class="mod-group">
      <h3>{cat.title}</h3>
      <div class="mod-grid">
        {#each cat.items as item (item.kind)}
          <button
            type="button"
            class="mod-card"
            onclick={() => onAddModifier(current.id, item.kind)}
          >
            <strong>{item.title}</strong>
            <small>{item.desc}</small>
          </button>
        {/each}
        {#if cat.id === 'holes'}
          <button type="button" class="mod-card" onclick={() => onOpenTool('face-fastener')}>
            <strong>Sede magnete / vite…</strong>
            <small>Magnete, inserto, dado, lamatura (1/2/4)</small>
          </button>
          <button type="button" class="mod-card" onclick={() => onAddBooleanHole(current.id)}>
            <strong>Foro booleano</strong>
            <small>Sottrai un cilindro indipendente</small>
          </button>
        {:else if cat.id === 'cuts'}
          <button type="button" class="mod-card" onclick={() => onOpenTool('face-grid')}>
            <strong>Griglia su faccia…</strong>
            <small>Esagonale, quadrata, tonda o Voronoi</small>
          </button>
          <button type="button" class="mod-card" onclick={() => onOpenTool('face-opening')}>
            <strong>Apertura su faccia…</strong>
            <small>Finestra rettangolare su parete piana</small>
          </button>
          <button type="button" class="mod-card" onclick={() => onOpenTool('face-hatch')}>
            <strong>Sportello / Cartuccia…</strong>
            <small>Pannello scorrevole o inserto rimovibile</small>
          </button>
        {/if}
      </div>
      {#if cat.id === 'holes' && onAddPresetHole}
        <div class="preset-holes-row">
          <span class="muted">Fori vite rapidi:</span>
          {#each holePresets as preset (preset.label)}
            <button
              type="button"
              class="mini"
              onclick={() => onAddPresetHole!(current.id, preset.d)}
              title={`Foro passante Ø ${preset.d} mm`}
            >
              {preset.label}
            </button>
          {/each}
        </div>
      {/if}
    </div>
  {/each}
{/if}

<div class="mod-group">
  <h3>Giunzioni e incastri</h3>
  <div class="mod-grid">
    <button type="button" class="mod-card" onclick={() => onOpenTool('face-couple')}>
      <strong>Perni / code di rondine…</strong>
      <small>Singolo pezzo o coppia A + B</small>
    </button>
    <button type="button" class="mod-card" onclick={() => onOpenTool('joints')}>
      <strong>Giunzioni complete…</strong>
      <small>Incastri, code di rondine, cerniere</small>
    </button>
  </div>
</div>

<details class="mod-advanced">
  <summary>Avanzati e sottrazione booleana</summary>
  <div class="mod-advanced-body">
    {#if canParametricModify}
      <div class="adv-sub">
        <span class="muted">Altre lavorazioni parametriche</span>
        <div class="row">
          <select bind:value={extraModifier} aria-label="Altra lavorazione parametrica">
            {#each extraModifierChoices as [kind, label] (kind)}
              <option value={kind}>{label}</option>
            {/each}
          </select>
          <button
            type="button"
            class="mini primary"
            onclick={() => onAddModifier(current.id, extraModifier)}
          >
            + Aggiungi
          </button>
        </div>
      </div>
    {/if}

    <div class="adv-sub">
      <span class="muted">Sottrai un altro oggetto ({current.cuts.length})</span>
      {#each current.cuts as cutId (cutId)}
        <div class="row cut-row">
          <span style="flex:1">
            {project.cad_objects.find((o) => o.id === cutId)?.name ?? cutId}
          </span>
          <button
            type="button"
            class="mini"
            title="Rimuovi sottrazione"
            onclick={() =>
              onPatchCad(current.id, { cuts: current.cuts.filter((c) => c !== cutId) })}
          >
            ×
          </button>
        </div>
      {/each}
      <div class="row">
        <select bind:value={cutter} aria-label="Oggetto da sottrarre">
          <option value="">Scegli oggetto…</option>
          {#each cutCandidates as o (o.id)}
            <option value={o.id}>{o.name}</option>
          {/each}
        </select>
        <button
          type="button"
          class="mini"
          disabled={!cutter || current.type === 'line'}
          onclick={() => {
            onCut(current.id, cutter);
            cutter = '';
          }}
        >
          Sottrai
        </button>
      </div>
    </div>
  </div>
</details>
