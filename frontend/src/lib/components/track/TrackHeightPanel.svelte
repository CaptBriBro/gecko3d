<script lang="ts">
  import { api } from '$lib/services/api';
  import type { TrackFamilyCatalog, TrackLayoutItem, TrackPlan } from '$lib/models/track';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { canLower, heightsRequest, selectionLabel, snapLevels, toggleJoint, trackJoints, type HeightOp } from '$lib/editor/trackHeights';

  // Joint heights of a circuit: click a joint (Shift/Ctrl = several) and raise / lower it by
  // one level, or bring the selection (or everything) to one level. The backend re-plans the
  // rises of the neighbouring pieces and explains when a piece cannot climb that much.
  let {
    family,
    plan,
    items,
    elevation,
    base = 0,
    onApply
  }: {
    family: TrackFamilyCatalog;
    plan: TrackPlan | null;
    items: TrackLayoutItem[];
    elevation: number;
    base?: number;
    onApply: (patch: { items: TrackLayoutItem[]; elevation: number }) => void;
  } = $props();

  let selection = $state<number[]>([]);
  let target = $state(1);
  let busy = $state(false);
  let error = $state('');
  let notes = $state<string[]>([]);

  let step = $derived(family.height_step);
  let joints = $derived(trackJoints(plan, step));
  let what = $derived(selectionLabel(joints, selection));
  // an emptied number field binds null: never send it (it would silently do nothing)
  let targetValid = $derived(typeof target === 'number' && Number.isFinite(target) && target >= 0);

  $effect(() => {
    const n = joints.length;
    if (selection.some((j) => j >= n)) selection = selection.filter((j) => j < n);
  });

  async function run(op: HeightOp, all = false) {
    busy = true;
    error = '';
    try {
      const req = heightsRequest(family.id, $state.snapshot(items) as TrackLayoutItem[], elevation, all ? [] : selection, op, step, base);
      const r = await api.trackHeights({ ...req, family: family.id, items: req.items as TrackLayoutItem[] });
      notes = r.notes;
      onApply({ items: r.items, elevation: r.elevation });
    } catch (e) {
      error = formatMechanicalError(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if joints.length}
  <div class="thp">
    <div class="thp-head">Quote dei giunti <small>clic per scegliere, Maiusc/Ctrl per più giunti · 1 livello = {step} mm</small></div>
    <div class="thp-joints" role="listbox" aria-multiselectable="true" aria-label="Giunti del circuito">
      {#each joints as j (j.index)}
        <button
          type="button"
          role="option"
          aria-selected={selection.includes(j.index)}
          class:active={selection.includes(j.index)}
          title="{j.label}: {Math.round(j.z)} mm"
          onclick={(e) => (selection = toggleJoint(selection, j.index, e.shiftKey || e.ctrlKey || e.metaKey))}
        >
          <span>{j.index + 1}</span><b>{j.levels}</b>
        </button>
      {/each}
    </div>
    <div class="thp-row">
      <button type="button" disabled={busy || !selection.length} title="Alza {what} di un livello" onclick={() => run({ kind: 'delta', delta: 1 })}>▲ Alza</button>
      <button type="button" disabled={busy || !selection.length || !canLower(joints, selection, step, base)} title="Abbassa {what} di un livello" onclick={() => run({ kind: 'delta', delta: -1 })}>▼ Abbassa</button>
      <span class="thp-sel">{selection.length ? what : 'nessun giunto scelto'}</span>
    </div>
    <div class="thp-row">
      <label class="thp-level">Porta {selection.length ? what : 'tutto'} a
        <input type="number" min={snapLevels(base, step, base)} max={40} step="1" bind:value={target} /> livelli
      </label>
      <button type="button" disabled={busy || !targetValid} title={targetValid ? `Quota ${target * step} mm` : 'Scrivi un numero di livelli'} onclick={() => run({ kind: 'level', levels: target }, !selection.length)}>Porta alla stessa quota</button>
    </div>
    <div class="thp-row">
      <button type="button" disabled={busy} onclick={() => run({ kind: 'delta', delta: 1 }, true)}>Alza tutto di 1 livello</button>
      <button type="button" disabled={busy || !canLower(joints, [], step, base)} onclick={() => run({ kind: 'delta', delta: -1 }, true)}>Abbassa tutto di 1 livello</button>
    </div>
    {#if error}<div class="mech-inline-error" role="alert">{error}</div>{/if}
    {#each notes as n}<p class="thp-note">{n}</p>{/each}
  </div>
{/if}

<style>
  .thp {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .thp-head {
    font-size: 11px;
    color: #aab8ca;
  }
  .thp-head small {
    font-size: 9.5px;
    color: #8296ab;
  }
  .thp-joints {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .thp-joints button {
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 30px;
    padding: 2px 4px;
    font-size: 9.5px;
    background: #16202b;
    border-color: #2c3e52;
  }
  .thp-joints button b {
    font-size: 11px;
  }
  .thp-joints button.active {
    background: #1f3d37;
    border-color: #4fa991;
    color: #eefbf7;
  }
  .thp-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
    font-size: 10.5px;
  }
  .thp-row input {
    width: 52px;
  }
  /* the global label is a column: keep "Porta … a [n] livelli" on one line */
  .thp-level {
    flex-direction: row;
    align-items: center;
    gap: 5px;
    margin: 0;
    font-size: 10.5px;
  }
  .thp-sel,
  .thp-note {
    margin: 0;
    font-size: 10px;
    color: #8296ab;
  }
</style>
