<script lang="ts">
  import {
    MODIFIER_FACES_META,
    MODIFIER_LIMITS,
    defaultModifier,
    type StoneModifier,
    type StoneModifierDef,
    type StoneModifierFaces,
    type StoneModifierPreset
  } from '$lib/models/castle';
  import TrackIcon from '../track/TrackIcon.svelte';
  import CastleChoice from './CastleChoice.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Ordered stack of stone modifiers (like the object modifier panel): add from a
  // menu, reorder, enable/disable, amount/randomness/count/faces, per-step reshuffle.
  // `null` = automatic look from the masonry style.
  let {
    modifiers,
    defs,
    presets = [],
    autoPreset = null,
    onChange
  }: {
    modifiers: StoneModifier[] | null | undefined;
    defs: StoneModifierDef[];
    /** ready-made stacks applied with one click */
    presets?: StoneModifierPreset[];
    /** preset the backend uses for this shape while the look is automatic */
    autoPreset?: StoneModifierPreset | null;
    onChange: (modifiers: StoneModifier[] | null) => void;
  } = $props();

  let open = $state<number>(-1);
  let menuOpen = $state(false);
  let list = $derived(modifiers ?? []);
  let custom = $derived(Array.isArray(modifiers));

  const STARTER = ['bevel', 'chip_corners', 'erode'];

  function defOf(kind: string): StoneModifierDef {
    return (
      defs.find((d) => d.kind === kind) ?? {
        kind,
        label: kind,
        description: '',
        amount: { min: 0, max: 3, step: 0.1, unit: 'mm' },
        count: false
      }
    );
  }

  function startCustom() {
    const starter = STARTER.map((k) => defs.find((d) => d.kind === k)).filter((d): d is StoneModifierDef => !!d);
    onChange((starter.length ? starter : defs.slice(0, 2)).map((d) => defaultModifier(d)));
    open = 0;
  }

  let activePreset = $derived.by(() => {
    if (!custom) return '';
    const sig = JSON.stringify(list.map((m) => [m.kind, m.amount, m.count]));
    return presets.find((p) => JSON.stringify(p.modifiers.map((m) => [m.kind, m.amount, m.count])) === sig)?.id ?? '';
  });

  function applyPreset(p: StoneModifierPreset) {
    onChange(p.modifiers.map((m) => ({ ...m })));
    open = -1;
  }

  function add(def: StoneModifierDef) {
    if (list.length >= MODIFIER_LIMITS.stack) return;
    onChange([...list, defaultModifier(def)]);
    open = list.length;
    menuOpen = false;
  }

  function patch(i: number, p: Partial<StoneModifier>) {
    onChange(list.map((m, k) => (k === i ? { ...m, ...p } : m)));
  }

  function move(i: number, d: -1 | 1) {
    const j = i + d;
    if (j < 0 || j >= list.length) return;
    const next = list.slice();
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
    if (open === i) open = j;
  }

  function remove(i: number) {
    onChange(list.filter((_, k) => k !== i));
    if (open === i) open = -1;
  }

  function reshuffle(i: number) {
    const m = list[i];
    patch(i, { seed_offset: (m.seed_offset + 1 + Math.floor(Math.random() * 97)) % (MODIFIER_LIMITS.seed_offset.max + 1) });
  }

  function amountRange(d: StoneModifierDef) {
    const min = Math.max(MODIFIER_LIMITS.amount.min, d.amount.min);
    const max = Math.min(MODIFIER_LIMITS.amount.max, Math.max(d.amount.max, min + d.amount.step));
    return { min, max, step: d.amount.step > 0 ? d.amount.step : 0.1 };
  }
</script>

