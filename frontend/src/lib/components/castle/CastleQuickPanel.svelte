<script lang="ts" module>
  export type QuickSection = 'shape' | 'plan' | 'towers' | 'moat' | 'brick' | 'decor';
</script>

<script lang="ts">
  import { untrack } from 'svelte';
  import {
    QUICK_LIMITS,
    defaultStructureCommand,
    type CastleCatalogEntry,
    type CastleLayoutCommand,
    type CastlePlacement,
    type Moat,
    type QuickBuild
  } from '$lib/models/castle';
  import {
    PERIMETER_TEMPLATES,
    boundsOfPoints,
    centroid,
    clamp,
    edgeLength,
    formatMm,
    isDecorEntry,
    isTowerEntry,
    perimeterEdges,
    perimeterTemplate,
    snap,
    structureFromEntry,
    type PerimeterTemplateId,
    type Pt2
  } from '$lib/editor/castlePlan';
  import TrackIcon from '../track/TrackIcon.svelte';
  import CastleBrickSelector from './CastleBrickSelector.svelte';
  import CastleCatalogGrid from './CastleCatalogGrid.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleMoatPanel from './CastleMoatPanel.svelte';
  import CastleQuickPlan, { type QuickTool } from './CastleQuickPlan.svelte';
  import CastleSlider from './CastleSlider.svelte';
  import CastleStructureGlyph from './CastleStructureGlyph.svelte';

  // "Costruzione rapida": perimeter templates, live 2D plan, tower type, heights,
  // keep / moat toggles, decor markers and "Usa il mio mattone".
  let {
    command,
    structures,
    planHeight = 320,
    sections = ['shape', 'plan', 'towers', 'moat', 'brick', 'decor'],
    initialTool = 'edit',
    onChange,
    onOpenBrickEditor
  }: {
    command: CastleLayoutCommand & { quick: QuickBuild };
    structures: CastleCatalogEntry[];
    planHeight?: number;
    /** which parts to show (guided paths show one group per step) */
    sections?: QuickSection[];
    initialTool?: QuickTool;
    onChange: (patch: Partial<CastleLayoutCommand>) => void;
    onOpenBrickEditor?: () => void;
  } = $props();

  let quick = $derived(command.quick);
  let masonry = $derived(command.masonry);
  let m = $derived(masonry.module);
  let c = $derived(masonry.course);
  let tool = $state<QuickTool>(untrack(() => initialTool));
  const show = (s: QuickSection) => sections.includes(s);
  let selectedDecor = $state(-1);

  let towers = $derived(structures.filter(isTowerEntry));
  let decorEntries = $derived(structures.filter(isDecorEntry));
  let towerEntry = $derived(towers.find((t) => t.id === quick.tower));
  let edges = $derived(perimeterEdges(quick.perimeter.length, quick.closed && quick.perimeter.length >= 3));
  let perimeterLength = $derived(edges.reduce((s, [i, j]) => s + edgeLength(quick.perimeter[i], quick.perimeter[j]), 0));
  let size = $derived.by(() => {
    const b = boundsOfPoints(quick.perimeter.map((p) => ({ x: p[0], y: p[1] })));
    return { w: b.maxX - b.minX, h: b.maxY - b.minY };
  });

  function setQuick(patch: Partial<QuickBuild>) {
    onChange({ quick: { ...quick, ...patch }, preset: 'quick' });
  }

  function applyTemplate(id: PerimeterTemplateId) {
    const target = Math.max(size.w, size.h, 16 * m);
    setQuick({ perimeter: perimeterTemplate(id, snap(target, 2 * m), m), closed: true, gate_edge: 0 });
    tool = 'edit';
  }

  function scaleBy(k: number) {
    const [cx, cy] = centroid(quick.perimeter);
    const next = quick.perimeter.map((p) => [snap(cx + (p[0] - cx) * k, m), snap(cy + (p[1] - cy) * k, m)] as Pt2);
    const ok = perimeterEdges(next.length, quick.closed).every(([i, j]) => edgeLength(next[i], next[j]) >= m);
    if (ok) setQuick({ perimeter: next });
  }

  function startDrawing() {
    setQuick({ perimeter: [], closed: false, gate_edge: -1 });
    tool = 'draw';
  }

  function templatePath(id: PerimeterTemplateId) {
    const p = perimeterTemplate(id, 40, 1);
    return 'M' + p.map((q) => `${q[0] + 24} ${24 - q[1]}`).join('L') + 'Z';
  }

  // decor markers live in layout.items (placed structures) next to the quick perimeter
  let decor = $derived(command.items);
  function addDecor(e: CastleCatalogEntry) {
    if (command.items.length >= 40) return;
    const [cx, cy] = quick.perimeter.length ? quick.perimeter[Math.min(command.items.length, quick.perimeter.length - 1)] : [0, 0];
    const s = structureFromEntry(defaultStructureCommand(e.id, masonry), e);
    const item: CastlePlacement = { structure: s, x: snap(cx, m), y: snap(cy, m), rotation: 0 };
    onChange({ items: [...command.items, item] });
    selectedDecor = command.items.length;
  }
  function moveDecor(i: number, x: number, y: number) {
    onChange({ items: command.items.map((it, k) => (k === i ? { ...it, x, y } : it)) });
  }
  function removeDecor(i: number) {
    onChange({ items: command.items.filter((_, k) => k !== i) });
    selectedDecor = -1;
  }

  let decorLabel = $derived(new Map(structures.map((s) => [s.id, s.label])));
