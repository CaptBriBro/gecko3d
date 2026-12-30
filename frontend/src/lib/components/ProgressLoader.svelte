<script lang="ts">
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import {
    POLL_MS,
    STALL_SECONDS,
    extendStall,
    formatDuration,
    loaderState,
    type ProgressSnapshot
  } from '$lib/workflow/progressLoader';

  // Percent loader for a long server job: bar, %, current stage, elapsed, ETA,
  // and a stall warning ("Continua ad aspettare" / "Annulla"). Polls
  // GET /api/progress/{id} while `busy`. Without an id it shows an indeterminate
  // bar with the elapsed time.
  let {
    progressId = null,
    busy,
    text = 'Calcolo in corso…',
    compact = false,
    onCancel
  }: {
    progressId?: string | null;
    busy: boolean;
    /** shown until the server reports a stage */
    text?: string;
    compact?: boolean;
    /** abort the request (the loader also asks the server to stop) */
    onCancel?: () => void;
  } = $props();

  let snap = $state<ProgressSnapshot | null>(null);
  let snapAt = 0;
  let startedAt = $state(0);
  let now = $state(Date.now());
  let stallAfter = $state(STALL_SECONDS);
  let cancelling = $state(false);
  let timer: ReturnType<typeof setInterval> | undefined;
  let polling = false;

  function stop() {
    if (timer) clearInterval(timer);
    timer = undefined;
  }

  async function poll(id: string) {
    if (polling) return;
    polling = true;
    try {
      const s = await api.progress(id);
      if (id === progressId && busy) {
        snap = s;
        snapAt = Date.now();
      }
    } catch {
      // 404 until the request reaches the server: keep the local timer
    } finally {
      polling = false;
    }
  }

  $effect(() => {
    const id = progressId;
    if (!busy) {
      stop();
      return;
    }
    snap = null;
    snapAt = 0;
    startedAt = Date.now();
    now = startedAt;
    stallAfter = STALL_SECONDS;
    cancelling = false;
    stop();
    timer = setInterval(() => {
      now = Date.now();
      if (id) void poll(id);
    }, POLL_MS);
    return stop;
  });
  onDestroy(stop);

  let st = $derived(loaderState(snap, startedAt ? (now - startedAt) / 1000 : 0, snapAt ? Math.max(0, (now - snapAt) / 1000) : 0, stallAfter));
  let label = $derived(st.label || text);

  function keepWaiting() {
    stallAfter = extendStall(st.idle);
  }

  function cancel() {
    cancelling = true;
    if (progressId) void api.cancelProgress(progressId).catch(() => {});
    onCancel?.();
  }
</script>

{#if busy}
  <div class="pl" class:compact class:stalled={st.stalled} role="status" aria-live="polite">
    <div class="pl-row">
      <span class="pl-label" title={label}>{cancelling ? 'Annullamento…' : label}</span>
      <b class="pl-pct">{st.known ? `${st.percent}%` : ''}</b>
    </div>
    <div class="pl-bar" class:indeterminate={!st.known} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={st.known ? st.percent : undefined} aria-label="Avanzamento del calcolo">
      <span style={st.known ? `width:${Math.max(2, st.percent)}%` : ''}></span>
    </div>
    <div class="pl-row pl-meta">
      <span>Trascorsi {formatDuration(st.elapsed)}</span>
      {#if st.eta !== null}<span>· circa {formatDuration(st.eta)} alla fine</span>{/if}
      {#if onCancel && !st.stalled}<button type="button" class="pl-link" disabled={cancelling} onclick={cancel}>Annulla</button>{/if}
    </div>
    {#if st.stalled}
      <div class="pl-stall">
        <span>Nessun avanzamento da {Math.round(st.idle)} s: il calcolo potrebbe essere bloccato.</span>
        <div class="pl-actions">
          <button type="button" class="mini" onclick={keepWaiting}>Continua ad aspettare</button>
          {#if onCancel}<button type="button" class="mini danger" disabled={cancelling} onclick={cancel}>Annulla</button>{/if}
        </div>
      </div>
    {/if}
  </div>
{/if}

<style>
  .pl {
    display: flex;
    flex-direction: column;
    gap: 5px;
    width: 100%;
    max-width: 420px;
    padding: 9px 11px;
    border-radius: 8px;
    border: 1px solid var(--pl-line, #2c3e52);
    background: var(--pl-bg, #131f2b);
    font-size: 11px;
  }
  .pl.compact {
    max-width: none;
    padding: 6px 8px;
  }
  .pl-row {
    display: flex;
    align-items: baseline;
    gap: 6px;
  }
  .pl-label {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pl-pct {
    font-variant-numeric: tabular-nums;
    font-size: 13px;
    color: var(--pl-accent, #69c7b2);
  }
  .pl-bar {
    position: relative;
    height: 7px;
    border-radius: 4px;
    background: var(--pl-track, #253445);
    overflow: hidden;
  }
  .pl-bar span {
    display: block;
    height: 100%;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--pl-from, #377c71), var(--pl-accent, #69c7b2));
    transition: width 0.5s ease;
  }
  .pl-bar.indeterminate span {
    width: 30%;
    animation: pl-slide 1.3s ease-in-out infinite;
  }
  @keyframes pl-slide {
    0% {
      transform: translateX(-110%);
    }
    100% {
      transform: translateX(340%);
    }
  }
  .pl-meta {
    color: var(--muted);
    font-size: 10.5px;
    flex-wrap: wrap;
  }
  .pl-link {
    margin-left: auto;
    padding: 0 4px;
    background: none;
    border: none;
    color: var(--muted);
    text-decoration: underline;
    font-size: 10.5px;
  }
  .stalled .pl-bar span {
    background: #d6a044;
  }
  .pl-stall {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 6px 8px;
    border-radius: 6px;
    border: 1px solid #d6a04488;
    background: #2f2516;
    color: #f4d38d;
  }
  .pl-actions {
    display: flex;
    gap: 6px;
  }
  .danger {
    border-color: #c25b52;
    color: #ffb4ab;
  }
</style>
