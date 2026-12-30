<script lang="ts">
  import type { MechanicalCommand, NestEntrance, NestPathWall } from '$lib/models/mechanical';
  import type { NestSelection } from '$lib/editor/nestBounds';
  import { splineSamples } from '$lib/sketch/nestSpline';
  import DimensionInput from './DimensionInput.svelte';

  type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;

  let {
    settings,
    selection,
    onSelect,
    onChangeWalls,
    onAddWall,
    onQuickPreset
  }: {
    settings: ModularCmd;
    selection: NestSelection | null;
    onSelect: (sel: NestSelection | null) => void;
    onChangeWalls: (walls: NestPathWall[]) => void;
    onAddWall: (kind: 'vertical' | 'horizontal' | 'diagonal' | 'spline') => void;
    onQuickPreset: (preset: 'chambers3' | 'grid' | 'maze' | 'clear', cols?: number, rows?: number) => void;
  } = $props();

  let gridCols = $state(3);
  let gridRows = $state(2);

  let walls = $derived(settings.path_walls ?? []);
  let activeWallIdx = $derived(
    selection?.kind === 'wall' && selection.index < walls.length
      ? selection.index
      : selection?.kind === 'entry' && selection.wallIdx < walls.length
        ? selection.wallIdx
        : null
  );
  let activeEntryIdx = $derived(
    selection?.kind === 'entry' && selection.wallIdx === activeWallIdx
      ? selection.entryIdx
      : null
  );

  const splineCache = new WeakMap<object, ReturnType<typeof splineSamples>>();
  function wallLength(w: NestPathWall): number {
    if (w.kind === 'line') return Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
    if (w.kind === 'spline') {
      let s = splineCache.get(w);
      if (!s) {
        s = splineSamples(w.points);
        splineCache.set(w, s);
      }
      return s.length;
    }
    return Math.abs(w.sweep) * (Math.PI / 180) * w.radius;
  }

  function wallKindLabel(w: NestPathWall): string {
    if (w.kind === 'arc') return 'Curva (arco)';
    if (w.kind === 'spline') return 'Curva (Bézier)';
    const dx = Math.abs(w.end[0] - w.start[0]);
    const dy = Math.abs(w.end[1] - w.start[1]);
    if (dx < 0.8) return 'Verticale';
    if (dy < 0.8) return 'Orizzontale';
    return 'Obliqua';
  }

  function patchWall(idx: number, next: NestPathWall) {
    onChangeWalls(walls.map((old, i) => (i === idx ? next : old)));
  }

  function removeWall(idx: number) {
    onChangeWalls(walls.filter((_, i) => i !== idx));
    onSelect(null);
  }

  function addDoor(wallIdx: number) {
    const w = walls[wallIdx];
    if (!w || w.entrances.length >= 8) return;
    const len = wallLength(w);
    const maxH = Math.max(2, settings.height - settings.floor - settings.rim_thickness - 1);
    const sorted = [...w.entrances].sort((a, b) => a.position - b.position);
    let cursor = 1;
    const gaps: [number, number][] = [];
    for (const e of sorted) {
      const a = e.position - e.width / 2;
      const b = e.position + e.width / 2;
      if (a > cursor) gaps.push([cursor, a]);
      cursor = Math.max(cursor, b);
    }
    if (len - 1 > cursor) gaps.push([cursor, len - 1]);
    gaps.sort((a, b) => b[1] - b[0] - (a[1] - a[0]));
    const gap = gaps[0];
    const dw = gap && gap[1] - gap[0] >= 5 ? Math.min(settings.passage_width, gap[1] - gap[0] - 1.5) : Math.min(settings.passage_width, Math.max(3, len - 4));
    const pos = gap ? Number(((gap[0] + gap[1]) / 2).toFixed(1)) : Number((len / 2).toFixed(1));
    const nextEntry: NestEntrance = {
      position: pos,
      width: Number(Math.max(3, dw).toFixed(1)),
      height: Number(Math.min(settings.passage_height, maxH).toFixed(1))
    };
    const nextIdx = w.entrances.length;
    patchWall(wallIdx, { ...w, entrances: [...w.entrances, nextEntry] });
    onSelect({ kind: 'entry', wallIdx, entryIdx: nextIdx });
  }

  function patchDoor(wallIdx: number, entryIdx: number, patch: Partial<NestEntrance>) {
    const w = walls[wallIdx];
    if (!w) return;
    patchWall(wallIdx, {
      ...w,
      entrances: w.entrances.map((e, i) => (i === entryIdx ? { ...e, ...patch } : e))
    });
  }

  function removeDoor(wallIdx: number, entryIdx: number) {
    const w = walls[wallIdx];
    if (!w) return;
    patchWall(wallIdx, {
      ...w,
      entrances: w.entrances.filter((_, i) => i !== entryIdx)
    });
    onSelect({ kind: 'wall', index: wallIdx });
  }
