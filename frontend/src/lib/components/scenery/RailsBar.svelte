<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import type { CadObject, Project } from '$lib/models/project';
  import type { RailWho } from '$lib/models/scenery';
  import { sceneRails as rails } from '$lib/editor/sceneRails.svelte';

  // Over the 3D view when a track meets a hill or a rock: who adapts, and what is going on.
  let { project, put }: { project: Project; put: (fresh: Map<string, CadObject[]>, step: boolean) => string } = $props();
  onMount(() => rails.attach(() => project, (f, step) => put(f, step)));
  $effect(() => { const p = project; untrack(() => rails.look(p)); });
  const CHOICES: { id: RailWho; label: string; hint: string }[] = [
    { id: 'ground', label: 'Si adatta il terreno', hint: 'Il terreno scava trincee e gallerie, o si alza sotto i binari' },
    { id: 'track', label: 'Si adattano i binari', hint: 'I binari salgono e scendono con il terreno, entro le pendenze del loro kit' },
    { id: 'none', label: 'Nessuno', hint: 'Terreno e binari restano come sono' }
  ];
</script>

{#if rails.met.length || rails.busy || rails.error}
  <div class="bar" role="status">
    <b>Binari e terreno</b>
    <div class="mech-seg" role="group" aria-label="Chi si adatta">
      {#each CHOICES as c (c.id)}<button type="button" class:active={rails.who === c.id} aria-pressed={rails.who === c.id} title={c.hint} disabled={rails.busy || !rails.met.length} onclick={() => rails.choose(c.id)}>{c.label}</button>{/each}
    </div>
    {#if rails.busy}<span>Adatto…</span><button type="button" class="mini" onclick={() => rails.cancel()}>Annulla</button>
    {:else if rails.error}<span class="err" role="alert">{rails.error}</span>
    {:else if rails.said}<span class="ok">{rails.said}</span>{/if}
  </div>
{/if}

<style>
  .bar { position: absolute; left: 50%; top: 76px; transform: translateX(-50%); z-index: 4; display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 5px 9px; max-width: calc(100% - 24px); padding: 5px 12px; border: 1px solid #6f9440; border-radius: 14px; background: #1d2616f2; font-size: 12px; }
  .bar button { padding: 3px 9px; font-size: 11.5px; }
  .ok { color: #b9d98a; }
  .err { color: #ffd08a; max-width: 420px; }
</style>
