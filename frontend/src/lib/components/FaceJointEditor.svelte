<script lang="ts">
  import type { BodyTimeline, Feature } from '$lib/models/parametric';
  import type { CouplingFields } from '$lib/models/face';
  import {
    faceLocalToReference,
    getFaceFrame,
    getTimelineBounds,
    referenceToFaceLocal,
    type PlacedFeature
  } from '$lib/editor/facePlacement';
  import FeatureFacePlacer from './FeatureFacePlacer.svelte';
  import DimensionInput from './DimensionInput.svelte';

  type FaceJointFeature = Extract<Feature, { kind: 'face_joint' }>;

  let {
    timeline,
    feature,
    onChange
  }: {
    timeline: BodyTimeline | null;
    feature: FaceJointFeature;
    onChange: (f: Feature) => void;
  } = $props();

  const STYLES: [CouplingFields['style'], string][] = [
    ['peg', 'Perno / sede'],
    ['dovetail', 'Coda di rondine'],
    ['tongue', 'Incastro rettangolare'],
    ['trapezoid', 'Incastro trapezoidale'],
    ['snap', 'Snap-fit a gancio'],
    ['magnet', 'Sede magnete'],
    ['screw', 'Foro vite / pilota']
  ];

  let bounds = $derived(timeline ? getTimelineBounds(timeline, feature.id) : null);
  let loc = $derived(
    bounds
      ? referenceToFaceLocal(bounds, feature.reference)
      : { face: '+X' as const, x: 0, y: 0 }
  );

  let isRound = $derived(['peg', 'magnet', 'screw'].includes(feature.style));
  let roleLabels = $derived(
    feature.style === 'dovetail'
      ? { a: 'Guida sporgente', b: 'Scasso / canale' }
      : feature.style === 'peg'
        ? { a: 'Perno sporgente', b: 'Foro / sede' }
        : feature.style === 'snap'
          ? { a: 'Linguetta a gancio', b: 'Sede / scasso' }
          : { a: 'Maschio', b: 'Femmina' }
  );

  let virtualFeature = $derived.by<PlacedFeature>(() => {
    const base = {
      id: feature.id,
      enabled: feature.enabled,
      face: loc.face,
      x: loc.x,
      y: loc.y,
      mirror_x: Boolean(feature.mirror_x),
      mirror_y: Boolean(feature.mirror_y)
    };
    if (isRound && feature.role === 'a' && feature.style === 'peg') {
      return { ...base, kind: 'boss', diameter: Math.max(1, feature.diameter), height: Math.max(0.5, feature.depth) };
    }
    if (isRound) {
      return { ...base, kind: 'hole', diameter: Math.max(1, feature.diameter), depth: Math.max(0.5, feature.depth), through: false };
    }
    return {
      ...base,
      kind: 'pocket',
      width: Math.max(1, feature.width),
      length: Math.max(1, feature.length),
      depth: Math.max(0.5, feature.depth),
      through: false
    };
  });

  function patch(changes: Partial<FaceJointFeature>) {
    onChange({ ...feature, ...changes });
  }

  function changeStyle(next: CouplingFields['style']) {
    const updates: Partial<FaceJointFeature> = { style: next, angle: 0, separation: 0 };
    if (next === 'snap') {
      updates.depth = Math.max(feature.depth, 6);
      updates.collar = Math.min(feature.collar, 1.2);
      updates.length = Math.min(feature.length, 6);
    }
    patch(updates);
  }

  function handlePlacePatch(changes: Partial<PlacedFeature>) {
    if (!bounds) return;
    const updates: Partial<FaceJointFeature> = {};
    if (changes.mirror_x !== undefined) updates.mirror_x = Boolean(changes.mirror_x);
    if (changes.mirror_y !== undefined) updates.mirror_y = Boolean(changes.mirror_y);
    const nextFace = changes.face ?? loc.face;
    const faceChanged = changes.face !== undefined && changes.face !== loc.face;
    const nextX = changes.x !== undefined ? changes.x : faceChanged ? 0 : loc.x;
    const nextY = changes.y !== undefined ? changes.y : faceChanged ? 0 : loc.y;
    if (faceChanged || changes.x !== undefined || changes.y !== undefined) {
      updates.reference = faceLocalToReference(bounds, nextFace, nextX, nextY);
    }
    if (Object.keys(updates).length) patch(updates);
  }

  function setFullLength() {
    if (!bounds) return;
    const frame = getFaceFrame(bounds, loc.face);
    patch({
      width: Number(frame.width.toFixed(2)),
      reference: faceLocalToReference(bounds, loc.face, 0, loc.y)
    });
  }
</script>

