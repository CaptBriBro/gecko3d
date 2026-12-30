<script lang="ts">
  import type { Project, CadObject, Mesh } from '$lib/models/project';
  import type { JointResult, JointSettings } from '$lib/models/joints';
  import type { StudioToolId } from '$lib/editor/studioMenu';
  import {
    alignCadObjects,
    getCadBoundsMm,
    suggestJointSettings,
    validateJointFit
  } from '$lib/editor/inspectorHelpers';
  import { api } from '$lib/services/api';
  import DimensionInput from './DimensionInput.svelte';
  import PreviewInspector from './PreviewInspector.svelte';

  let {
    project,
    onApply,
    onOpenTool
  }: {
    project: Project;
    onApply: (objects: CadObject[]) => void;
    onOpenTool?: (tool: StudioToolId) => void;
  } = $props();

  const defaults: JointSettings = {
    lower_id: '',
    upper_id: '',
    kind: 'peg',
    automatic: true,
    count: 1,
    x: 0,
    y: 0,
    diameter: 3,
    depth: 3,
    clearance: 0.25,
    width: 8,
    length: 5,
    taper: 0.65,
    angle: 0
  };

  let settings = $state<JointSettings>({ ...defaults });
  let busy = $state(false);
  let message = $state('');
  let error = $state('');
  let previewResult = $state<JointResult | null>(null);
  let previewBase = $state.raw<Project | null>(null);
  let previewMeshes = $state.raw<Mesh[]>([]);
  let alignOnApply = $state(true);

  let bodies = $derived(
    project.cad_objects.filter(
      (o) =>
        ['parametric', 'box', 'cylinder', 'extrusion'].includes(o.type) &&
        !o.generated_group &&
        !o.template_id &&
        !o.assembly_instance_id &&
        !o.reference_kind &&
        !o.cuts.length &&
        o.rotation.every((v) => Math.abs(v) < 1e-8) &&
        o.scale.every((v) => Math.abs(v - 1) < 1e-8)
    )
  );
  let lowerObj = $derived(bodies.find((o) => o.id === settings.lower_id));
  let upperObj = $derived(bodies.find((o) => o.id === settings.upper_id));
  let lowerBounds = $derived(lowerObj ? getCadBoundsMm(lowerObj) : null);
  let upperBounds = $derived(upperObj ? getCadBoundsMm(upperObj) : null);
  let recipes = $derived(
    Object.entries(lowerObj?.joint_recipes ?? {}).filter(([, r]) => r.upper_id === settings.upper_id)
  );
  let polygon = $derived(settings.kind === 'tongue' || settings.kind === 'trapezoid');
  let fitWarning = $derived(
    lowerObj && upperObj ? validateJointFit(lowerObj, upperObj, settings) : null
  );
  let posLimits = $derived.by(() => {
    const minW = lowerBounds && upperBounds ? Math.min(lowerBounds.width, upperBounds.width) : 30;
    const minL = lowerBounds && upperBounds ? Math.min(lowerBounds.length, upperBounds.length) : 30;
    const rx = Math.max(1, Math.floor((minW / 2) * 2) / 2);
    const ry = Math.max(1, Math.floor((minL / 2) * 2) / 2);
    return { x: rx, y: ry };
  });
  let previewStale = $state(false);

  function fmt(n: number): string {
    return String(Number(n.toFixed(1)));
  }

  function invalidatePreview() {
    previewResult = null;
    previewBase = null;
    previewMeshes = [];
    previewStale = false;
    error = '';
    message = '';
  }

  function markStaleOrReset(keepPreview = false) {
    if (keepPreview && previewResult) {
      previewStale = true;
      error = '';
      message = 'Posizione modificata: premi "Aggiorna anteprima 3D" per ricalcolare.';
      return;
    }
    invalidatePreview();
  }

  function patchSetting<K extends keyof JointSettings>(key: K, value: JointSettings[K]) {
    settings = { ...settings, [key]: value };
    invalidatePreview();
  }

  function setManualPosition(x: number, y: number, recompute = false) {
    const nx = Number((Math.round(x * 2) / 2).toFixed(2));
    const ny = Number((Math.round(y * 2) / 2).toFixed(2));
    settings = { ...settings, automatic: false, x: nx, y: ny };
    if (recompute && lowerObj && upperObj && !busy) {
      void computePreview();
    } else {
      markStaleOrReset(true);
    }
  }

  function load(id: string) {
    const recipe = recipes.find(([k]) => k === id)?.[1];
    settings = recipe
      ? { ...defaults, ...recipe, replace_joint_id: id }
      : { ...settings, replace_joint_id: null };
    invalidatePreview();
  }

  function handleAlign(mode: 'stack' | 'side-by-side') {
    if (!lowerObj || !upperObj) return;
    const movedUpper = alignCadObjects(lowerObj, upperObj, mode);
    onApply(project.cad_objects.map((o) => (o.id === movedUpper.id ? movedUpper : o)));
    message =
      mode === 'stack'
        ? `${upperObj.name} impilato sopra ${lowerObj.name}.`
        : `${upperObj.name} affiancato a ${lowerObj.name} per la stampa.`;
    error = '';
  }

  function handleAutoFit() {
    if (!lowerObj || !upperObj) return;
    const suggested = suggestJointSettings(lowerObj, upperObj, settings.kind);
    settings = {
      ...settings,
      width: suggested.width,
      length: suggested.length,
      diameter: suggested.diameter,
      depth: suggested.depth,
      count: suggested.count
    };
    invalidatePreview();
    message = 'Misure adattate al pezzo più piccolo.';
  }

  async function computePreview() {
    if (!lowerObj || !upperObj || lowerObj.id === upperObj.id) return;
    busy = true;
    invalidatePreview();
    const snapshot = project;
    try {
      const r = await api.joint(snapshot, settings);
      const resLower = r.objects.find((o) => o.id === settings.lower_id);
      const resUpper = r.objects.find((o) => o.id === settings.upper_id);
      if (!resLower || !resUpper) throw Error('Pezzi risultanti mancanti.');

      const posedLower: CadObject = { ...resLower, position: [0, 0, 0] };
      const zOffset = Number.isFinite(r.assembly_offset_z)
        ? r.assembly_offset_z
        : resLower.timeline?.height ?? lowerBounds?.height ?? 0;
      const posedUpper: CadObject = { ...resUpper, position: [0, 0, zOffset] };

      const m = await api.mesh([posedLower, posedUpper]);
      if (m.errors.length) throw Error(m.errors.join('\n'));
      if (project !== snapshot) throw Error('Progetto modificato, ripeti il calcolo.');

      previewBase = snapshot;
      previewResult = r;
      previewMeshes = m.meshes;
      previewStale = false;
      message = r.warnings.join(' ');
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  function handlePreviewFacePick(hit: { id: string; point: [number, number, number]; normal: [number, number, number] }) {
    if (hit.id !== settings.lower_id) return;
    setManualPosition(hit.point[0], hit.point[1], true);
  }

  function applyPreview() {
    if (!previewResult || previewBase !== project || previewStale) return;
    let nextObjects = previewResult.objects;
    if (alignOnApply) {
      const resLower = nextObjects.find((o) => o.id === settings.lower_id);
      const resUpper = nextObjects.find((o) => o.id === settings.upper_id);
      if (resLower && resUpper) {
        const stacked = alignCadObjects(resLower, resUpper, 'stack');
        nextObjects = nextObjects.map((o) => (o.id === stacked.id ? stacked : o));
      }
    }
    const warn = previewResult.warnings.join(' ');
    const appliedJointId = previewResult.joint_id;
    previewResult = null;
    previewBase = null;
    previewMeshes = [];
    previewStale = false;
    if (appliedJointId) settings = { ...settings, replace_joint_id: appliedJointId };
    onApply(nextObjects);
    message = warn || 'Giunzione applicata.';
  }
</script>

<h3>Smart Joint · giunzioni stampabili</h3>

{#if onOpenTool}
  <div class="face-step-banner">
    <span>Vuoi scegliere direttamente <b>2 facce nel 3D</b> (perni, incastri, cerniere, magneti)?</span>
    <button type="button" class="mini primary" onclick={() => onOpenTool('face-couple')}>
      Apri Accoppia due facce
    </button>
  </div>
{/if}

<p class="muted">
  Seleziona due solidi autonomi (non ruotati/scalati). I solidi base vengono convertiti in timeline mantenendo la geometria.
</p>

<label>
  Pezzo inferiore
  <select
    value={settings.lower_id}
    onchange={(e) => {
      settings = { ...settings, lower_id: e.currentTarget.value, replace_joint_id: null };
      invalidatePreview();
    }}
  >
    <option value="">Scegli…</option>
    {#each bodies as o (o.id)}
      <option value={o.id}>{o.name}</option>
    {/each}
  </select>
</label>

<label>
  Pezzo superiore
  <select
    value={settings.upper_id}
    onchange={(e) => {
      settings = { ...settings, upper_id: e.currentTarget.value, replace_joint_id: null };
      invalidatePreview();
    }}
  >
    <option value="">Scegli…</option>
    {#each bodies.filter((o) => o.id !== settings.lower_id) as o (o.id)}
      <option value={o.id}>{o.name}</option>
    {/each}
  </select>
</label>

{#if lowerObj && upperObj && lowerBounds && upperBounds}
  <div class="joint-dims">
    <span><b>{lowerObj.name}</b>: {fmt(lowerBounds.width)} × {fmt(lowerBounds.length)} × {fmt(lowerBounds.height)} mm</span>
    <span><b>{upperObj.name}</b>: {fmt(upperBounds.width)} × {fmt(upperBounds.length)} × {fmt(upperBounds.height)} mm</span>
  </div>
  <div class="joint-align-row">
    <button type="button" class="mini" onclick={() => handleAlign('stack')}>
      Allinea e impila (Z)
    </button>
    <button type="button" class="mini" onclick={() => handleAlign('side-by-side')}>
      Affianca (stampa)
    </button>
    <button type="button" class="mini" onclick={handleAutoFit}>
      Adatta misure
    </button>
  </div>
{/if}

<label>
  Operazione
  <select value={settings.replace_joint_id ?? ''} onchange={(e) => load(e.currentTarget.value)}>
    <option value="">Nuova coppia di lavorazioni</option>
    {#each recipes as [id, r] (id)}
      <option value={id}>Rigenera · {r.kind} · {id.slice(-8)}</option>
    {/each}
  </select>
</label>

<label>
  Fissaggio
  <select
    value={settings.kind}
    onchange={(e) => patchSetting('kind', e.currentTarget.value as JointSettings['kind'])}
  >
    <option value="peg">Perno e sede cieca</option>
    <option value="screw">Vite · pilota e passante</option>
    <option value="tongue">Incastro rettangolare</option>
    <option value="trapezoid">Incastro trapezoidale orientato</option>
  </select>
</label>

{#if fitWarning}
  <p class="warning">{fitWarning}</p>
{/if}

<div class="section-head">
  <h3>Posizione giunzione</h3>
  <button
    type="button"
    class="mini link-btn"
    disabled={!lowerObj || !upperObj}
    onclick={() => setManualPosition(0, 0, !!previewResult)}
  >
    Centra (0, 0)
  </button>
</div>

<div class="cad2d-tool-group" style="margin:4px 0 6px">
  <button
    type="button"
    class="mini"
    class:toggled={settings.automatic}
    onclick={() => patchSetting('automatic', true)}
  >
    Automatica
  </button>
  <button
    type="button"
    class="mini"
    class:toggled={!settings.automatic}
    onclick={() => {
      if (settings.automatic) {
        settings = { ...settings, automatic: false, x: 0, y: 0 };
        markStaleOrReset(true);
      }
    }}
  >
    Manuale (X, Y)
  </button>
</div>

{#if settings.automatic}
  <DimensionInput
    label="Numero giunzioni"
    value={settings.count ?? 1}
    min={1}
    max={4}
    step={1}
    onChange={(v) => patchSetting('count', v)}
  />
{:else}
  <div class="joint-dims" style="margin:4px 0 6px">
    <label class="opacity-row compact-opacity">
      <span>X: <b>{fmt(settings.x)} mm</b></span>
      <input
        type="range"
        min={-posLimits.x}
        max={posLimits.x}
        step="0.5"
        value={settings.x}
        oninput={(e) => setManualPosition(Number(e.currentTarget.value), settings.y)}
      />
    </label>
    <label class="opacity-row compact-opacity">
      <span>Y: <b>{fmt(settings.y)} mm</b></span>
      <input
        type="range"
        min={-posLimits.y}
        max={posLimits.y}
        step="0.5"
        value={settings.y}
        oninput={(e) => setManualPosition(settings.x, Number(e.currentTarget.value))}
      />
    </label>
  </div>
{/if}

<div class="fields">
  {#if !settings.automatic}
    <DimensionInput
      label="X locale (mm)"
      value={settings.x}
      min={-1000}
      max={1000}
      step={0.5}
      onChange={(v) => setManualPosition(v, settings.y)}
    />
    <DimensionInput
      label="Y locale (mm)"
      value={settings.y}
      min={-1000}
      max={1000}
      step={0.5}
      onChange={(v) => setManualPosition(settings.x, v)}
    />
  {/if}
  {#if polygon}
    <DimensionInput
      label="Larghezza"
      value={settings.width}
      min={2}
      max={40}
      onChange={(v) => patchSetting('width', v)}
    />
    <DimensionInput
      label="Lunghezza"
      value={settings.length}
      min={2}
      max={40}
      onChange={(v) => patchSetting('length', v)}
    />
    <DimensionInput
      label="Rotazione profilo °"
      value={settings.angle}
      min={-360}
      max={360}
      onChange={(v) => patchSetting('angle', v)}
    />
    {#if settings.kind === 'trapezoid'}
      <DimensionInput
        label="Rapporto lato stretto"
        value={settings.taper}
        min={0.3}
        max={0.95}
        step={0.05}
        onChange={(v) => patchSetting('taper', v)}
      />
    {/if}
  {:else}
    <DimensionInput
      label="Diametro nominale"
      value={settings.diameter}
      min={1.5}
      max={20}
      onChange={(v) => patchSetting('diameter', v)}
    />
  {/if}
  <DimensionInput
    label="Profondità"
    value={settings.depth}
    min={0.5}
    max={30}
    onChange={(v) => patchSetting('depth', v)}
  />
  <DimensionInput
    label="Gioco per lato"
    value={settings.clearance}
    min={0.1}
    max={2}
    step={0.05}
    onChange={(v) => patchSetting('clearance', v)}
  />
</div>

<div class="row">
  <button
    type="button"
    class="primary"
    disabled={busy || !lowerObj || !upperObj || lowerObj.id === upperObj.id}
    onclick={computePreview}
  >
    {busy ? 'Calcolo…' : previewResult ? 'Aggiorna anteprima 3D' : 'Calcola anteprima 3D'}
  </button>
</div>

{#if error}
  <p class="error">{error}</p>
{/if}

{#if previewResult}
  {@const partLabels = Object.fromEntries(previewResult.objects.map((o) => [o.id, o.name]))}
  <div class="joint-preview-box">
    <PreviewInspector
      meshes={previewMeshes}
      {partLabels}
      movableId={settings.upper_id}
      explodeDir={[0, 0, 1]}
      explodeMm={6}
      title="Anteprima giunzione 3D"
      height={240}
      facePickActive={true}
      onFacePick={handlePreviewFacePick}
    />
    <p class="muted compact-hint" style="margin:0">
      Clicca sul pezzo inferiore qui sopra per spostare la giunzione in quel punto.
    </p>
    <label class="check" style="margin:0">
      <input type="checkbox" bind:checked={alignOnApply} />
      Allinea e impila anche nella scena
    </label>
    <button
      type="button"
      class="primary"
      disabled={project !== previewBase || previewStale || busy}
      onclick={applyPreview}
    >
      {previewStale ? 'Aggiorna prima l’anteprima' : 'Applica giunzione'}
    </button>
  </div>
{/if}

{#if message}
  <p class="muted">{message}</p>
{/if}
