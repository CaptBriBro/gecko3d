<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import { addModule, childrenOf, duplicateModule, moduleName, moveModule, removeModule, topModule } from '$lib/editor/terrariumPlan';
  import type { TerrariumModule, TerrariumModuleKind } from '$lib/models/terrarium';

  // The pieces of the terrarium, top to bottom, and the buttons that add new ones.
  let { design, addable = true }: { design: TerrariumDesign; addable?: boolean } = $props();

  let modules = $derived(design.command?.modules ?? []);
  let full = $derived(modules.length >= (design.catalog?.limits.modules ?? 1));
  let where = $state<'top' | 'selected' | 'floor'>('top');

  function apply(next: TerrariumModule[]) {
    const added = next.find((m) => !modules.some((x) => x.id === m.id));
    design.setModules(next, added?.id);
  }
  function add(kind: TerrariumModuleKind) {
    if (!design.catalog) return;
    const now = design.modulesSnapshot();
    const on = where === 'floor' ? null : where === 'selected' ? (design.selected?.id ?? null) : (topModule(now)?.id ?? null);
    apply(addModule(design.catalog, now, kind, on));
  }
</script>

{#if design.catalog}
  {#if addable}
    <div class="ts-add">
      <label>Aggiungi
        <select bind:value={where}>
          <option value="top">in cima</option>
          <option value="selected">sopra quello scelto</option>
          <option value="floor">a terra, di fianco</option>
        </select>
      </label>
      {#each design.catalog.modules as m (m.id)}
        <button type="button" disabled={full} title={full ? 'Numero massimo di pezzi raggiunto' : m.hint} onclick={() => add(m.id)}>+ {m.label}</button>
      {/each}
    </div>
  {/if}
  <ol class="ts">
    {#each [...modules].reverse() as m (m.id)}
      {@const below = modules.find((x) => x.id === m.on)}
      <li class:on={m.id === design.selected?.id}>
        <button type="button" class="ts-name" aria-pressed={m.id === design.selected?.id} onclick={() => (design.selectedId = m.id)}>
          <b>{moduleName(design.catalog, m)}</b>
          <small>{m.width} × {m.depth} × {m.height} mm · {below ? `su ${moduleName(design.catalog, below)}` : 'a terra'}</small>
        </button>
        <button type="button" class="mini" title="Sposta su (prende le misure di quel posto)" aria-label="Sposta su" disabled={!childrenOf(modules, m.id).length} onclick={() => apply(moveModule(design.modulesSnapshot(), m.id, 1))}>↑</button>
        <button type="button" class="mini" title="Sposta giù (prende le misure di quel posto)" aria-label="Sposta giù" disabled={!m.on} onclick={() => apply(moveModule(design.modulesSnapshot(), m.id, -1))}>↓</button>
        <button type="button" class="mini" title="Duplica qui sopra" aria-label="Duplica" disabled={full} onclick={() => apply(duplicateModule(design.modulesSnapshot(), m.id))}>⧉</button>
        <button type="button" class="mini" title="Togli" aria-label="Togli" disabled={modules.length < 2} onclick={() => apply(removeModule(design.modulesSnapshot(), m.id))}>✕</button>
      </li>
    {/each}
  </ol>
{/if}

<style>
  .ts-add {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
  }
  .ts-add label {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 5px;
    font-size: 11px;
    width: 100%;
  }
  .ts-add button {
    font-size: 11px;
  }
  .ts {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .ts li {
    display: flex;
    gap: 3px;
    align-items: center;
    padding: 3px;
    border: 1px solid #2f4035;
    border-radius: 6px;
    background: #17211b;
  }
  .ts li.on {
    border-color: #7fd18c;
    background: #203526;
  }
  .ts-name {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    text-align: left;
    background: none;
    border: 0;
    font-size: 12px;
  }
  .ts-name small {
    font-size: 10px;
    color: var(--muted);
  }
</style>
