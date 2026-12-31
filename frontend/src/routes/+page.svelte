<script lang="ts">
  import { onMount } from 'svelte';
  import { projectStore } from '$lib/stores/project';
  import type { Project } from '$lib/models/project';
  import Studio3D from '$lib/workbenches/Studio3D.svelte';
  import GeckoBrand from '$lib/components/GeckoBrand.svelte';
  import favicon from '$lib/assets/gecko-favicon.png';
  import './studio.css';
  import './gecko-theme.css';

  const data = projectStore.data;
  const status = projectStore.status;

  let error = $state('');
  let projectBusy = $state(false);
  let guard = $state<'none' | 'busy' | 'workflow'>('none');

  function canLeave(): boolean {
    if (projectBusy || projectStore.busy || guard === 'busy') {
      error = 'Completa l’operazione in corso prima di cambiare progetto.';
      return false;
    }
    return (
      guard !== 'workflow' ||
      window.confirm(
        'Hai salvato il lavoro? Cambiare progetto può perdere le modifiche non salvate nello strumento aperto.'
      )
    );
  }

  async function switchProject(load: () => Promise<Project>): Promise<boolean> {
    if (!canLeave()) return false;
    if (
      projectStore.isDirty() &&
      !window.confirm('Il progetto ha modifiche non salvate. Vuoi lasciarlo senza salvarle?')
    ) {
      return false;
    }
    projectBusy = true;
    error = '';
    try {
      await load();
      return true;
    } catch (e) {
      error = String(e);
      return false;
    } finally {
      projectBusy = false;
    }
  }

  async function newDemo() {
    if (!window.confirm('Creare un nuovo progetto dimostrativo?')) return;
    await switchProject(() => projectStore.demo());
  }

  function update(p: Project) {
    if ($data?.id !== p.id) return;
    projectStore.update(() => p);
  }

  async function save() {
    if (projectBusy || guard === 'busy') return;
    try {
      await projectStore.save();
      error = '';
    } catch (e) {
      error = String(e);
    }
  }

  onMount(() => {
    projectStore.init().catch((e) => (error = String(e)));
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      if (projectStore.isDirty()) {
        e.preventDefault();
        e.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  });
</script>

<svelte:head>
  <title>Gecko3D</title>
  <link rel="icon" type="image/png" href={favicon} />
  <meta name="description" content="Editor 3D CAD e ECAD locale unificato" />
</svelte:head>

{#if error}
  <div class="global-error" role="alert">
    <span>{error}</span>
    <button type="button" onclick={() => (error = '')}>Chiudi</button>
  </div>
{/if}

{#if $data}
  <Studio3D
    project={$data}
    status={$status}
    {projectBusy}
    onUpdate={update}
    onReplaceIfCurrent={(expected, next) => projectStore.replaceIfCurrent(expected, next)}
    onSave={save}
    onNewDemo={newDemo}
    onSwitchProject={(id) => switchProject(() => projectStore.open(id))}
    onNewBlank={(name) => switchProject(() => projectStore.newBlank(name))}
    onRestoreCopy={(p, name) => switchProject(() => projectStore.restoreCopy(p, name))}
    onRestoreBundle={(file, name, sha) =>
      switchProject(() => projectStore.restoreBundle(file, name, sha))}
    onGuardChange={(v) => (guard = v)}
  />
{:else}
  <div class="studio-loading">
    <GeckoBrand />
    <p class="muted">{$status || 'Connessione al backend locale…'}</p>
  </div>
{/if}