</script>

<div class="nwi-wrap">
  <div class="nwi-block">
    <span class="nwi-label">Schema rapido (scegli righe e colonne)</span>
    <div class="nwi-grid-cfg">
      <label>Colonne <input type="number" min="2" max="7" step="1" bind:value={gridCols} /></label>
      <label>Righe <input type="number" min="1" max="5" step="1" bind:value={gridRows} /></label>
    </div>
    <div class="nwi-chips">
      <button type="button" class="mini" onclick={() => onQuickPreset('chambers3', gridCols, 1)}>{Math.max(2, gridCols)} camere</button>
      <button type="button" class="mini" onclick={() => onQuickPreset('grid', gridCols, gridRows)}>Griglia {gridCols}×{gridRows}</button>
      <button type="button" class="mini" onclick={() => onQuickPreset('maze', gridCols, Math.max(2, gridRows))} title="Genera ogni volta un vero labirinto con corridoi e vicoli ciechi">Vero labirinto ↻</button>
      <button type="button" class="mini nwi-danger" onclick={() => onQuickPreset('clear')}>Svuota</button>
    </div>
  </div>

  <div class="nwi-block">
    <span class="nwi-label">Aggiungi parete</span>
    <div class="nwi-chips">
      <button type="button" class="mini" onclick={() => onAddWall('vertical')}>+ Verticale</button>
      <button type="button" class="mini" onclick={() => onAddWall('horizontal')}>+ Orizzontale</button>
      <button type="button" class="mini" onclick={() => onAddWall('diagonal')}>+ Obliqua</button>
      <button type="button" class="mini" onclick={() => onAddWall('spline')}>+ Curva</button>
    </div>
  </div>

  {#if !walls.length}
    <p class="nwi-empty">Nessuna parete interna. Aggiungine una sopra o usa uno schema rapido.</p>
  {:else}
    <div class="nwi-list" role="list" aria-label="Elenco pareti interne">
      {#each walls as w, i (i)}
        {@const isActive = activeWallIdx === i}
        <div class="nwi-card" class:active={isActive} role="listitem">
          <div class="nwi-card-head">
            <button
              type="button"
              class="nwi-select-btn"
              onclick={() => onSelect(isActive ? null : { kind: 'wall', index: i })}
            >
              <span class="nwi-badge">P{i + 1}</span>
              <span class="nwi-title">{wallKindLabel(w)}</span>
              <span class="nwi-meta">{wallLength(w).toFixed(0)} mm · {w.entrances.length} {w.entrances.length === 1 ? 'porta' : 'porte'}</span>
            </button>
            <button
              type="button"
              class="nwi-icon-btn"
              title="Aggiungi porta su parete P{i + 1}"
              aria-label="Aggiungi porta su parete P{i + 1}"
              disabled={w.entrances.length >= 8}
              onclick={() => addDoor(i)}
            >+ Porta</button>
            <button
              type="button"
              class="nwi-del-btn"
              title="Elimina parete P{i + 1}"
              aria-label="Elimina parete P{i + 1}"
              onclick={() => removeWall(i)}
            >Elimina</button>
          </div>

          {#if isActive}
            <div class="nwi-card-body">
              <div class="nwi-subhead">Geometria parete P{i + 1}</div>
              <div class="fields">
                {#if w.kind === 'line'}
                  <DimensionInput label="X inizio" min={-125} max={125} step={0.5} value={w.start[0]} onChange={(v) => patchWall(i, { ...w, start: [v, w.start[1]] })} />
                  <DimensionInput label="Y inizio" min={-125} max={125} step={0.5} value={w.start[1]} onChange={(v) => patchWall(i, { ...w, start: [w.start[0], v] })} />
                  <DimensionInput label="X fine" min={-125} max={125} step={0.5} value={w.end[0]} onChange={(v) => patchWall(i, { ...w, end: [v, w.end[1]] })} />
                  <DimensionInput label="Y fine" min={-125} max={125} step={0.5} value={w.end[1]} onChange={(v) => patchWall(i, { ...w, end: [w.end[0], v] })} />
                {:else if w.kind === 'spline'}
                  {#each w.points as pt, pi (pi)}
                    <DimensionInput label="P{pi} X" min={-125} max={125} step={0.5} value={pt[0]} onChange={(v) => {
                      const next = w.points.map((q, k) => (k === pi ? ([v, q[1]] as [number, number]) : q)) as typeof w.points;
                      patchWall(i, { ...w, points: next });
                    }} />
                    <DimensionInput label="P{pi} Y" min={-125} max={125} step={0.5} value={pt[1]} onChange={(v) => {
                      const next = w.points.map((q, k) => (k === pi ? ([q[0], v] as [number, number]) : q)) as typeof w.points;
                      patchWall(i, { ...w, points: next });
                    }} />
                  {/each}
                {:else}
                  <DimensionInput label="Centro X" min={-125} max={125} step={0.5} value={w.center[0]} onChange={(v) => patchWall(i, { ...w, center: [v, w.center[1]] })} />
                  <DimensionInput label="Centro Y" min={-125} max={125} step={0.5} value={w.center[1]} onChange={(v) => patchWall(i, { ...w, center: [w.center[0], v] })} />
                  <DimensionInput label="Raggio" min={2} max={250} step={0.5} value={w.radius} onChange={(v) => patchWall(i, { ...w, radius: v })} />
                  <DimensionInput label="Angolo inizio °" min={-360} max={360} step={1} value={w.start_angle} onChange={(v) => patchWall(i, { ...w, start_angle: v })} />
                  <DimensionInput label="Ampiezza °" min={-270} max={270} step={1} value={w.sweep} onChange={(v) => patchWall(i, { ...w, sweep: v })} />
                {/if}
                <DimensionInput label="Spessore (mm)" min={1} max={8} step={0.2} value={w.thickness} onChange={(v) => patchWall(i, { ...w, thickness: v })} />
              </div>

              <div class="nwi-doors-head">
                <span class="nwi-subhead">Porte in P{i + 1} ({w.entrances.length})</span>
                <button type="button" class="mini nwi-add-door" disabled={w.entrances.length >= 8} onclick={() => addDoor(i)}>+ Aggiungi porta</button>
              </div>
              {#if !w.entrances.length}
                <p class="nwi-empty" style="margin:2px 0 0">Parete piena. Premi «+ Aggiungi porta» per aprire un passaggio.</p>
              {:else}
                {#each w.entrances as e, j (j)}
                  {@const isDoorSel = activeEntryIdx === j}
                  <div class="nwi-door-card" class:selected={isDoorSel}>
                    <div class="nwi-door-head">
                      <button type="button" class="nwi-door-title" onclick={() => onSelect({ kind: 'entry', wallIdx: i, entryIdx: j })}>
                        Porta {i + 1}.{j + 1}
                      </button>
                      <button type="button" class="nwi-del-btn" onclick={() => removeDoor(i, j)}>Rimuovi</button>
                    </div>
                    <div class="fields">
                      <DimensionInput label="Posizione (mm)" min={0} max={Math.max(1, Number(wallLength(w).toFixed(1)))} step={0.5} value={e.position} onChange={(v) => patchDoor(i, j, { position: v })} />
                      <DimensionInput label="Larghezza (mm)" min={3} max={40} step={0.5} value={e.width} onChange={(v) => patchDoor(i, j, { width: v })} />
                      <DimensionInput label="Altezza (mm)" min={2} max={30} step={0.5} value={e.height} onChange={(v) => patchDoor(i, j, { height: v })} />
                    </div>
                  </div>
                {/each}
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .nwi-wrap { display: flex; flex-direction: column; gap: 8px; }
  .nwi-block { display: flex; flex-direction: column; gap: 4px; }
  .nwi-label { font-size: 10.5px; color: #9ab3c9; font-weight: 600; }
  .nwi-chips { display: flex; flex-wrap: wrap; gap: 4px; }
  .nwi-grid-cfg { display: flex; gap: 8px; align-items: center; margin-bottom: 2px; }
  .nwi-grid-cfg label { display: inline-flex; flex-direction: row; align-items: center; gap: 5px; font-size: 10.5px; color: #b8d1e6; margin: 0; }
  .nwi-grid-cfg input { width: 48px; padding: 2px 5px; font-size: 11px; }
  .nwi-danger { border-color: #8f3e45; color: #ffb9be; }
  .nwi-empty { font-size: 11px; color: #8ca3b8; margin: 2px 0; }
  .nwi-list { display: flex; flex-direction: column; gap: 5px; }
  .nwi-card { background: #131f2b; border: 1px solid #2b3f52; border-radius: 6px; overflow: hidden; }
  .nwi-card.active { border-color: #ffd166; background: #182736; }
  .nwi-card-head { display: flex; align-items: center; gap: 4px; padding: 4px 6px; }
  .nwi-select-btn { flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px; padding: 2px 0; background: none; border: none; color: #dbe9f5; cursor: pointer; text-align: left; }
  .nwi-badge { display: inline-flex; align-items: center; justify-content: center; padding: 1px 5px; border-radius: 4px; background: #26435c; color: #8fd2ff; font-size: 10px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nwi-card.active .nwi-badge { background: #5a4618; color: #ffd166; }
  .nwi-title { font-size: 11.5px; font-weight: 600; white-space: nowrap; }
  .nwi-meta { font-size: 10px; color: #8ea7bd; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .nwi-icon-btn { padding: 2px 6px; font-size: 10px; border-radius: 4px; border: 1px solid #3c7c71; background: #16332e; color: #8ff0d9; cursor: pointer; white-space: nowrap; }
  .nwi-icon-btn:hover { background: #1e463f; }
  .nwi-del-btn { padding: 2px 6px; font-size: 10px; border-radius: 4px; border: 1px solid #964148; background: #3b1d22; color: #ffb4ba; cursor: pointer; white-space: nowrap; }
  .nwi-del-btn:hover { background: #55252d; }
  .nwi-card-body { padding: 6px 8px 8px; border-top: 1px solid #2a4054; display: flex; flex-direction: column; gap: 6px; }
  .nwi-subhead { font-size: 10.5px; font-weight: 600; color: #9fc4e0; }
  .nwi-doors-head { display: flex; align-items: center; justify-content: space-between; margin-top: 2px; }
  .nwi-add-door { border-color: #4fd1b5; color: #c7fff1; background: #193b35; }
  .nwi-door-card { padding: 5px 6px; background: #101a24; border: 1px solid #2c4c47; border-radius: 5px; display: flex; flex-direction: column; gap: 4px; }
  .nwi-door-card.selected { border-color: #ffd166; background: #1c2824; }
  .nwi-door-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
  .nwi-door-title { background: none; border: none; color: #8ff0d9; font-size: 10.5px; font-weight: 700; cursor: pointer; padding: 0; }
</style>
