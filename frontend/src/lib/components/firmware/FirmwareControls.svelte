<script lang="ts">
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { SPEEDS, clockText } from '$lib/editor/firmwarePlan';
  import type { Project } from '$lib/models/project';

  let { project, ready, onStart }: { project: Project; ready: boolean; onStart: (again: boolean) => void } = $props();
  let stale = $derived(run.stale(project));
</script>

<div class="controls">
  {#if run.phase === 'off' || run.phase === 'building'}
    <button type="button" class="big primary" disabled={!ready || run.phase === 'building'} onclick={() => onStart(false)}>{run.phase === 'building' ? 'Preparo il programma…' : '▶ Avvia'}</button>
    {#if run.phase === 'building'}<button type="button" class="big" onclick={() => run.stop()}>Annulla</button>{/if}
  {:else}
    {#if run.phase === 'running'}<button type="button" class="big" onclick={() => run.pause()}>⏸ Pausa</button>
    {:else if run.phase === 'paused'}<button type="button" class="big primary" onclick={() => run.resume()}>▶ Continua</button>{/if}
    <button type="button" class="big" onclick={() => run.stop()}>■ Ferma</button>
    <button type="button" class="big" class:primary={stale || run.phase === 'ended'} onclick={() => onStart(true)}>↻ Riavvia</button>
  {/if}
  <div class="speed" role="group" aria-label="Velocità del tempo">
    {#each SPEEDS as s (s)}
      <button type="button" class:active={run.speed === s} aria-pressed={run.speed === s} title={s === 1 ? 'Tempo reale' : `Un minuto vero vale ${s} minuti`} onclick={() => (run.speed = s)}>{s}×</button>
    {/each}
  </div>
  <output class="clock" title="Tempo passato per il programma" aria-label="Tempo del programma">{clockText(run.clock)}</output>
</div>
{#if stale}<p class="hint">Hai cambiato il programma o i collegamenti: <b>Riavvia per usare le modifiche.</b></p>{/if}
{#if run.slow && run.phase === 'running'}<p class="hint">Il computer non riesce a tenere questa velocità: il tempo del programma scorre un po’ più lento.</p>{/if}
{#if run.error}<p class="error" role="alert">{run.error}</p>{/if}

<style>
  .controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .big{padding:10px 16px;font-size:14px;font-weight:600}
  .speed{display:flex;margin-left:auto}
  .speed button{border-radius:0;padding:6px 9px;font-size:12px}
  .speed button:first-child{border-radius:6px 0 0 6px}
  .speed button:last-child{border-radius:0 6px 6px 0}
  .speed button.active{background:#2c665c;border-color:#69c7b2}
  .clock{font:600 18px ui-monospace,Menlo,monospace;color:#bfe9df;min-width:62px;text-align:right}
  .hint{margin:8px 0 0;padding:7px 10px;background:#2b3a2f;border-left:3px solid #69c7b2;font-size:12px}
  .error{margin:8px 0 0}
</style>
