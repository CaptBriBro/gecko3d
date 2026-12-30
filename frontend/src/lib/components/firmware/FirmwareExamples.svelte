<script lang="ts">
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { removeElectronicInstance } from '$lib/editor/studioMenu';
  import { firmwareOf, hasSketch } from '$lib/editor/firmwarePlan';
  import type { Project } from '$lib/models/project';
  let { project, onApplied }: { project: Project; onApplied: (p: Project, notes: string[]) => void } = $props();
  let busy = $state('');
  let asking = $state('');
  let error = $state('');
  let old = $derived(Object.keys(firmwareOf(project).devices).filter((x) => project.instances.some((i) => i.id === x)));
  async function use(id: string, clear = false) {
    if (hasSketch(project) && asking !== id) { asking = id; return; }
    asking = '';
    busy = id;
    error = '';
    const before = project;
    try {
      const r = await api.firmwareExample(clear ? old.reduce(removeElectronicInstance, project) : project, id);
      if (project !== before && project.id !== before.id) return;
      run.stop();
      run.live = {};
      onApplied({ ...r.project, revision: project.revision }, r.notes);
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
    finally { busy = ''; }
  }
</script>

<div class="cards">
  {#each run.library?.examples ?? [] as x (x.id)}
    <div class="card">
      <button type="button" disabled={!!busy} onclick={() => void use(x.id)}>
        <b>{busy === x.id ? 'Preparo…' : x.label}</b><span>{x.hint}</span><small>{x.parts.join(' · ')}</small>
      </button>
      {#if asking === x.id}
        <div class="ask"><p>Il programma aperto verrà sostituito.{#if old.length} E i {old.length} componenti del programma di prima?{/if}</p>{#if old.length}<button type="button" class="primary" onclick={() => void use(x.id, true)}>Toglili</button> {/if}<button type="button" class:primary={!old.length} onclick={() => void use(x.id)}>{old.length ? 'Tienili' : 'Sostituisci'}</button> <button type="button" onclick={() => (asking = '')}>Annulla</button></div>
      {/if}
    </div>
  {/each}
</div>
{#if error}<p class="error">{error}</p>{/if}

<style>
  .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:8px}
  .card{display:flex;flex-direction:column}
  .card>button{width:100%;flex:1;text-align:left;display:flex;flex-direction:column;gap:5px;padding:12px}
  .card span{font-size:12px;color:#c3d0dc}
  .card b{font-size:14px;color:#dff5ef}
  .ask{border:1px solid #d9a441;background:#3a2f1c;border-radius:6px;padding:8px;margin-top:4px}
  .ask p{margin:0 0 6px;font-size:12px}
</style>
