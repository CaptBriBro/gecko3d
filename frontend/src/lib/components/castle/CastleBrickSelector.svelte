<script lang="ts">
  import type { CastleBrickCommand } from '$lib/models/castle';
  import { brickForEmbedding, designedBrick } from '$lib/stores/castleBrick';
  import CastleBrickGlyph from './CastleBrickGlyph.svelte';

  // "Usa il mio mattone": embed the brick designed in the brick editor into a
  // structure / quick build (shared through the castleBrick store).
  let {
    value,
    onChange,
    onOpenEditor
  }: {
    value: CastleBrickCommand | null | undefined;
    onChange: (brick: CastleBrickCommand | null) => void;
    onOpenEditor?: () => void;
  } = $props();

  let mine = $derived($designedBrick);
  let using = $derived(!!value);
  let outdated = $derived(!!value && !!mine && JSON.stringify(brickForEmbedding(mine)) !== JSON.stringify(value));

  function describe(b: CastleBrickCommand) {
    const shape = b.shape === 'custom' ? 'disegnato da te' : b.shape;
    const fx = b.modifiers === null || b.modifiers === undefined ? 'effetti automatici' : `${b.modifiers.filter((m) => m.enabled).length} effetti`;
    return `${shape} · ${fx}`;
  }
</script>

<div class="cbs" class:on={using}>
  {#if value || mine}
    {@const b = (value ?? mine) as CastleBrickCommand}
    <div class="cbs-glyph"><CastleBrickGlyph shape={b.shape} outline={b.outline ?? null} size={42} /></div>
  {/if}
  <div class="cbs-text">
    <label class="check">
      <input type="checkbox" checked={using} disabled={!mine && !using} onchange={(e) => onChange(e.currentTarget.checked && mine ? brickForEmbedding(mine) : null)} />
      <b>Usa il mio mattone</b>
    </label>
    {#if value}
      <small>{describe(value)}{outdated ? ' · nel costruttore c’è una versione più recente' : ''}</small>
    {:else if mine}
      <small>Pronto: {describe(mine)}. Le mura avranno l’aspetto delle tue pietre.</small>
    {:else}
      <small>Non hai ancora disegnato un mattone. Le mura useranno l’aspetto standard della pietra.</small>
    {/if}
  </div>
  {#if outdated && mine}
    <button type="button" class="mini" onclick={() => onChange(brickForEmbedding(mine))}>Aggiorna</button>
  {:else if !mine && onOpenEditor}
    <button type="button" class="mini" onclick={onOpenEditor}>Disegnalo</button>
  {/if}
</div>

<style>
  .cbs {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 5px 8px;
    border-radius: 8px;
    border: 1px solid var(--c-border, #4a3b2a);
    background: var(--c-panel, #221b14);
  }
  .cbs.on {
    border-color: var(--c-gold, #e6b04f);
    box-shadow: 0 0 10px -4px var(--c-glow, #ffc861);
  }
  .cbs-glyph {
    width: 42px;
    flex-shrink: 0;
  }
  .cbs-text {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
  .cbs-text label {
    margin: 0;
    color: #f3e3c4;
    font-size: 11px;
  }
  .cbs-text input {
    accent-color: var(--c-gold, #e6b04f);
  }
  .cbs-text small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
    line-height: 1.3;
  }
</style>
