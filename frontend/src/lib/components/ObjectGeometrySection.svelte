<script lang="ts">
  import type { BodyTimeline } from '$lib/models/parametric';
  import type { CadObject, Vec3 } from '$lib/models/project';
  import { degToRad, radToDeg, type StudioToolId } from '$lib/editor/studioMenu';
  import {
    applyScaleChange,
    getProfileBounds,
    isIdentityScale,
    isUniformScale
  } from '$lib/editor/inspectorHelpers';

  let {
    current,
    onPatchCad,
    onUpdateTimeline,
    onOpenTool,
    onOpenSketch
  }: {
    current: CadObject;
    onPatchCad: (id: string, patch: Partial<CadObject>) => void;
    onUpdateTimeline: (id: string, timeline: BodyTimeline) => void;
    onOpenTool: (tool: StudioToolId) => void;
    onOpenSketch?: () => void;
  } = $props();

  let uniformScale = $state(true);
  let lastId = '';

  $effect(() => {
    if (current.id !== lastId) {
      lastId = current.id;
      uniformScale = isUniformScale(current.scale);
    }
  });

  const axes = ['X', 'Y', 'Z'] as const;
  const paramLabels: Record<string, string> = {
    width: 'Largh.',
    depth: 'Prof.',
    height: 'Alt.',
    radius: 'Raggio'
  };

  let numericParams = $derived(
    Object.entries(current.params).filter(([, v]) => typeof v === 'number') as [string, number][]
  );
  let hasPosOffset = $derived(current.position.some((v) => Math.abs(v) > 1e-4));
  let hasRotOffset = $derived(current.rotation.some((v) => Math.abs(v) > 1e-4));
  let scaleIsIdentity = $derived(isIdentityScale(current.scale));
  let scaleSummary = $derived(
    isUniformScale(current.scale)
      ? `${Math.round(current.scale[0] * 100)}% · ${Number(current.scale[0].toFixed(2))}×`
      : current.scale.map((v) => `${Number(v.toFixed(2))}×`).join(' · ')
  );
  let profileBounds = $derived(current.timeline ? getProfileBounds(current.timeline.profile) : null);

  function fmt(n: number): string {
    return String(Number(n.toFixed(2)));
  }

  function updateTimelineRect(key: 'width' | 'length', val: number) {
    const tl = current.timeline;
    if (!tl || tl.profile.kind !== 'rectangle' || !Number.isFinite(val) || val <= 0) return;
    onUpdateTimeline(current.id, { ...tl, profile: { ...tl.profile, [key]: val } });
  }

  function updateTimelineRadius(val: number) {
    const tl = current.timeline;
    if (!tl || tl.profile.kind !== 'circle' || !Number.isFinite(val) || val <= 0) return;
    onUpdateTimeline(current.id, { ...tl, profile: { ...tl.profile, radius: val } });
  }

  function updateTimelineHeight(val: number) {
    const tl = current.timeline;
    if (!tl || !Number.isFinite(val) || val <= 0) return;
    onUpdateTimeline(current.id, { ...tl, height: val });
  }

  function setPosition(axis: number, val: number) {
    if (!Number.isFinite(val)) return;
    const next: Vec3 = [...current.position];
    next[axis] = val;
    onPatchCad(current.id, { position: next });
  }

  function setRotationDeg(axis: number, deg: number) {
    if (!Number.isFinite(deg)) return;
    const next: Vec3 = [...current.rotation];
    next[axis] = degToRad(deg);
    onPatchCad(current.id, { rotation: next });
  }

  function setScale(axis: 0 | 1 | 2, val: number) {
    const next = applyScaleChange(current.scale, axis, val, uniformScale);
    if (next !== current.scale) {
      onPatchCad(current.id, { scale: next });
    }
  }
</script>

