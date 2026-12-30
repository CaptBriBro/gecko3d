<script lang="ts">
  import type { Snippet } from 'svelte';
  import { GUIDED_PATHS, nextIndex, prevIndex, reachableIndex, stepState, type GuidedPathId } from '$lib/workflow/guidedBuild';

  // Step-by-step frame shared by the guided paths: progress, clickable steps
  // (only up to the first step with a problem), the current step body, the
  // blocking message and Indietro / Avanti.
  let {
    path,
    index,
    issues,
    busy = false,
    theme = 'default',
    lastLabel = '',
    children,
    pinned,
    onIndex,
    onExit
  }: {
    path: GuidedPathId;
    index: number;
    /** blocking issue of every step (null = ok) */
    issues: (string | null)[];
    busy?: boolean;
    theme?: 'default' | 'castle';
    /** label of the main action on the last step (rendered by the step itself when empty) */
    lastLabel?: string;
    children: Snippet;
    /** content pinned above every step (e.g. a live preview); sticky while scrolling */
    pinned?: Snippet;
    onIndex: (i: number) => void;
    onExit?: () => void;
  } = $props();

  let def = $derived(GUIDED_PATHS[path]);
  let st = $derived(stepState(path, index));
  let issue = $derived(issues[st.index] ?? null);
</script>

<section class="gs" class:castle={theme === 'castle'} aria-label={def.title}>
  <header class="gs-head">
    {#if onExit}<button type="button" class="mini" disabled={busy} onclick={onExit}>← Percorsi guidati</button>{/if}
    <div class="gs-title">
      <small>{def.category}</small>
      <b>{def.title}</b>
    </div>
    <span class="gs-count">Passo {st.index + 1} di {st.total}</span>
  </header>

  <div class="gs-bar" role="progressbar" aria-valuemin={1} aria-valuemax={st.total} aria-valuenow={st.index + 1} aria-label="Avanzamento">
    <span style="width:{Math.round(((st.index + 1) / st.total) * 100)}%"></span>
  </div>

  <ol class="gs-steps">
    {#each def.steps as s, i (s.id)}
      {@const can = reachableIndex(path, i, issues) === i}
      <li class:done={i < st.index} class:current={i === st.index}>
        <button type="button" disabled={busy || !can || i === st.index} title={can ? s.hint : 'Completa prima i passi precedenti'} onclick={() => onIndex(i)}>
          <span class="gs-n">{i < st.index ? '✓' : i + 1}</span>
          <span class="gs-label">{s.title}</span>
        </button>
      </li>
    {/each}
  </ol>

  {#if pinned}{@render pinned()}{/if}

  <div class="gs-step">
    <h3>{st.index + 1}. {st.step.title}</h3>
    <p class="gs-hint">{st.step.hint}</p>
    {@render children()}
  </div>

  {#if issue}<p class="gs-issue" role="status">{issue}</p>{/if}

  <footer class="gs-nav">
    <button type="button" disabled={busy || st.first} onclick={() => onIndex(prevIndex(path, st.index))}>← Indietro</button>
    {#if !st.last}
      <button type="button" class="primary" disabled={busy || !!issue} onclick={() => onIndex(nextIndex(path, st.index, issue))}>Avanti →</button>
    {:else if lastLabel}
      <span class="gs-last">{lastLabel}</span>
    {/if}
  </footer>
</section>

<style>
  .gs {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .gs-head {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .gs-title {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .gs-title small {
    font-size: 9px;
    letter-spacing: 1.2px;
    color: #83b2ac;
    font-weight: 700;
  }
  .castle .gs-title small {
    color: #e6b04f;
  }
  .gs-title b {
    font-size: 13px;
  }
  .gs-count {
    font-size: 10.5px;
    color: var(--muted);
    white-space: nowrap;
  }
  .gs-bar {
    height: 4px;
    border-radius: 2px;
    background: #253445;
    overflow: hidden;
  }
  .gs-bar span {
    display: block;
    height: 100%;
    background: linear-gradient(90deg, #377c71, #69c7b2);
    transition: width 0.2s;
  }
  .castle .gs-bar {
    background: #3a2d1f;
  }
  .castle .gs-bar span {
    background: linear-gradient(90deg, #a8322d, #e6b04f);
  }
  .gs-steps {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    gap: 3px;
    overflow-x: auto;
  }
  .gs-steps button {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 3px 7px 3px 3px;
    font-size: 10px;
    border-radius: 999px;
    background: #17202b;
    border-color: #2c3e52;
    white-space: nowrap;
  }
  .castle .gs-steps button {
    background: #221b14;
    border-color: #4a3b2a;
  }
  .gs-steps button:disabled {
    opacity: 0.55;
  }
  .gs-steps li.current button {
    opacity: 1;
    border-color: #69c7b2;
    color: #f1fcf9;
  }
  .castle .gs-steps li.current button {
    border-color: #e6b04f;
    color: #fff3dc;
  }
  .gs-n {
    display: inline-grid;
    place-items: center;
    width: 17px;
    height: 17px;
    border-radius: 50%;
    background: #253445;
    font-size: 9.5px;
    font-weight: 700;
  }
  .castle .gs-n {
    background: #3a2c1d;
    color: #e6b04f;
  }
  .gs-steps li.done .gs-n {
    background: #2d6156;
    color: #eafff8;
  }
  .castle .gs-steps li.done .gs-n {
    background: #6a2a1f;
    color: #ffe1a3;
  }
  .gs-step h3 {
    margin: 4px 0 2px;
    font-size: 13px;
    color: inherit;
  }
  .gs-hint {
    margin: 0 0 6px;
    font-size: 11px;
    color: var(--muted);
  }
  .gs-step {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .gs-issue {
    margin: 0;
    font-size: 11px;
    color: #f4d38d;
    padding: 5px 8px;
    border: 1px solid #d6a04488;
    background: #2f2516;
    border-radius: 6px;
  }
  .gs-nav {
    display: flex;
    justify-content: space-between;
    gap: 6px;
    position: sticky;
    bottom: 0;
    padding-top: 6px;
    background: linear-gradient(180deg, transparent, var(--gs-bg, #1b2430) 40%);
  }
  .castle .gs-nav {
    --gs-bg: #1a140e;
  }
  .gs-nav .primary {
    min-width: 120px;
  }
  .gs-last {
    font-size: 10.5px;
    color: var(--muted);
    align-self: center;
  }
</style>
