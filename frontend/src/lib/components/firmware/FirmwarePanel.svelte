<script lang="ts">
  import { onMount } from 'svelte';
  import FirmwareControls from './FirmwareControls.svelte';
  import FirmwareDevices from './FirmwareDevices.svelte';
  import FirmwareEditor from './FirmwareEditor.svelte';
  import FirmwareEnvironment from './FirmwareEnvironment.svelte';
  import FirmwareExamples from './FirmwareExamples.svelte';
  import FirmwarePins from './FirmwarePins.svelte';
  import FirmwareSerial from './FirmwareSerial.svelte';
  import FirmwareUpload from './FirmwareUpload.svelte';
  import FirmwareWeb from './FirmwareWeb.svelte';
  import RobotCommands from './RobotCommands.svelte';
  import RobotProgram from './RobotProgram.svelte';
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { EMPTY_SKETCH, firmwareOf, runSignature, withFirmware } from '$lib/editor/firmwarePlan';
  import { commandedRobot } from '$lib/editor/robotCommands';
  import type { FirmwareCheck, SourceFile } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, onUpdate, onAddParts, onFit }: { project: Project; onUpdate: (p: Project) => void; onAddParts: () => void; onFit?: () => void } = $props();

  type Tab = 'code' | 'commands' | 'parts' | 'upload';
  let tab = $state<Tab>('code');
  let examples = $state(false);
  let editor: FirmwareEditor | undefined = $state();
  let check = $state.raw<FirmwareCheck | null>(null);
  let notes = $state.raw<string[]>([]);
  let fw = $derived(firmwareOf(project));
  let robot = $derived(commandedRobot(project));
  $effect(() => { if (tab === 'commands' && !robot) tab = 'code'; });
  let general = $derived(run.warnings.filter((w) => !w.device));
  let compilerMissing = $derived(run.status && !run.status.compiler);
  onMount(() => void run.load());

  const setFiles = (files: SourceFile[]) => onUpdate(withFirmware(project, { files }));
  /** Project including what is still being typed. */
  function latest(): Project {
    const files = editor?.flush();
    return files ? withFirmware(project, { files }) : project;
  }
  function start(again: boolean) {
    const p = $state.snapshot(latest()) as Project;
    void (again ? run.restart(p) : run.start(p));
  }

  // wiring problems are checked a moment after each change
  let signature = $derived(runSignature(project));
  $effect(() => {
    signature;
    if (!project.instances.length || !fw.files.length) { check = null; return; }
    let old = false;
    const t = setTimeout(() => api.firmwareCheck(project).then((c) => { if (!old) check = c; }, () => {}), 500);
    return () => { old = true; clearTimeout(t); };
  });
</script>

{#if run.error && !run.library}
  <p class="error">{run.error}</p><button type="button" onclick={() => { run.error = ''; void run.load(); }}>Riprova</button>
{:else if !fw.files.length}
  <RobotProgram {project} onApplied={(p, n) => { onUpdate(p); notes = n; onFit?.(); }} />
  <h3 class="first">Da dove vuoi partire?</h3>
  <p class="muted">Un esempio mette i componenti, i collegamenti e il programma: poi cambi quello che vuoi.</p>
  <FirmwareExamples {project} onApplied={(p, n) => { onUpdate(p); notes = n; onFit?.(); }} />
  <div class="row"><button type="button" onclick={() => setFiles([{ name: 'programma.ino', content: EMPTY_SKETCH }])}>Parti da un programma vuoto</button><button type="button" onclick={onAddParts}>Scegli prima i componenti</button></div>
{:else}
  <div class="top"><FirmwareControls {project} ready={!compilerMissing} onStart={start} /></div>
  {#if compilerMissing}<p class="warning">Per simulare serve un compilatore C++ sul computer. {run.status!.messages.join(' ')}</p>{/if}
  {#each [...new Set([...notes, ...run.notes, ...(check?.warnings ?? [])])] as n, i (i)}<p class="note">{n}</p>{/each}
  {#each general as w (w.id)}<p class={w.severity === 'error' ? 'error' : w.severity === 'warning' ? 'warning' : 'note'}>{w.message}</p>{/each}

  <RobotProgram {project} onApplied={(p, n) => { onUpdate(p); notes = n; }} />

  <div class="tabs" role="tablist" aria-label="Parti del programma">
    <button type="button" role="tab" aria-selected={tab === 'code'} class:active={tab === 'code'} onclick={() => (tab = 'code')}>Programma</button>
    {#if robot}<button type="button" role="tab" aria-selected={tab === 'commands'} class:active={tab === 'commands'} onclick={() => { editor?.flush(); tab = 'commands'; }}>Comandi</button>{/if}
    <button type="button" role="tab" aria-selected={tab === 'parts'} class:active={tab === 'parts'} onclick={() => { editor?.flush(); tab = 'parts'; }}>Componenti e ambiente</button>
    <button type="button" role="tab" aria-selected={tab === 'upload'} class:active={tab === 'upload'} onclick={() => { editor?.flush(); tab = 'upload'; }}>Carica sulla scheda vera</button>
  </div>

  {#if tab === 'code'}
    <FirmwareEditor bind:this={editor} files={fw.files} diagnostics={run.diagnostics} onFiles={setFiles} onRun={() => start(run.active)} />
    <h3>Messaggi del programma</h3>
    <FirmwareSerial />
    <details bind:open={examples}><summary>Parti da un esempio</summary>{#if examples}<FirmwareExamples {project} onApplied={(p, n) => { onUpdate(p); notes = n; examples = false; onFit?.(); }} />{/if}</details>
  {:else if tab === 'commands' && robot}
    <RobotCommands {project} group={robot} {latest} onApplied={(p, n) => { onUpdate(p); notes = n; }} />
    <h3>Terminale</h3>
    <FirmwareSerial />
  {:else if tab === 'parts'}
    <FirmwareDevices {project} {check} {onUpdate} onAdd={onAddParts} />
    <h3>Ambiente intorno ai sensori</h3>
    <FirmwareEnvironment {project} {onUpdate} />
    <details><summary>Contatti dell’ESP32</summary><FirmwarePins /></details>
  {:else}
    <FirmwareUpload {project} {latest} {onUpdate} onDiagnostics={(j) => { run.diagnostics = j.diagnostics; }} />
  {/if}
  {#if run.web && tab !== 'upload'}<h3>Pagina web del programma</h3><FirmwareWeb />{/if}
{/if}

<style>
  .first{margin-top:0;font-size:15px}
  .top{position:sticky;top:0;z-index:2;background:#1a2430;padding:8px;margin:-4px -4px 8px;border-radius:7px;border:1px solid #2f3d4c}
  .tabs{display:flex;gap:4px;margin:10px 0;border-bottom:1px solid #384959}
  .tabs button{border-radius:6px 6px 0 0;border-bottom:0;font-size:12px}
  .tabs button.active{background:#2c665c;border-color:#69c7b2}
  .note{margin:6px 0;padding:6px 10px;border-left:3px solid #5b8fb5;background:#1f2d3b;font-size:12px}
  details{margin-top:12px}
  summary{cursor:pointer;font-size:12px;margin-bottom:8px}
</style>