<div class="cms">
  {#if presets.length}
    <div class="cms-presets" role="group" aria-label="Stili pronti">
      <span>Stili pronti</span>
      {#each presets as p (p.id)}
        <button type="button" class="mini" class:active={activePreset === p.id} aria-pressed={activePreset === p.id} title={p.description} onclick={() => applyPreset(p)}>{p.label}</button>
      {/each}
    </div>
  {/if}
  {#if !custom}
    <div class="cms-auto">
      <CastleIcon name="magic" size={18} />
      <div>
        <b>Aspetto automatico</b>
        <small>{autoPreset ? `Questa forma usa lo stile «${autoPreset.label}». ` : 'Smussi, scheggiature e consumo vengono scelti dallo stile della pietra. '}Scegli uno stile pronto o personalizza per decidere tu ogni effetto.</small>
      </div>
      <button type="button" class="mini" onclick={startCustom}>Personalizza</button>
    </div>
  {:else}
    {#if !list.length}
      <p class="cms-empty">Nessun effetto: il mattone resterà liscio e regolare. Aggiungine uno dal menu qui sotto.</p>
    {/if}
    <ol class="cms-list">
      {#each list as m, i (i)}
        {@const d = defOf(m.kind)}
        {@const r = amountRange(d)}
        <li class="cms-item" class:off={!m.enabled} class:open={open === i}>
          <div class="cms-head">
            <input type="checkbox" checked={m.enabled} title={m.enabled ? 'Disattiva questo effetto' : 'Attiva questo effetto'} aria-label="Attivo: {d.label}" onchange={(e) => patch(i, { enabled: e.currentTarget.checked })} />
            <button type="button" class="cms-title" aria-expanded={open === i} onclick={() => (open = open === i ? -1 : i)}>
              <span class="cms-n">{i + 1}</span>
              <b>{d.label}</b>
              <small>{m.amount} {d.amount.unit}{d.count ? ` · ×${m.count}` : ''} · casualità {Math.round(m.randomness * 100)}%</small>
            </button>
            <button type="button" class="mini" title="Rimescola: stesso effetto, scheggie e crepe in posti diversi" onclick={() => reshuffle(i)}><CastleIcon name="shuffle" size={12} /></button>
            <button type="button" class="mini" title="Sposta su (applicato prima)" disabled={i === 0} onclick={() => move(i, -1)}><TrackIcon name="up" size={11} /></button>
            <button type="button" class="mini" title="Sposta giù (applicato dopo)" disabled={i === list.length - 1} onclick={() => move(i, 1)}><TrackIcon name="down" size={11} /></button>
            <button type="button" class="mini" title="Togli questo effetto" onclick={() => remove(i)}><TrackIcon name="trash" size={11} /></button>
          </div>
          {#if open === i}
            <div class="cms-body">
              {#if d.description}<p class="cms-desc">{d.description}</p>{/if}
              <CastleSlider label="Intensità" value={Math.min(r.max, Math.max(r.min, m.amount))} {...r} display={`${m.amount} ${d.amount.unit}`} onChange={(v) => patch(i, { amount: v })} />
              <CastleSlider
                label="Casualità fra le varianti"
                value={m.randomness}
                {...MODIFIER_LIMITS.randomness}
                display={m.randomness === 0 ? 'tutte uguali' : `${Math.round(m.randomness * 100)}%`}
                hint="0 = l’effetto è identico su ogni mattone; 1 = ogni variante è molto diversa"
                onChange={(v) => patch(i, { randomness: v })}
              />
              {#if d.count}
                <CastleSlider label="Quante per mattone" value={m.count} {...MODIFIER_LIMITS.count} onChange={(v) => patch(i, { count: v })} />
              {/if}
              <CastleChoice label="Su quali facce" value={m.faces} options={MODIFIER_FACES_META} onChange={(v: StoneModifierFaces) => patch(i, { faces: v })} />
              <small class="cms-seed">Rimescolamenti: {m.seed_offset}</small>
            </div>
          {/if}
        </li>
      {/each}
    </ol>

    <div class="cms-actions">
      <div class="cms-menu">
        <button type="button" class="mini primary" aria-expanded={menuOpen} disabled={list.length >= MODIFIER_LIMITS.stack} onclick={() => (menuOpen = !menuOpen)}>
          <TrackIcon name="plus" size={11} /> Aggiungi effetto
        </button>
        {#if menuOpen}
          <div class="cms-pop" role="menu">
            {#each defs as d (d.kind)}
              <button type="button" role="menuitem" title={d.description} onclick={() => add(d)}>
                <b>{d.label}</b>
                <small>{d.description}</small>
              </button>
            {/each}
          </div>
        {/if}
      </div>
      <button type="button" class="mini" onclick={() => onChange(null)} title="Torna all’aspetto scelto automaticamente dallo stile">Torna automatico</button>
    </div>
    <small class="cms-note">Gli effetti si applicano dall’alto verso il basso. Con «A vista» le facce di appoggio restano piane, così i mattoni combaciano.</small>
  {/if}
</div>

<style>
  .cms-presets {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
    font-size: 10.5px;
  }
  .cms-presets > span {
    color: var(--c-gold, #e6b04f);
    font-weight: 600;
    margin-right: 2px;
  }
  .cms-presets button.active {
    border-color: var(--c-gold, #e6b04f);
    background: #3a2a17;
    color: #fff3dc;
  }
  .cms {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cms-auto {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 7px 9px;
    border-radius: 8px;
    background: #2a2016;
    border: 1px dashed #8a6a3a;
    color: var(--c-gold, #e6b04f);
  }
  .cms-auto div {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 1px;
    color: #f3e3c4;
    font-size: 11px;
  }
  .cms-auto small,
  .cms-note,
  .cms-seed {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
    line-height: 1.35;
  }
  .cms-empty {
    margin: 0;
    font-size: 10.5px;
    color: var(--c-muted, #a8957a);
  }
  .cms-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .cms-item {
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 7px;
    background: var(--c-panel-2, #2a2119);
  }
  .cms-item.open {
    border-color: #8a6a3a;
  }
  .cms-item.off {
    opacity: 0.55;
  }
  .cms-head {
    display: flex;
    align-items: center;
    gap: 3px;
    padding: 3px 4px;
  }
  .cms-head input {
    margin: 0 2px;
    accent-color: var(--c-gold, #e6b04f);
  }
  .cms-head .mini {
    padding: 3px 5px;
  }
  .cms-title {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: baseline;
    gap: 5px;
    padding: 2px 4px;
    background: transparent;
    border: 0;
    text-align: left;
    color: #f3e3c4;
  }
  .cms-title b {
    font-size: 11px;
    white-space: nowrap;
  }
  .cms-title small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cms-n {
    display: inline-grid;
    place-items: center;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: #4a3820;
    font-size: 9px;
    color: var(--c-gold, #e6b04f);
    flex-shrink: 0;
  }
  .cms-body {
    padding: 2px 9px 7px;
    border-top: 1px solid var(--c-border, #4a3b2a);
  }
  .cms-desc {
    margin: 4px 0;
    font-size: 10px;
    color: #d6c4a4;
  }
  .cms-actions {
    display: flex;
    justify-content: space-between;
    gap: 6px;
  }
  .cms-menu {
    position: relative;
  }
  .cms-menu > .mini {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .cms-pop {
    position: absolute;
    left: 0;
    top: calc(100% + 3px);
    z-index: 20;
    width: 260px;
    max-height: 280px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 4px;
    background: #231b13;
    border: 1px solid #8a6a3a;
    border-radius: 8px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.6);
  }
  .cms-pop button {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 1px;
    padding: 5px 7px;
    text-align: left;
    background: transparent;
    border: 0;
    color: #f3e3c4;
  }
  .cms-pop button:hover {
    background: #3a2c1d;
  }
  .cms-pop b {
    font-size: 11px;
  }
  .cms-pop small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
</style>
