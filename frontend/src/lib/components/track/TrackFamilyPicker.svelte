<script lang="ts">
  import { TRACK_FAMILY_IDS, TRACK_FAMILY_META, type TrackFamilyCatalog, type TrackFamilyId } from '$lib/models/track';
  import TrackIcon from './TrackIcon.svelte';

  // Family cards: icon, full name, one-line description, level-step chip.
  // Two columns in a narrow drawer (an odd last card spans the row), all five in a row
  // when there is room (container query).
  // Radio group with roving focus: arrows / Home / End move and select.
  let {
    value,
    catalogs,
    loading = false,
    compact = false,
    onChange
  }: {
    value: TrackFamilyId;
    catalogs: TrackFamilyCatalog[];
    loading?: boolean;
    /** tighter padding (side drawer); the text stays complete */
    compact?: boolean;
    onChange: (id: TrackFamilyId) => void;
  } = $props();

  let byId = $derived(new Map(catalogs.map((c) => [c.id, c])));
  let buttons: HTMLButtonElement[] = $state([]);

  function onKey(e: KeyboardEvent, index: number) {
    const n = TRACK_FAMILY_IDS.length;
    let next = -1;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (index + 1) % n;
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (index - 1 + n) % n;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = n - 1;
    if (next < 0) return;
    e.preventDefault();
    onChange(TRACK_FAMILY_IDS[next]);
    buttons[next]?.focus();
  }
</script>

<div class="tfp-wrap">
  <div class="tfp" class:compact role="radiogroup" aria-label="Famiglia di piste">
    {#each TRACK_FAMILY_IDS as id, i (id)}
      {@const cat = byId.get(id)}
      {@const meta = TRACK_FAMILY_META[id]}
      {@const available = !!cat}
      {@const active = value === id}
      <button
        bind:this={buttons[i]}
        type="button"
        role="radio"
        aria-checked={active}
        tabindex={active ? 0 : -1}
        class="tfp-card"
        class:active
        class:unavailable={!available && !loading}
        style="--accent:{meta.color}"
        title={available ? cat?.description || meta.tagline : loading ? 'Caricamento catalogo…' : 'Famiglia non ancora disponibile sul server'}
        onclick={() => onChange(id)}
        onkeydown={(e) => onKey(e, i)}
      >
        <span class="tfp-head">
          <span class="tfp-icon"><TrackIcon name={id} size={20} /></span>
          <span class="tfp-name">{meta.label}</span>
          {#if active}<span class="tfp-check" aria-hidden="true">✓</span>{/if}
        </span>
        <span class="tfp-desc">{meta.tagline}</span>
        <span class="tfp-chip">
          {#if available}
            livello {cat?.height_step} mm
          {:else if loading}
            caricamento…
          {:else}
            in arrivo
          {/if}
        </span>
      </button>
    {/each}
  </div>
</div>

<style>
  .tfp-wrap {
    container-type: inline-size;
  }
  .tfp {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
  }
  /* odd count in two columns: the last card takes the whole row instead of leaving a hole */
  .tfp-card:last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
  @container (min-width: 760px) {
    .tfp {
      grid-template-columns: repeat(5, minmax(0, 1fr));
    }
    .tfp-card:last-child:nth-child(odd) {
      grid-column: auto;
    }
  }
  .tfp-card {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 4px;
    text-align: left;
    padding: 8px 10px;
    background: #16202b;
    border: 1px solid #2c3e52;
    border-radius: 9px;
    color: #dce7f2;
    min-width: 0;
    white-space: normal;
    transition: background 0.12s, border-color 0.12s, box-shadow 0.12s;
  }
  .compact .tfp-card {
    padding: 7px 8px;
  }
  .tfp-card:hover {
    background: #1c2938;
  }
  .tfp-card:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .tfp-card.active {
    background: color-mix(in srgb, var(--accent) 20%, #16202b);
    border-color: var(--accent);
    box-shadow: 0 0 0 1px var(--accent) inset;
  }
  .tfp-card.unavailable {
    opacity: 0.55;
  }
  .tfp-head {
    display: flex;
    align-items: center;
    gap: 7px;
    min-width: 0;
  }
  .tfp-icon {
    display: grid;
    place-items: center;
    width: 30px;
    height: 30px;
    border-radius: 8px;
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 14%, #101820);
    flex-shrink: 0;
  }
  .active .tfp-icon {
    background: var(--accent);
    color: #101820;
  }
  .tfp-name {
    flex: 1;
    min-width: 0;
    font-size: 12.5px;
    font-weight: 650;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }
  .tfp-check {
    flex-shrink: 0;
    display: grid;
    place-items: center;
    width: 17px;
    height: 17px;
    border-radius: 50%;
    font-size: 10px;
    font-weight: 800;
    background: var(--accent);
    color: #101820;
  }
  .tfp-desc {
    font-size: 10.5px;
    line-height: 1.35;
    color: #9fb4c9;
  }
  .active .tfp-desc {
    color: #d3e2ef;
  }
  .tfp-chip {
    align-self: flex-start;
    margin-top: auto;
    font-size: 9.5px;
    padding: 1px 7px;
    border-radius: 999px;
    background: #2a2414;
    border: 1px solid #c99c4599;
    color: #fce4a7;
    white-space: nowrap;
  }
</style>