<div class="fj-editor">
  <div class="fj-role-row" role="group" aria-label="Tipo giunzione">
    <button
      type="button"
      class="fj-role-btn male"
      class:active={feature.role === 'a'}
      onclick={() => patch({ role: 'a' })}
    >
      {roleLabels.a}
    </button>
    <button
      type="button"
      class="fj-role-btn female"
      class:active={feature.role === 'b'}
      onclick={() => patch({ role: 'b' })}
    >
      {roleLabels.b}
    </button>
  </div>

  <label>
    Stile giunzione
    <select value={feature.style} onchange={(e) => changeStyle(e.currentTarget.value as CouplingFields['style'])}>
      {#each STYLES as [k, label]}
        <option value={k}>{label}</option>
      {/each}
    </select>
  </label>

  {#if timeline}
    <FeatureFacePlacer
      {timeline}
      feature={virtualFeature}
      previewShape={feature.style === 'dovetail' || feature.style === 'trapezoid' ? feature.style : isRound ? 'circle' : 'rect'}
      taper={feature.taper}
      onPatch={handlePlacePatch}
    />
  {/if}

  {#if ['dovetail', 'tongue', 'trapezoid'].includes(feature.style) && bounds}
    <button type="button" class="fj-full-btn" onclick={setFullLength}>
      Tutta lunghezza faccia ({Number(getFaceFrame(bounds, loc.face).width.toFixed(1))} mm)
    </button>
  {/if}

  {#if feature.style === 'snap'}
    <div class="fj-rot-row" role="group" aria-label="Rotazione gancio snap-fit">
      <span class="fj-rot-label">Orientamento</span>
      {#each [[0, '0° ↑'], [90, '90° ←'], [180, '180° ↓'], [270, '270° →']] as [deg, lbl]}
        <button
          type="button"
          class="fj-rot-btn"
          class:active={Math.abs((feature.angle ?? 0) - Number(deg)) < 0.5}
          onclick={() => patch({ angle: Number(deg) })}
        >
          {lbl}
        </button>
      {/each}
    </div>
  {/if}

  <div class="fields">
    <DimensionInput label="Centro U" value={loc.x} onChange={(v) => handlePlacePatch({ x: v })} />
    <DimensionInput label="Centro V" value={loc.y} onChange={(v) => handlePlacePatch({ y: v })} />
    <DimensionInput label="Profondità mm" value={feature.depth} min={0.5} max={30} step={0.1} onChange={(v) => patch({ depth: v })} />
    {#if isRound}
      <DimensionInput label="Diametro mm" value={feature.diameter} min={1} max={40} step={0.1} onChange={(v) => patch({ diameter: v })} />
    {:else}
      <DimensionInput label="Larghezza U" value={feature.width} min={2} max={100} step={0.5} onChange={(v) => patch({ width: v })} />
      <DimensionInput label="Lunghezza V" value={feature.length} min={2} max={100} step={0.5} onChange={(v) => patch({ length: v })} />
    {/if}
    {#if feature.style === 'dovetail' || feature.style === 'trapezoid'}
      <DimensionInput label="Rapporto lati" value={feature.taper} min={0.3} max={1} step={0.05} onChange={(v) => patch({ taper: v })} />
    {/if}
    {#if feature.style === 'snap' || feature.style === 'gasket'}
      <DimensionInput
        label={feature.style === 'snap' ? 'Sporgenza gancio' : 'Larghezza scanalatura'}
        value={feature.collar}
        min={0.5}
        max={8}
        step={0.1}
        onChange={(v) => patch({ collar: v })}
      />
    {/if}
    {#if feature.style === 'snap'}
      <DimensionInput label="Rotazione °" value={feature.angle ?? 0} min={0} max={360} step={15} onChange={(v) => patch({ angle: v })} />
    {/if}
    {#if feature.style === 'screw'}
      <DimensionInput label="Spessore passante" value={feature.wall_b} min={1} max={50} step={0.5} onChange={(v) => patch({ wall_b: v })} />
    {/if}
    <DimensionInput label="Gioco per lato" value={feature.clearance} min={0.05} max={1} step={0.05} onChange={(v) => patch({ clearance: v })} />
    <DimensionInput label="Materiale minimo" value={feature.backing} min={0.5} max={8} step={0.1} onChange={(v) => patch({ backing: v })} />
  </div>
</div>

<style>
  .fj-editor {
    display: grid;
    gap: 7px;
  }
  .fj-role-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5px;
  }
  .fj-role-btn {
    padding: 5px 6px;
    font-size: 11px;
    border-radius: 5px;
    background: #1a2634;
    border: 1px solid #354759;
    color: #c7d6e4;
  }
  .fj-role-btn.male.active {
    background: #1c413a;
    border-color: #4fd1b5;
    color: #c9fff1;
  }
  .fj-role-btn.female.active {
    background: #462f1c;
    border-color: #f29c5c;
    color: #ffe2ca;
  }
  .fj-full-btn {
    width: 100%;
    padding: 5px 8px;
    font-size: 11px;
    background: #20313d;
    border: 1px dashed #4a6b7d;
    color: #cbe6e2;
    border-radius: 5px;
  }
  .fj-full-btn:hover {
    background: #263f47;
    border-color: #69c7b2;
  }
  .fj-rot-row {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-wrap: wrap;
  }
  .fj-rot-label {
    font-size: 10px;
    color: #93abc2;
    margin-right: 2px;
  }
  .fj-rot-btn {
    padding: 3px 6px;
    font-size: 10px;
    background: #1a2634;
    border: 1px solid #354759;
    color: #c7d6e4;
    border-radius: 4px;
  }
  .fj-rot-btn.active {
    background: #1c413a;
    border-color: #4fd1b5;
    color: #c9fff1;
  }
</style>
