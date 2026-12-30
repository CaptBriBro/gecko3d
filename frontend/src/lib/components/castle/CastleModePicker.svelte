<script lang="ts" module>
  import type { CastleIconName } from './CastleIcon.svelte';

  export type CastleMode = 'quick' | 'bricks' | 'structures' | 'layout';

  export const CASTLE_MODES: { id: CastleMode; label: string; icon: CastleIconName; hint: string }[] = [
    { id: 'quick', label: 'Rapida', icon: 'quick', hint: 'Disegna il perimetro: mura, torri e porta in un clic' },
    { id: 'layout', label: 'Castello intero', icon: 'castle', hint: 'Modelli pronti e pianta da comporre pezzo per pezzo' },
    { id: 'structures', label: 'Strutture', icon: 'structure', hint: 'Una sola torre, un tratto di mura, una porta, un decoro…' },
    { id: 'bricks', label: 'Mattoni', icon: 'brick', hint: 'Mattoni di pietra dal catalogo o disegnati da te' }
  ];
</script>

<script lang="ts">
  import CastleIcon from './CastleIcon.svelte';

  let { value, onChange }: { value: CastleMode; onChange: (m: CastleMode) => void } = $props();
</script>

<div class="cmp" role="tablist" aria-label="Cosa vuoi costruire">
  {#each CASTLE_MODES as m (m.id)}
    <button type="button" role="tab" aria-selected={value === m.id} class:active={value === m.id} title={m.hint} onclick={() => onChange(m.id)}>
      <CastleIcon name={m.icon} size={17} />
      <span>{m.label}</span>
    </button>
  {/each}
</div>

<style>
  .cmp {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 3px;
    padding: 3px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 9px;
  }
  .cmp button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 6px 2px;
    border: 0;
    border-radius: 7px;
    background: transparent;
    color: var(--c-text-dim, #c9b79a);
    font-size: 10.5px;
  }
  .cmp button:hover:not(.active) {
    background: #2e241a;
    color: #f3e6cf;
  }
  .cmp button.active {
    background: linear-gradient(180deg, #4a2a1f, #2e2017);
    color: #fff3dc;
    font-weight: 600;
    box-shadow:
      inset 0 -2px 0 var(--c-gold, #e6b04f),
      0 0 12px -4px var(--c-glow, #ffc861);
  }
</style>