</script>

<div class="cqk">
  {#if show('shape')}
  <div class="cqk-templates" role="group" aria-label="Forma del castello">
    {#each PERIMETER_TEMPLATES as t (t.id)}
      <button type="button" title={t.hint} onclick={() => applyTemplate(t.id)}>
        <svg width="48" height="48" viewBox="0 0 48 48" aria-hidden="true">
          <path d={templatePath(t.id)} fill="#3b2c1c" stroke="#d8b77f" stroke-width="2.5" stroke-linejoin="round" />
        </svg>
        <span>{t.label}</span>
      </button>
    {/each}
  </div>

  <div class="cqk-tools" role="toolbar" aria-label="Strumenti della pianta">
    <button type="button" class:active={tool === 'edit'} onclick={() => (tool = 'edit')} title="Trascina gli angoli, «+» per aggiungerne uno, doppio clic per toglierlo">
      <TrackIcon name="piece" size={13} /> Modifica
    </button>
    <button type="button" class:active={tool === 'draw'} onclick={() => (tool === 'draw' ? (tool = 'edit') : startDrawing())} title="Ricomincia: clicca sulla griglia per mettere gli angoli, clicca il primo per chiudere">
      <CastleIcon name="pencil" size={13} /> Disegna
    </button>
    <button type="button" class:active={tool === 'gate'} disabled={edges.length === 0} onclick={() => (tool = tool === 'gate' ? 'edit' : 'gate')} title="Clicca un muro per metterci la porta con il ponte levatoio">
      <CastleIcon name="gate" size={13} /> Porta
    </button>
    {#if !quick.closed && quick.perimeter.length >= 3}
      <button type="button" onclick={() => { setQuick({ closed: true }); tool = 'edit'; }} title="Unisci l’ultimo angolo al primo">
        <CastleIcon name="close-ring" size={13} /> Chiudi
      </button>
    {/if}
    <span class="cqk-spacer"></span>
    <button type="button" class="mini" onclick={() => scaleBy(0.9)} title="Rimpicciolisci il perimetro" aria-label="Rimpicciolisci">−10%</button>
    <button type="button" class="mini" onclick={() => scaleBy(1.1)} title="Ingrandisci il perimetro" aria-label="Ingrandisci">+10%</button>
  </div>
  {/if}

  {#if show('plan')}
  <p class="cqk-help">
    {#if tool === 'draw'}
      <b>Disegna:</b> clicca sulla griglia per mettere gli angoli delle mura{quick.perimeter.length >= 3 ? '; clicca il primo angolo (o premi Invio) per chiudere il castello' : ''}. Esc per finire aperto.
    {:else if tool === 'gate'}
      <b>Porta:</b> clicca il muro dove vuoi la porta con il ponte levatoio (clicca di nuovo per toglierla).
    {:else}
      Trascina gli <b>angoli dorati</b> · <b>+</b> a metà muro aggiunge un angolo · doppio clic o Canc toglie l’angolo selezionato.
    {/if}
  </p>

  <CastleQuickPlan
    {quick}
    {masonry}
    tower={towerEntry}
    moat={command.moat ? command.moat_settings : null}
    {decor}
    {structures}
    {selectedDecor}
    {tool}
    height={planHeight}
    onChange={setQuick}
    onTool={(t) => (tool = t)}
    onDecorSelect={(i) => (selectedDecor = i)}
    onDecorMove={moveDecor}
  />
  <div class="cqk-stats">
    <span>{quick.perimeter.length} angoli</span>
    <span>{edges.length} tratti di mura · {formatMm(perimeterLength)}</span>
    <span>ingombro {formatMm(size.w)} × {formatMm(size.h)}</span>
    <span>{quick.gate_edge >= 0 && quick.gate_edge < edges.length ? `porta sul muro ${quick.gate_edge + 1}` : 'senza porta'}</span>
  </div>
  {/if}

  {#if show('towers')}
  <h4 class="cqk-h">Torri agli angoli</h4>
  <div class="cqk-towers" role="radiogroup" aria-label="Tipo di torre">
    <button type="button" role="radio" aria-checked={quick.tower === 'none'} class:active={quick.tower === 'none'} onclick={() => setQuick({ tower: 'none' })}>
      <svg width="54" height="40" viewBox="0 0 64 48" aria-hidden="true"><path d="M4 44V20h56v24z" fill="#cfb07a" stroke="#5b4327" /><path d="M4 30h56" stroke="#a98a58" /></svg>
      <span>Nessuna torre</span>
    </button>
    {#each towers as t (t.id)}
      <button type="button" role="radio" aria-checked={quick.tower === t.id} class:active={quick.tower === t.id} title={t.description} onclick={() => setQuick({ tower: t.id })}>
        <CastleStructureGlyph id={t.id} group={t.group} size={54} />
        <span>{t.label}</span>
      </button>
    {/each}
    {#if !towers.length}
      <small class="cqk-muted">Il catalogo torri non è ancora arrivato dal server: verrà usata la torre «{quick.tower}».</small>
    {/if}
  </div>

  <CastleSlider label="Altezza delle mura" value={quick.wall_height} {...QUICK_LIMITS.wall_height} max={Math.min(QUICK_LIMITS.wall_height.max, 80)} display={`${quick.wall_height} corsi · ${formatMm(quick.wall_height * c)}`} onChange={(v) => setQuick({ wall_height: v })} />
  {#if quick.tower !== 'none'}
    <CastleSlider label="Torri più alte delle mura di" value={quick.tower_extra_courses} {...QUICK_LIMITS.tower_extra_courses} max={30} display={quick.tower_extra_courses ? `+${quick.tower_extra_courses} corsi · ${formatMm(quick.tower_extra_courses * c)}` : 'stessa altezza'} onChange={(v) => setQuick({ tower_extra_courses: v })} />
    <CastleSlider label="Raggio delle torri" value={quick.tower_radius} min={Math.max(QUICK_LIMITS.tower_radius.min, m)} max={Math.min(QUICK_LIMITS.tower_radius.max, 12 * m)} step={m / 2} display={`${Math.round((quick.tower_radius / m) * 10) / 10} moduli · ${formatMm(quick.tower_radius, 1)}`} onChange={(v) => setQuick({ tower_radius: clamp(v, QUICK_LIMITS.tower_radius.min, QUICK_LIMITS.tower_radius.max) })} />
  {/if}
  {/if}

  {#if show('towers') || show('moat')}
  <div class="cqk-toggles" class:single={!(show('towers') && show('moat'))}>
    {#if show('towers')}
    <button type="button" class:on={quick.keep} aria-pressed={quick.keep} onclick={() => setQuick({ keep: !quick.keep })}>
      <CastleIcon name="keep" size={18} />
      <span><b>Mastio al centro</b><small>la torre principale nel cortile</small></span>
    </button>
    {/if}
    {#if show('moat')}
    <button type="button" class:on={command.moat} class="water" aria-pressed={command.moat} onclick={() => onChange({ moat: !command.moat })}>
      <CastleIcon name="moat" size={18} />
      <span><b>Fossato</b><small>acqua tutto intorno</small></span>
    </button>
    {/if}
  </div>
  {/if}
  {#if show('moat')}
  {#if command.moat}
    <CastleMoatPanel moat={command.moat_settings} onChange={(p: Partial<Moat>) => onChange({ moat_settings: { ...command.moat_settings, ...p } })} />
  {/if}
  {/if}

  {#if show('brick')}
  <CastleBrickSelector value={quick.brick} onChange={(b) => setQuick({ brick: b })} onOpenEditor={onOpenBrickEditor} />
  {/if}

  {#if show('towers')}
  <details class="cqk-adv">
    <summary>Più opzioni: spessore e torri intermedie</summary>
    <CastleSlider label="Spessore delle mura" value={quick.wall_thickness} {...QUICK_LIMITS.wall_thickness} display={`${quick.wall_thickness} moduli · ${formatMm(quick.wall_thickness * m)}`} onChange={(v) => setQuick({ wall_thickness: v })} />
    <CastleSlider
      label="Torre intermedia ogni"
      value={quick.long_wall_tower_every}
      min={0}
      max={Math.min(QUICK_LIMITS.long_wall_tower_every.max, 60 * m)}
      step={m * 2}
      display={quick.long_wall_tower_every ? formatMm(quick.long_wall_tower_every) : 'mai'}
      hint="Sui muri lunghi aggiunge torri in mezzo (0 = mai)"
      onChange={(v) => setQuick({ long_wall_tower_every: v })}
    />
  </details>
  {/if}

  {#if show('decor')}
  <details class="cqk-adv">
    <summary>Decori: lanterne, stendardi, prese per tubi… ({decor.length})</summary>
    <p class="cqk-muted">Scegli un decoro e trascinalo nella pianta sopra un muro o una torre. Ogni decoro è un pezzo stampabile separato.</p>
    <CastleCatalogGrid entries={decorEntries} maxHeight={200} columns={4} emptyText="I decori non sono ancora disponibili sul server." onSelect={addDecor}>
      {#snippet glyph(e)}
        <CastleStructureGlyph id={e.id} group={e.group} size={44} />
      {/snippet}
    </CastleCatalogGrid>
    {#if decor.length}
      <ul class="cqk-decor">
        {#each decor as d, i (i)}
          <li class:sel={i === selectedDecor}>
            <button type="button" class="cqk-decor-name" onclick={() => (selectedDecor = i)}>{decorLabel.get(d.structure.structure) ?? d.structure.structure}</button>
            <span>{Math.round(d.x)}, {Math.round(d.y)} mm</span>
            <button type="button" class="mini" title="Togli questo decoro" onclick={() => removeDecor(i)}><TrackIcon name="trash" size={11} /></button>
          </li>
        {/each}
      </ul>
    {/if}
  </details>
  {/if}
</div>

<style>
  .cqk {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cqk-templates {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 4px;
  }
  .cqk-templates button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1px;
    padding: 3px 2px;
    font-size: 9.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #ecdcbf;
    border-radius: 8px;
  }
  .cqk-templates button:hover {
    border-color: var(--c-gold, #e6b04f);
  }
  .cqk-templates svg {
    width: 34px;
    height: 34px;
  }
  .cqk-tools {
    display: flex;
    gap: 3px;
    align-items: center;
    flex-wrap: wrap;
  }
  .cqk-tools > button:not(.mini) {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 8px;
    font-size: 10.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #ecdcbf;
  }
  .cqk-tools > button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 22%, #2a2119);
    color: #fff3dc;
  }
  .cqk-spacer {
    flex: 1;
  }
  .cqk-help {
    margin: 0;
    font-size: 10px;
    color: #d6c4a4;
    line-height: 1.4;
  }
  .cqk-stats {
    display: flex;
    flex-wrap: wrap;
    gap: 3px 10px;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
  }
  .cqk-h {
    margin: 6px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
  .cqk-towers {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: 78px;
    gap: 4px;
    overflow-x: auto;
    padding-bottom: 3px;
  }
  .cqk-towers button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1px;
    padding: 4px 2px;
    font-size: 9.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #ecdcbf;
    border-radius: 8px;
  }
  .cqk-towers button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 16%, #2a2119);
    box-shadow: 0 0 10px -3px var(--c-glow, #ffc861);
  }
  .cqk-towers span {
    text-align: center;
    line-height: 1.15;
  }
  .cqk-toggles {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5px;
    margin: 3px 0;
  }
  .cqk-toggles.single {
    grid-template-columns: 1fr;
  }
  .cqk-toggles button {
    display: flex;
    align-items: center;
    gap: 7px;
    text-align: left;
    padding: 6px 8px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #c9b79a;
  }
  .cqk-toggles span {
    display: flex;
    flex-direction: column;
    gap: 1px;
  }
  .cqk-toggles b {
    font-size: 11px;
    color: #f3e3c4;
  }
  .cqk-toggles small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
  .cqk-toggles button.on {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 18%, #2a2119);
    color: var(--c-gold, #e6b04f);
  }
  .cqk-toggles button.water.on {
    border-color: #5fb3c9;
    background: #1d2a2e;
    color: #7fd0e3;
  }
  .cqk-adv {
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .cqk-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
  .cqk-muted {
    margin: 3px 0;
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
  .cqk-decor {
    list-style: none;
    margin: 5px 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .cqk-decor li {
    display: flex;
    align-items: center;
    gap: 5px;
    font-size: 10px;
    padding: 2px 4px;
    border-radius: 5px;
  }
  .cqk-decor li.sel {
    background: #3a2c1d;
  }
  .cqk-decor-name {
    flex: 1;
    text-align: left;
    padding: 2px 4px;
    background: transparent;
    border: 0;
    color: #f3e3c4;
    font-size: 10.5px;
  }
  .cqk-decor span {
    color: var(--c-muted, #a8957a);
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }
</style>