{#if current.coupling_pin}
  <p class="warning">Perno collegato: modifica la coppia in Accoppia due facce.</p>
  <button type="button" onclick={() => onOpenTool('face-couple')}>Apri Accoppia facce</button>
{:else if current.face_part_recipe}
  <p class="warning">
    Posa e geometria dipendono dalla lavorazione sul supporto. Usa Lavorazioni su faccia.
  </p>
  <button type="button" onclick={() => onOpenTool('face-attach')}>
    Apri Lavorazioni su faccia
  </button>
{:else}
  <div class="section-head">
    <h3>Posizione (mm)</h3>
    {#if hasPosOffset}
      <button
        type="button"
        class="mini link-btn"
        onclick={() => onPatchCad(current.id, { position: [0, 0, 0] })}
      >
        Reset 0
      </button>
    {/if}
  </div>
  <div class="vec3-row">
    {#each axes as axis, j}
      <label class="vec3-cell">
        <span class="axis-tag axis-{axis.toLowerCase()}">{axis}</span>
        <input
          type="number"
          step="0.5"
          value={Number(current.position[j].toFixed(2))}
          onchange={(e) => setPosition(j, e.currentTarget.valueAsNumber)}
        />
      </label>
    {/each}
  </div>

  <div class="section-head">
    <h3>Rotazione (°)</h3>
    {#if hasRotOffset}
      <button
        type="button"
        class="mini link-btn"
        onclick={() => onPatchCad(current.id, { rotation: [0, 0, 0] })}
      >
        Reset 0°
      </button>
    {/if}
  </div>
  <div class="vec3-row">
    {#each axes as axis, j}
      <label class="vec3-cell">
        <span class="axis-tag axis-{axis.toLowerCase()}">{axis}</span>
        <input
          type="number"
          step="5"
          value={Number(radToDeg(current.rotation[j]).toFixed(1))}
          onchange={(e) => setRotationDeg(j, e.currentTarget.valueAsNumber)}
        />
      </label>
    {/each}
  </div>

  {#if current.type === 'parametric' && current.timeline}
    <div class="section-head">
      <h3>Dimensioni (mm)</h3>
    </div>
    {#if current.timeline.profile.kind === 'rectangle'}
      <div class="dim-grid cols-3">
        <label>
          Largh.
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.profile.width.toFixed(3))}
            onchange={(e) => updateTimelineRect('width', e.currentTarget.valueAsNumber)}
          />
        </label>
        <label>
          Lungh.
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.profile.length.toFixed(3))}
            onchange={(e) => updateTimelineRect('length', e.currentTarget.valueAsNumber)}
          />
        </label>
        <label>
          Alt.
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.height.toFixed(3))}
            onchange={(e) => updateTimelineHeight(e.currentTarget.valueAsNumber)}
          />
        </label>
      </div>
    {:else if current.timeline.profile.kind === 'circle'}
      <div class="dim-grid cols-2">
        <label>
          Raggio
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.profile.radius.toFixed(3))}
            onchange={(e) => updateTimelineRadius(e.currentTarget.valueAsNumber)}
          />
        </label>
        <label>
          Alt.
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.height.toFixed(3))}
            onchange={(e) => updateTimelineHeight(e.currentTarget.valueAsNumber)}
          />
        </label>
      </div>
      <div class="dim-note">
        <span>Ø = <b>{fmt(current.timeline.profile.radius * 2)} mm</b></span>
      </div>
    {:else}
      <div class="profile-summary-row">
        <span class="profile-chip">
          {#if profileBounds}
            Profilo XY: <b>{fmt(profileBounds.width)} × {fmt(profileBounds.length)} mm</b>
          {:else}
            Profilo {current.timeline.profile.kind === 'polygon' ? 'poligonale' : 'misto'}
          {/if}
        </span>
        {#if onOpenSketch}
          <button type="button" class="mini" onclick={onOpenSketch}>Schizzo 2D…</button>
        {/if}
      </div>
      <div class="dim-grid cols-2">
        <label>
          Altezza (mm)
          <input
            type="number"
            step="0.5"
            min="0.01"
            value={Number(current.timeline.height.toFixed(3))}
            onchange={(e) => updateTimelineHeight(e.currentTarget.valueAsNumber)}
          />
        </label>
      </div>
    {/if}
  {:else if numericParams.length > 0}
    <div class="section-head">
      <h3>Dimensioni (mm)</h3>
    </div>
    <div class="dim-grid {numericParams.length >= 3 ? 'cols-3' : 'cols-2'}">
      {#each numericParams as [k, v] (k)}
        <label>
          {paramLabels[k] ?? k}
          <input
            type="number"
            step="0.5"
            min="0.001"
            value={Number(v.toFixed(3))}
            onchange={(e) => {
              const n = e.currentTarget.valueAsNumber;
              if (!Number.isFinite(n) || n <= 0) return;
              onPatchCad(current.id, { params: { ...current.params, [k]: n } });
            }}
          />
        </label>
      {/each}
    </div>
  {/if}

  <details class="scale-details">
    <summary>
      <span>Scala (moltiplicatore ×)</span>
      <span class="scale-badge" class:modified={!scaleIsIdentity}>{scaleSummary}</span>
    </summary>
    <div class="scale-body">
      <p class="muted compact-hint">
        Per misure esatte usa <b>Dimensioni (mm)</b>. La scala moltiplica l’intero pezzo.
      </p>
      <div class="scale-controls">
        <label class="check">
          <input type="checkbox" bind:checked={uniformScale} />
          Proporzionale (X=Y=Z)
        </label>
        {#if !scaleIsIdentity}
          <button
            type="button"
            class="mini"
            onclick={() => onPatchCad(current.id, { scale: [1, 1, 1] })}
          >
            Reset 1×
          </button>
        {/if}
      </div>
      {#if uniformScale}
        <div class="scale-uniform-row">
          <label class="vec3-cell" style="flex:1">
            <span class="axis-tag">×</span>
            <input
              type="number"
              step="0.1"
              min="0.05"
              value={Number(current.scale[0].toFixed(3))}
              onchange={(e) => setScale(0, e.currentTarget.valueAsNumber)}
            />
          </label>
          <span class="muted">{Math.round(current.scale[0] * 100)}%</span>
        </div>
      {:else}
        <div class="vec3-row">
          {#each axes as axis, j}
            <label class="vec3-cell">
              <span class="axis-tag axis-{axis.toLowerCase()}">{axis}</span>
              <input
                type="number"
                step="0.1"
                min="0.05"
                value={Number(current.scale[j].toFixed(3))}
                onchange={(e) => setScale(j as 0 | 1 | 2, e.currentTarget.valueAsNumber)}
              />
            </label>
          {/each}
        </div>
      {/if}
    </div>
  </details>
{/if}
