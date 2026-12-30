<script lang="ts">
  import type { BodyTimeline, Feature } from '$lib/models/parametric';
  import {
    faceLocalToReference,
    getTimelineBounds,
    referenceToFaceLocal,
    type PlacedFeature
  } from '$lib/editor/facePlacement';
  import FeatureFacePlacer from './FeatureFacePlacer.svelte';
  import DimensionInput from './DimensionInput.svelte';

  type FaceAnyFeature = Extract<
    Feature,
    { kind: 'face_fastener' | 'face_grid' | 'face_opening' | 'face_hatch' | 'face_cartridge' }
  >;

  let {
    timeline,
    feature,
    onChange,
    onOpenTool
  }: {
    timeline: BodyTimeline | null;
    feature: FaceAnyFeature;
    onChange: (f: Feature) => void;
    onOpenTool?: (tool: 'face-fastener' | 'face-grid' | 'face-opening' | 'face-hatch') => void;
  } = $props();

  let bounds = $derived(timeline ? getTimelineBounds(timeline, feature.id) : null);
  let loc = $derived(
    bounds ? referenceToFaceLocal(bounds, feature.reference) : { face: '+Z' as const, x: 0, y: 0 }
  );

  function patch(key: string, v: unknown) {
    onChange({ ...feature, [key]: v } as Feature);
  }

  let fastenerPlaced = $derived.by<PlacedFeature | null>(() => {
    if (feature.kind !== 'face_fastener') return null;
    const base = {
      id: feature.id,
      enabled: feature.enabled,
      face: loc.face,
      x: feature.x,
      y: feature.y,
      mirror_x: Boolean(feature.mirror_x),
      mirror_y: Boolean(feature.mirror_y)
    };
    if (feature.style === 'magnet_rect') {
      return {
        ...base,
        kind: 'pocket',
        width: Math.max(0.5, feature.diameter),
        length: Math.max(0.5, feature.length),
        depth: Math.max(0.3, feature.depth),
        through: false
      };
    }
    return {
      ...base,
      kind: 'hole',
      diameter: Math.max(0.5, feature.diameter),
      depth: Math.max(0.3, feature.depth),
      through: false
    };
  });

  function patchFastenerPlace(changes: Partial<PlacedFeature>) {
    if (feature.kind !== 'face_fastener') return;
    const updates: Record<string, unknown> = {};
    if (changes.x !== undefined) updates.x = changes.x;
    if (changes.y !== undefined) updates.y = changes.y;
    if (changes.mirror_x !== undefined) updates.mirror_x = Boolean(changes.mirror_x);
    if (changes.mirror_y !== undefined) updates.mirror_y = Boolean(changes.mirror_y);
    if (changes.face && changes.face !== loc.face && bounds) {
      updates.reference = faceLocalToReference(bounds, changes.face, 0, 0);
      updates.x = 0;
      updates.y = 0;
    }
    if (Object.keys(updates).length) onChange({ ...feature, ...updates } as Feature);
  }

  let toolForKind = $derived<'face-fastener' | 'face-grid' | 'face-opening' | 'face-hatch'>(
    feature.kind === 'face_fastener'
      ? 'face-fastener'
      : feature.kind === 'face_grid'
        ? 'face-grid'
        : feature.kind === 'face_opening'
          ? 'face-opening'
          : 'face-hatch'
  );
</script>

