<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import type { CadObject, Mesh } from '$lib/models/project';

  // Layout switch and "Aggiungi / Aggiorna": the parts always enter the scene closed.
  let {
    design,
    editingGroupId = null,
    sceneMeshes = [],
    onAddToScene
  }: { design: TerrariumDesign; editingGroupId?: string | null; sceneMeshes?: Mesh[]; onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void } = $props();

  let adding = $state(false);
  async function add() {
    adding = true;
    try {
      const parts = await design.parts(editingGroupId ? [] : sceneMeshes);
      if (!parts?.length) return;
      onAddToScene?.($state.snapshot(parts) as CadObject[], editingGroupId);
      if (!editingGroupId) design.finish();
    } finally {
      adding = false;
    }
  }
</script>

{#if design.command}
  <div class="ta">
    <div class="mech-seg" role="group" aria-label="Disposizione">
      <button type="button" class:active={design.command.layout === 'assembly'} onclick={() => design.patch({ layout: 'assembly' })}>Montato</button>
      <button type="button" class:active={design.command.layout === 'print'} title="Ogni pezzo appoggiato a terra, separato dagli altri" onclick={() => design.patch({ layout: 'print' })}>Pezzi separati</button>
    </div>
    <button type="button" class="primary" disabled={adding || !!design.problem} onclick={() => void add()}>{adding ? 'Calcolo…' : editingGroupId ? 'Aggiorna nella scena' : 'Aggiungi alla scena'}</button>
  </div>
{/if}

<style>
  .ta {
    display: flex;
    gap: 6px;
  }
  .primary {
    flex: 1;
  }
</style>
