<script lang="ts">
  import { onMount } from 'svelte';
  import type { Feature, Point, Profile } from '$lib/models/parametric';
  import { defaultProfile } from '$lib/models/parametric';
  import {
    centerProfile,
    lShapePolygon,
    profileMetrics,
    regularPolygon,
    rotateProfile90
  } from '$lib/editor/sketchCad';
  import {
    chamferProfileCorners,
    combineProfiles,
    mirrorProfile,
    offsetProfile,
    roundProfileCorners,
    scaleProfile,
    type SketchCombineMode,
    type SketchOpResult
  } from '$lib/editor/sketchOps';
  import CadSketchCanvas from './CadSketchCanvas.svelte';
  import MixedSketchEditor from './MixedSketchEditor.svelte';
  import SketchConstraints from './SketchConstraints.svelte';

  let {
    profile,
    features = [],
    allowConstraints = false,
    title = 'Editor CAD 2D · Schizzo XY',
    onChange,
    onClose
  }: {
    profile: Profile;
    features?: Feature[];
    allowConstraints?: boolean;
    title?: string;
    onChange: (p: Profile) => void;
    onClose: () => void;
  } = $props();

  let initialSnapshot = '';
  let tool = $state<'select' | 'rectangle' | 'circle' | 'polygon'>('select');
  let combineMode = $state<SketchCombineMode>('union');
  let offsetVal = $state(2);
  let filletVal = $state(2);
  let chamferVal = $state(2);
  let toast = $state<{ kind: 'ok' | 'err'; text: string } | null>(null);
  let toastTimer: ReturnType<typeof setTimeout> | undefined;
  let snapEnabled = $state(true);
  let snap = $state(0.5);
  let cursorPt = $state<Point | null>(null);
  let fitNonce = $state(1);
  let zoomDelta = $state<{ factor: number; nonce: number } | null>(null);
  let undoStack = $state<string[]>([]);
  let redoStack = $state<string[]>([]);

  let constrained = $derived(profile.kind === 'polygon' && !!profile.constraints?.length);
  let metrics = $derived(profileMetrics(profile));

  function commit(next: Profile, recordUndo = true) {
    if (recordUndo) {
      undoStack = [...undoStack.slice(-29), JSON.stringify(profile)];
      redoStack = [];
    }
    onChange(next);
  }

  function undo() {
    if (!undoStack.length) return;
    const prev = undoStack[undoStack.length - 1];
    undoStack = undoStack.slice(0, -1);
    redoStack = [...redoStack, JSON.stringify(profile)];
    onChange(JSON.parse(prev) as Profile);
  }

  function redo() {
    if (!redoStack.length) return;
    const next = redoStack[redoStack.length - 1];
    redoStack = redoStack.slice(0, -1);
    undoStack = [...undoStack, JSON.stringify(profile)];
    onChange(JSON.parse(next) as Profile);
  }

  function resetInitial() {
    if (!initialSnapshot) return;
    commit(JSON.parse(initialSnapshot) as Profile);
    fitNonce += 1;
  }

  function showToast(kind: 'ok' | 'err', text: string) {
    toast = { kind, text };
    if (toastTimer !== undefined) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast = null; }, 4200);
  }

  function applyOpResult(res: SketchOpResult, fallbackOk?: string) {
    if (!res.ok) {
      showToast('err', res.error);
      return;
    }
    commit(res.profile);
    if (res.notice) showToast('ok', res.notice);
    else if (fallbackOk) showToast('ok', fallbackOk);
  }

  function handleShapeDrawn(shape: Profile) {
    applyOpResult(combineProfiles(profile, shape, combineMode));
  }

  function applyPreset(kind: 'sq20' | 'rect40' | 'circ20' | 'hex' | 'oct' | 'lshape') {
    const preset: Profile =
      kind === 'sq20'
        ? { kind: 'rectangle', x: 0, y: 0, width: 20, length: 20 }
        : kind === 'rect40'
          ? { kind: 'rectangle', x: 0, y: 0, width: 40, length: 25 }
          : kind === 'circ20'
            ? { kind: 'circle', x: 0, y: 0, radius: 10 }
            : kind === 'hex'
              ? { kind: 'polygon', points: regularPolygon(6, 12) }
              : kind === 'oct'
                ? { kind: 'polygon', points: regularPolygon(8, 12) }
                : { kind: 'polygon', points: lShapePolygon(30, 24, 9) };
    commit(preset);
    tool = 'select';
    fitNonce += 1;
    showToast('ok', 'Forma rapida impostata (usa Unisci/Taglia per aggiungere sopra).');
  }

  onMount(() => {
    initialSnapshot = JSON.stringify(profile);
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT')) return;
      if (e.metaKey || e.ctrlKey) {
        const k = e.key.toLowerCase();
        if (k === 'z' && !e.shiftKey) { e.preventDefault(); undo(); }
        else if ((k === 'z' && e.shiftKey) || k === 'y') { e.preventDefault(); redo(); }
        return;
      }
      const k = e.key.toLowerCase();
      if (k === 'v') tool = 'select';
      else if (k === 'r') tool = 'rectangle';
      else if (k === 'c') tool = 'circle';
      else if (k === 'p') tool = 'polygon';
      else if (k === 'f') fitNonce += 1;
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  function fmt(n: number): string {
    return String(Number(n.toFixed(2)));
  }
</script>

<div class="cad2d-backdrop" role="dialog" aria-modal="true" aria-label={title}>
  <div class="cad2d-modal">
    <div class="cad2d-toolbar">
      <strong>{title}</strong>

      <div class="cad2d-tool-group">
        <button type="button" class:toggled={tool === 'select' && profile.kind !== 'mixed'} onclick={() => { tool = 'select'; if (profile.kind === 'mixed') commit(defaultProfile('rectangle')); }} title="Seleziona e trascina (V)">Seleziona</button>
        <button type="button" class:toggled={tool === 'rectangle'} disabled={constrained} onclick={() => (tool = 'rectangle')} title="Disegna rettangolo 2 punti (R)">Rettangolo</button>
        <button type="button" class:toggled={tool === 'circle'} disabled={constrained} onclick={() => (tool = 'circle')} title="Disegna cerchio centro+raggio (C)">Cerchio</button>
        <button type="button" class:toggled={tool === 'polygon'} disabled={constrained} onclick={() => (tool = 'polygon')} title="Disegna poligono (P)">Poligono</button>
        {#if allowConstraints}
          <button type="button" class:toggled={profile.kind === 'mixed'} onclick={() => commit(defaultProfile('mixed'))}>Linee & Archi</button>
        {/if}
      </div>

      <div class="cad2d-tool-group" role="group" aria-label="Modalità aggiunta forma">
        <button type="button" class="mini" class:mode-union={combineMode === 'union'} onclick={() => (combineMode = 'union')} title="Aggiunge e fonde la nuova figura al profilo esistente">Unisci (+)</button>
        <button type="button" class="mini" class:mode-cut={combineMode === 'cut'} onclick={() => (combineMode = 'cut')} title="Taglia il bordo o crea un foro interno">Taglia (−)</button>
        <button type="button" class="mini" class:toggled={combineMode === 'replace'} onclick={() => (combineMode = 'replace')} title="Sostituisce la figura esistente">Sostituisci</button>
      </div>

      <div class="cad2d-tool-group">
        <label class="check" style="margin:0;font-size:11px">
          <input type="checkbox" bind:checked={snapEnabled} />
          Snap
        </label>
        <select bind:value={snap} aria-label="Passo snap mm" style="padding:3px 6px;font-size:11px">
          {#each [0.1, 0.25, 0.5, 1, 2, 5] as s (s)}
            <option value={s}>{s} mm</option>
          {/each}
        </select>
      </div>

      <div class="cad2d-tool-group">
        <button type="button" class="mini" onclick={() => (fitNonce += 1)} title="Adatta vista (F)">Adatta</button>
        <button type="button" class="mini" onclick={() => (zoomDelta = { factor: 1.25, nonce: (zoomDelta?.nonce ?? 0) + 1 })} title="Riduci zoom">−</button>
        <button type="button" class="mini" onclick={() => (zoomDelta = { factor: 0.8, nonce: (zoomDelta?.nonce ?? 0) + 1 })} title="Ingrandisci zoom">+</button>
      </div>

      <div class="cad2d-tool-group" style="margin-left:auto">
        <button type="button" class="mini" disabled={!undoStack.length} onclick={undo} title="Annulla (Cmd/Ctrl+Z)">↶</button>
        <button type="button" class="mini" disabled={!redoStack.length} onclick={redo} title="Ripeti (Cmd/Ctrl+Shift+Z)">↷</button>
        <button type="button" class="mini" onclick={resetInitial}>Ripristina</button>
        <button type="button" class="primary mini" onclick={onClose}>Fatto ✓</button>
      </div>
    </div>

    <div class="cad2d-body">
      <div class="cad2d-main-pane">
        {#if profile.kind === 'mixed'}
          <div class="cad2d-mixed-scroll">
            <MixedSketchEditor {profile} onChange={(p) => commit(p)} />
          </div>
        {:else}
          <CadSketchCanvas
            {profile}
            {features}
            {tool}
            {snap}
            {snapEnabled}
            {constrained}
            compact={false}
            {fitNonce}
            {zoomDelta}
            onChange={(p) => commit(p, false)}
            onShapeDrawn={handleShapeDrawn}
            onCursorChange={(pt) => (cursorPt = pt)}
            onFinishTool={() => (tool = 'select')}
          />
        {/if}
      </div>

      <aside class="cad2d-sidebar">
        <div>
          <h3>Forme rapide</h3>
          <div class="cad2d-presets">
            <button type="button" class="mini" onclick={() => applyPreset('sq20')}>20 × 20</button>
            <button type="button" class="mini" onclick={() => applyPreset('rect40')}>40 × 25</button>
            <button type="button" class="mini" onclick={() => applyPreset('circ20')}>Ø 20</button>
            <button type="button" class="mini" onclick={() => applyPreset('hex')}>Esagono</button>
            <button type="button" class="mini" onclick={() => applyPreset('oct')}>Ottagono</button>
            <button type="button" class="mini" onclick={() => applyPreset('lshape')}>Forma L</button>
          </div>
        </div>

        {#if profile.kind === 'rectangle'}
          <div>
            <h3>Quote rettangolo (mm)</h3>
            <div class="dim-grid cols-2">
              <label>Largh.<input type="number" step="0.5" min="0.2" value={profile.width} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (n >= 0.2) commit({ ...profile, width: n }); }} /></label>
              <label>Lungh.<input type="number" step="0.5" min="0.2" value={profile.length} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (n >= 0.2) commit({ ...profile, length: n }); }} /></label>
              <label>Centro X<input type="number" step="0.5" value={profile.x} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) commit({ ...profile, x: n }); }} /></label>
              <label>Centro Y<input type="number" step="0.5" value={profile.y} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) commit({ ...profile, y: n }); }} /></label>
            </div>
          </div>
        {:else if profile.kind === 'circle'}
          <div>
            <h3>Quote cerchio (mm)</h3>
            <div class="dim-grid cols-2">
              <label>Raggio<input type="number" step="0.5" min="0.2" value={profile.radius} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (n >= 0.2) commit({ ...profile, radius: n }); }} /></label>
              <label>Diametro<input type="number" step="0.5" min="0.4" value={Number((profile.radius * 2).toFixed(3))} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (n >= 0.4) commit({ ...profile, radius: Number((n / 2).toFixed(3)) }); }} /></label>
              <label>Centro X<input type="number" step="0.5" value={profile.x} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) commit({ ...profile, x: n }); }} /></label>
              <label>Centro Y<input type="number" step="0.5" value={profile.y} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) commit({ ...profile, y: n }); }} /></label>
            </div>
          </div>
        {:else if profile.kind === 'polygon'}
          <div>
            <div class="section-head">
              <h3>Vertici ({profile.points.length})</h3>
              <button type="button" class="mini" disabled={constrained} onclick={() => {
                const pts = profile.points;
                const a = pts[pts.length - 1];
                const b = pts[0];
                commit({ ...profile, points: [...pts, [Number(((a[0] + b[0]) / 2).toFixed(3)), Number(((a[1] + b[1]) / 2).toFixed(3))]] });
              }}>+ Vertice</button>
            </div>
            <div class="cad2d-vertex-list">
              {#each profile.points as p, i (i)}
                <div class="cad2d-vertex-row">
                  <span class="muted">P{i + 1}</span>
                  <input type="number" step="0.5" disabled={constrained} value={p[0]} aria-label={`P${i + 1} X`} onchange={(e) => {
                    const n = e.currentTarget.valueAsNumber;
                    if (Number.isFinite(n)) commit({ ...profile, points: profile.points.map((pt, k) => (k === i ? [n, pt[1]] : pt)) });
                  }} />
                  <input type="number" step="0.5" disabled={constrained} value={p[1]} aria-label={`P${i + 1} Y`} onchange={(e) => {
                    const n = e.currentTarget.valueAsNumber;
                    if (Number.isFinite(n)) commit({ ...profile, points: profile.points.map((pt, k) => (k === i ? [pt[0], n] : pt)) });
                  }} />
                  <button type="button" class="mini" disabled={constrained || profile.points.length <= 3} onclick={() => commit({ ...profile, points: profile.points.filter((_, k) => k !== i) })}>×</button>
                </div>
              {/each}
            </div>
          </div>
        {/if}

        <div class="cad2d-ops-box">
          <h3>Modifica contorno</h3>
          <div class="cad2d-op-row">
            <label for="sk-off">Offset mm</label>
            <input id="sk-off" type="number" step="0.5" bind:value={offsetVal} />
            <button type="button" class="mini" onclick={() => applyOpResult(offsetProfile(profile, offsetVal), `Offset ${offsetVal > 0 ? '+' : ''}${offsetVal} mm applicato.`)}>Applica</button>
          </div>
          <div class="row" style="margin:0;gap:4px">
            <button type="button" class="mini" style="flex:1" onclick={() => applyOpResult(offsetProfile(profile, -1), 'Offset −1 mm applicato.')}>−1 mm</button>
            <button type="button" class="mini" style="flex:1" onclick={() => applyOpResult(offsetProfile(profile, 1), 'Offset +1 mm applicato.')}>+1 mm</button>
            <button type="button" class="mini" style="flex:1" onclick={() => applyOpResult(scaleProfile(profile, 0.9), 'Ridotto al 90%.')}>−10%</button>
            <button type="button" class="mini" style="flex:1" onclick={() => applyOpResult(scaleProfile(profile, 1.1), 'Ingrandito al 110%.')}>+10%</button>
          </div>
          <div class="cad2d-op-row">
            <label for="sk-fil">Raccordo</label>
            <input id="sk-fil" type="number" step="0.5" min="0.1" bind:value={filletVal} />
            <button type="button" class="mini" onclick={() => applyOpResult(roundProfileCorners(profile, filletVal), `Angoli raccordati (R ${filletVal} mm).`)}>Applica</button>
          </div>
          <div class="cad2d-op-row">
            <label for="sk-chm">Smusso</label>
            <input id="sk-chm" type="number" step="0.5" min="0.1" bind:value={chamferVal} />
            <button type="button" class="mini" onclick={() => applyOpResult(chamferProfileCorners(profile, chamferVal), `Angoli smussati (${chamferVal} mm).`)}>Applica</button>
          </div>
          <div class="row" style="margin:0;gap:4px;flex-wrap:wrap">
            <button type="button" class="mini" style="flex:1" onclick={() => { commit(mirrorProfile(profile, 'x')); showToast('ok', 'Specchiato in X.'); }}>Specchia X</button>
            <button type="button" class="mini" style="flex:1" onclick={() => { commit(mirrorProfile(profile, 'y')); showToast('ok', 'Specchiato in Y.'); }}>Specchia Y</button>
          </div>
          <div class="row" style="margin:0;gap:4px">
            <button type="button" class="mini" style="flex:1" onclick={() => { commit(centerProfile(profile)); fitNonce += 1; }}>Centra (0,0)</button>
            <button type="button" class="mini" style="flex:1" onclick={() => { commit(rotateProfile90(profile)); fitNonce += 1; }}>Ruota 90°</button>
          </div>
        </div>

        {#if allowConstraints && profile.kind === 'polygon'}
          <SketchConstraints {profile} onChange={(p) => commit(p)} />
        {/if}
      </aside>
    </div>

    {#if toast}
      <div class="cad2d-toast {toast.kind}" role="status">{toast.text}</div>
    {/if}

    <div class="cad2d-status">
      <span>{cursorPt ? `X ${fmt(cursorPt[0])} · Y ${fmt(cursorPt[1])} mm` : '—'}</span>
      {#if metrics}
        <span>Ingombro: <b>{fmt(metrics.width)} × {fmt(metrics.length)} mm</b> · Area: <b>{fmt(metrics.area)} mm²</b> · Perim.: <b>{fmt(metrics.perimeter)} mm</b></span>
      {/if}
      <span class="muted">Rotella: zoom · Tasto destro/centrale: sposta vista · Alt+clic vertice: elimina</span>
    </div>
  </div>
</div>
