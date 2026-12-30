<script lang="ts">
  import { api, download } from '$lib/services/api';
  import { generateSceneJson, generateScenePython } from '$lib/editor/sceneCodegen';
  import SmartCodeEditor from './SmartCodeEditor.svelte';
  import type { CadObject, Project } from '$lib/models/project';

  let {
    project,
    selectedCadId = '',
    onApplyScript,
    onClose
  }: {
    project: Project;
    selectedCadId?: string;
    onApplyScript: (objects: CadObject[], selectedId: string, updatedProject?: Project | null) => void;
    onClose: () => void;
  } = $props();

  let tab = $state<'python' | 'json'>('python');
  let editable = $state(false);
  let expanded = $state(false);
  let editedCode = $state('');
  let running = $state(false);
  let log = $state('');
  let copied = $state(false);

  let livePython = $derived(generateScenePython(project));
  let liveJson = $derived(generateSceneJson(project));
  let displayed = $derived(tab === 'python' ? (editable ? editedCode : livePython) : liveJson);

  function toggleEditable() {
    if (!editable) {
      editedCode = livePython;
      tab = 'python';
      editable = true;
      log = '';
    } else {
      editable = false;
      log = '';
    }
  }

  function resync() {
    editedCode = livePython;
    log = 'Sincronizzato con la vista 3D.';
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(displayed);
      copied = true;
      setTimeout(() => (copied = false), 1500);
    } catch (e) {
      log = 'Copia non riuscita: ' + String(e);
    }
  }

  function saveFile() {
    const ext = tab === 'python' ? 'py' : 'json';
    const mime = tab === 'python' ? 'text/x-python' : 'application/json';
    const slug = (project.name || 'forma-scena').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'forma-scena';
    download(new Blob([displayed], { type: mime }), `${slug}.${ext}`);
  }

  async function runScript() {
    if (running || tab !== 'python' || !editable) return;
    running = true;
    log = 'Esecuzione…';
    const snapshot = project;
    try {
      const r = await api.script(project.cad_objects, selectedCadId, editedCode, snapshot);
      if (project !== snapshot) throw Error('Il progetto è cambiato durante l’esecuzione.');
      onApplyScript(r.objects, r.selected, r.project);
      log = (r.log ? r.log + '\n' : '') + 'Scena aggiornata.';
    } catch (e) {
      log = 'Errore: ' + String(e);
    } finally {
      running = false;
    }
  }
</script>

<section class="live-code-panel" class:expanded aria-label="Codice live della vista 3D">
  <div class="code-head">
    <div class="code-tabs" role="tablist">
      <button type="button" role="tab" aria-selected={tab === 'python'} class:active={tab === 'python'} onclick={() => (tab = 'python')}>
        Python (live)
      </button>
      <button type="button" role="tab" aria-selected={tab === 'json'} class:active={tab === 'json'} onclick={() => { tab = 'json'; editable = false; }}>
        JSON scena
      </button>
    </div>

    <div class="code-actions">
      {#if tab === 'python'}
        <button type="button" class="mini" class:toggled={editable} onclick={toggleEditable}>
          {editable ? 'Solo lettura live' : 'Modifica ed esegui'}
        </button>
        {#if editable}
          <button type="button" class="mini" onclick={resync}>Risincronizza</button>
          <button type="button" class="mini primary" disabled={running} onclick={runScript}>
            {running ? 'Eseguo…' : '▶ Esegui sulla scena'}
          </button>
        {/if}
      {/if}
      <button type="button" class="mini" onclick={copyCode}>{copied ? 'Copiato!' : 'Copia'}</button>
      <button type="button" class="mini" onclick={saveFile}>Scarica {tab === 'python' ? '.py' : '.json'}</button>
      <button type="button" class="mini" onclick={() => (expanded = !expanded)}>{expanded ? 'Riduci' : 'Espandi'}</button>
      <button type="button" class="mini" onclick={onClose} title="Chiudi finestra codice">×</button>
    </div>
  </div>

  {#if tab === 'python'}
    <SmartCodeEditor
      value={editable ? editedCode : livePython}
      objects={project.cad_objects}
      readonly={!editable}
      ariaLabel="Editor Python della scena"
      onChange={(next) => (editedCode = next)}
      onRun={() => void runScript()}
    />
  {:else}
    <pre class="code-area readonly">{displayed}</pre>
  {/if}

  {#if log}
    <div class="code-log" role="status">{log}</div>
  {/if}
</section>