<div class="ff-editor">
  {#if feature.kind === 'face_fastener'}
    {#if timeline && fastenerPlaced}
      <FeatureFacePlacer {timeline} feature={fastenerPlaced} onPatch={patchFastenerPlace} />
    {/if}
    <label>
      Ferramenta
      <select value={feature.style} onchange={(e) => patch('style', e.currentTarget.value)}>
        <option value="magnet_round">Magnete cilindrico</option>
        <option value="magnet_rect">Magnete rettangolare</option>
        <option value="pilot">Foro pilota</option>
        <option value="heat_insert">Inserto termico</option>
        <option value="counterbore">Lamatura</option>
        <option value="nut_trap">Tasca dado</option>
        <option value="countersink">Svasatura conica</option>
      </select>
    </label>
    <div class="fields">
      <DimensionInput label="Offset U" value={feature.x} onChange={(v) => patch('x', v)} />
      <DimensionInput label="Offset V" value={feature.y} onChange={(v) => patch('y', v)} />
      <DimensionInput label="Diametro / tra facce" value={feature.diameter} min={1} max={40} step={0.1} onChange={(v) => patch('diameter', v)} />
      {#if feature.style === 'magnet_rect'}
        <DimensionInput label="Lunghezza" value={feature.length} min={1} max={40} step={0.1} onChange={(v) => patch('length', v)} />
      {/if}
      <DimensionInput label="Profondità" value={feature.depth} min={0.3} max={40} step={0.1} onChange={(v) => patch('depth', v)} />
      <DimensionInput label="Gioco" value={feature.clearance} min={0} max={1} step={0.05} onChange={(v) => patch('clearance', v)} />
      <DimensionInput label="Foro passante" value={feature.bore} min={0.5} max={20} step={0.1} onChange={(v) => patch('bore', v)} />
      <DimensionInput label="Materiale minimo" value={feature.backing} min={0.5} max={8} step={0.1} onChange={(v) => patch('backing', v)} />
      <DimensionInput label="Diametro colonnina" value={feature.boss_diameter} min={2} max={60} step={0.1} onChange={(v) => patch('boss_diameter', v)} />
      <DimensionInput label="Altezza colonnina" value={feature.boss_height} min={0} max={30} step={0.1} onChange={(v) => patch('boss_height', v)} />
    </div>
  {:else if feature.kind === 'face_grid'}
    <label>
      Pattern
      <select value={feature.pattern} onchange={(e) => patch('pattern', e.currentTarget.value)}>
        <option value="hex">Esagonale</option>
        <option value="square">Quadrato</option>
        <option value="round">Circolare</option>
        <option value="diamond">Romboidale</option>
        <option value="triangle">Triangolare</option>
        <option value="voronoi">Voronoi</option>
      </select>
    </label>
    <div class="fields">
      <DimensionInput label="Passo celle" value={feature.pitch} min={2} max={100} step={0.1} onChange={(v) => patch('pitch', v)} />
      <DimensionInput label="Spessore nervature" value={feature.web} min={0.5} max={40} step={0.1} onChange={(v) => patch('web', v)} />
      <DimensionInput label="Cornice minima" value={feature.border} min={0.5} max={100} step={0.1} onChange={(v) => patch('border', v)} />
      <DimensionInput label="Spessore parete" value={feature.depth} min={0.5} max={50} step={0.1} onChange={(v) => patch('depth', v)} />
      <DimensionInput label="Rotazione °" value={feature.angle} min={-180} max={180} step={1} onChange={(v) => patch('angle', v)} />
      <DimensionInput label="Passo destra (0=unif.)" value={feature.pitch_right ?? 0} min={0} max={100} step={0.1} onChange={(v) => patch('pitch_right', v)} />
      <DimensionInput label="Raggio zona piena" value={feature.protect_radius ?? 0} min={0} max={500} step={0.1} onChange={(v) => patch('protect_radius', v)} />
      <DimensionInput label="Centro piena U" value={feature.protect_x ?? 0} min={-1000} max={1000} step={0.5} onChange={(v) => patch('protect_x', v)} />
      <DimensionInput label="Centro piena V" value={feature.protect_y ?? 0} min={-1000} max={1000} step={0.5} onChange={(v) => patch('protect_y', v)} />
      <DimensionInput label="Seed Voronoi" value={feature.seed ?? 0} min={0} max={2147483647} step={1} onChange={(v) => patch('seed', v)} />
    </div>
  {:else if feature.kind === 'face_opening'}
    <div class="fields">
      <DimensionInput label="Larghezza U" value={feature.width} min={2} max={200} step={0.5} onChange={(v) => patch('width', v)} />
      <DimensionInput label="Lunghezza V" value={feature.length} min={2} max={200} step={0.5} onChange={(v) => patch('length', v)} />
      <DimensionInput label="Profondità / parete" value={feature.depth} min={0.5} max={100} step={0.1} onChange={(v) => patch('depth', v)} />
      <DimensionInput label="Bordo minimo" value={feature.border} min={0.5} max={10} step={0.1} onChange={(v) => patch('border', v)} />
    </div>
    <label class="check">
      <input type="checkbox" checked={feature.through} onchange={(e) => patch('through', e.currentTarget.checked)} />
      Passante oltre lo spessore
    </label>
  {:else if feature.kind === 'face_hatch'}
    <label>
      Posa
      <select value={feature.layout} onchange={(e) => patch('layout', e.currentTarget.value)}>
        <option value="assembly">Chiusa</option>
        <option value="open">Aperta</option>
      </select>
    </label>
    <label>
      Magneti
      <select value={feature.magnet} onchange={(e) => patch('magnet', e.currentTarget.value)}>
        <option value="round">Sedi cilindriche</option>
        <option value="none">Nessuno</option>
      </select>
    </label>
    <div class="fields">
      <DimensionInput label="Larghezza apertura" value={feature.opening_width} min={12} max={150} step={1} onChange={(v) => patch('opening_width', v)} />
      <DimensionInput label="Lunghezza apertura" value={feature.opening_length} min={12} max={150} step={1} onChange={(v) => patch('opening_length', v)} />
      <DimensionInput label="Sovrapposizione" value={feature.overlap} min={3} max={15} step={0.5} onChange={(v) => patch('overlap', v)} />
      <DimensionInput label="Spessore parete" value={feature.frame_thickness} min={2} max={12} step={0.1} onChange={(v) => patch('frame_thickness', v)} />
      <DimensionInput label="Spessore pannello" value={feature.panel_thickness} min={1.5} max={10} step={0.1} onChange={(v) => patch('panel_thickness', v)} />
      <DimensionInput label="Parete guida" value={feature.rail_wall} min={1.5} max={6} step={0.1} onChange={(v) => patch('rail_wall', v)} />
      <DimensionInput label="Gioco" value={feature.clearance} min={0.1} max={1} step={0.05} onChange={(v) => patch('clearance', v)} />
      {#if feature.magnet === 'round'}
        <DimensionInput label="Ø magnete" value={feature.magnet_diameter} min={2} max={12} step={0.1} onChange={(v) => patch('magnet_diameter', v)} />
        <DimensionInput label="Spessore magnete" value={feature.magnet_thickness} min={0.5} max={5} step={0.1} onChange={(v) => patch('magnet_thickness', v)} />
        <DimensionInput label="Gioco colla" value={feature.glue_clearance} min={0} max={0.5} step={0.05} onChange={(v) => patch('glue_clearance', v)} />
      {/if}
    </div>
    <p class="muted" style="font-size:10px;margin:2px 0">
      Fermo attuale: <b>{feature.stop === 'screw' ? 'Removibile avvitato' : 'Estraibile'}</b>.
      Per cambiare tipo di fermo o rimuovere il gruppo collegato usa lo strumento dedicato.
    </p>
  {:else if feature.kind === 'face_cartridge'}
    <div class="fields">
      <DimensionInput label="Larghezza passaggio" value={feature.opening_width} min={4} max={80} step={0.5} onChange={(v) => patch('opening_width', v)} />
      <DimensionInput label="Altezza passaggio" value={feature.opening_length} min={4} max={80} step={0.5} onChange={(v) => patch('opening_length', v)} />
      <DimensionInput label="Sovrapposizione" value={feature.overlap} min={2} max={15} step={0.5} onChange={(v) => patch('overlap', v)} />
      <DimensionInput label="Spessore telaio" value={feature.frame_thickness} min={2} max={12} step={0.1} onChange={(v) => patch('frame_thickness', v)} />
      <DimensionInput label="Spessore inserto" value={feature.panel_thickness} min={1.5} max={8} step={0.1} onChange={(v) => patch('panel_thickness', v)} />
      <DimensionInput label="Spessore guida" value={feature.rail_wall} min={1.5} max={6} step={0.1} onChange={(v) => patch('rail_wall', v)} />
      <DimensionInput label="Gioco guida" value={feature.clearance} min={0.1} max={0.8} step={0.05} onChange={(v) => patch('clearance', v)} />
      <DimensionInput label="Parete ospite" value={feature.wall_depth} min={1} max={80} step={0.1} onChange={(v) => patch('wall_depth', v)} />
      <DimensionInput label="Profondità scasso" value={feature.recess_depth} min={0} max={12} step={0.1} onChange={(v) => patch('recess_depth', v)} />
    </div>
  {/if}

  {#if onOpenTool && (feature.kind === 'face_hatch' || feature.kind === 'face_cartridge')}
    <button type="button" class="ff-tool-btn" onclick={() => onOpenTool(toolForKind)}>
      Apri gestione completa / rimuovi gruppo…
    </button>
  {/if}
</div>

<style>
  .ff-editor {
    display: grid;
    gap: 7px;
  }
  .ff-tool-btn {
    width: 100%;
    padding: 5px 8px;
    font-size: 11px;
    background: #20313d;
    border: 1px dashed #4a6b7d;
    color: #cbe6e2;
    border-radius: 5px;
  }
  .ff-tool-btn:hover {
    background: #263f47;
    border-color: #69c7b2;
  }
</style>
