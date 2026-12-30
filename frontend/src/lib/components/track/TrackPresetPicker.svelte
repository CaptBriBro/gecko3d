<script lang="ts">
  import type { TrackPieceDef } from '$lib/models/track';
  import { localPlan, presetSummary, type TrackPreset } from '$lib/editor/trackPlan';
  import TrackMiniPlan from './TrackMiniPlan.svelte';

  // Example circuits as cards: mini plan, name, description, piece count, chips.
  let {
    presets,
    pieces,
    color = '#69c7b2',
    heightStep = 0,
    onPick
  }: {
    presets: TrackPreset[];
    pieces: TrackPieceDef[];
    color?: string;
    heightStep?: number;
    onPick: (preset: TrackPreset) => void;
  } = $props();

  let cards = $derived(
    presets.map((p) => ({ preset: p, plan: localPlan(p.items, pieces, p.elevation), info: presetSummary(p, pieces, heightStep) }))
  );
</script>

{#if cards.length}
  <ul class="tpp" aria-label="Circuiti di esempio">
    {#each cards as c (c.preset.id)}
      <li class="tpp-card">
        <div class="tpp-plan"><TrackMiniPlan plan={c.plan} {color} {heightStep} width={180} height={92} /></div>
        <div class="tpp-body">
          <b class="tpp-name">{c.preset.label}</b>
          <p class="tpp-desc">{c.preset.description}</p>
          <ul class="tpp-chips" aria-label="Caratteristiche">
            <li class="tpp-count">{c.info.pieces} pezzi</li>
            {#each c.info.chips.slice(0, 4) as chip (chip)}
              <li class:closed={chip === 'chiuso'} class:open={chip === 'aperto'}>{chip}</li>
            {/each}
          </ul>
        </div>
        <button type="button" class="tpp-use" aria-label="Usa l’esempio «{c.preset.label}»" onclick={() => onPick(c.preset)}>
          Usa questo esempio
        </button>
      </li>
    {/each}
  </ul>
{:else}
  <p class="tpp-empty">Nessun esempio disponibile per questa famiglia: componi il circuito dal catalogo pezzi qui sotto.</p>
{/if}

<style>
  .tpp {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(176px, 1fr));
    gap: 8px;
  }
  .tpp-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 8px;
    background: #141d27;
    border: 1px solid #2a3b4e;
    border-radius: 9px;
    min-width: 0;
  }
  .tpp-card:hover,
  .tpp-card:focus-within {
    border-color: color-mix(in srgb, var(--accent, #69c7b2) 70%, #2a3b4e);
  }
  .tpp-plan {
    background: #0f1720;
    border-radius: 6px;
    padding: 2px;
  }
  .tpp-body {
    display: flex;
    flex-direction: column;
    gap: 3px;
    flex: 1;
    min-width: 0;
  }
  .tpp-name {
    font-size: 12px;
    color: #eef5fb;
    line-height: 1.25;
  }
  .tpp-desc {
    margin: 0;
    font-size: 10.5px;
    line-height: 1.35;
    color: #a9bfd3;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .tpp-chips {
    list-style: none;
    margin: 2px 0 0;
    padding: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .tpp-chips li {
    font-size: 9.5px;
    padding: 1px 6px;
    border-radius: 999px;
    background: #1d2a38;
    border: 1px solid #33475c;
    color: #bcd0e2;
    white-space: nowrap;
  }
  .tpp-chips li.tpp-count {
    background: transparent;
    border-color: transparent;
    padding-left: 0;
    color: #8fa6bd;
  }
  .tpp-chips li.closed {
    border-color: #3f8f74;
    color: #bff0dc;
  }
  .tpp-chips li.open {
    border-color: #d6a04488;
    color: #f4d38d;
  }
  .tpp-use {
    padding: 5px 8px;
    font-size: 11px;
    font-weight: 600;
    background: color-mix(in srgb, var(--accent, #69c7b2) 22%, #1b2734);
    border-color: color-mix(in srgb, var(--accent, #69c7b2) 60%, #2a3b4e);
    color: #f4f9fd;
  }
  .tpp-use:hover {
    background: color-mix(in srgb, var(--accent, #69c7b2) 36%, #1b2734);
  }
  .tpp-empty {
    margin: 0;
    font-size: 10.5px;
    color: #8296ab;
  }
</style>
