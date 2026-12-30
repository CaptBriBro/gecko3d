<script lang="ts">
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { BOARD_CHOICES, firmwareOf, withFirmware } from '$lib/editor/firmwarePlan';
  import type { BoardPort, FirmwareJob } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, latest, onUpdate, onDiagnostics }: {
    project: Project;
    /** the project with what has just been typed */
    latest: () => Project;
    onUpdate: (p: Project) => void;
    onDiagnostics: (job: FirmwareJob) => void;
  } = $props();

  let ports = $state.raw<BoardPort[]>([]);
  let port = $state('');
  let job = $state.raw<FirmwareJob | null>(null);
  let what = $state<'build' | 'upload'>('build');
  let busy = $state(false);
  let asking = $state(false);
  let error = $state('');
  let searched = $state(false);
  let gone = false;
  onDestroy(() => (gone = true));

  let fqbn = $derived(firmwareOf(project).fqbn ?? BOARD_CHOICES[0].fqbn);
  let status = $derived(run.status);
  let ready = $derived(!!status?.arduino_cli && !!status.esp32_core);

  async function search() {
    error = '';
    try {
      ports = await api.firmwarePorts();
      searched = true;
      if (!ports.some((p) => p.port === port)) port = ports.find((p) => p.board)?.port ?? '';
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
  }
  async function work(kind: 'build' | 'upload') {
    busy = true;
    asking = false;
    what = kind;
    error = '';
    job = null;
    try {
      const p = latest();
      const { job_id } = await (kind === 'build' ? api.firmwareBuild(p, fqbn) : api.firmwareUpload(p, fqbn, port));
      for (;;) {
        const j = await api.firmwareJob(job_id);
        if (gone) return;
        job = j;
        if (j.state !== 'running') { onDiagnostics(j); break; }
        await new Promise((r) => setTimeout(r, 800));
      }
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
    finally { busy = false; }
  }
</script>

{#if status && !ready}
  <p class="warning">Per caricare sulla scheda vera servono Arduino IDE e il pacchetto «esp32 by Espressif Systems» (Strumenti → Scheda → Gestore schede). La simulazione funziona anche senza.</p>
{:else}
  <ol>
    <li><label>Che scheda hai?
      <select value={fqbn} disabled={busy} onchange={(e) => onUpdate(withFirmware(project, { fqbn: e.currentTarget.value }))}>
        {#each BOARD_CHOICES as b (b.fqbn)}<option value={b.fqbn}>{b.label}</option>{/each}
        {#if !BOARD_CHOICES.some((b) => b.fqbn === fqbn)}<option value={fqbn}>{fqbn}</option>{/if}
      </select></label></li>
    <li><button type="button" disabled={busy} onclick={() => void work('build')}>{busy && what === 'build' ? 'Compilo…' : 'Prova a compilare'}</button> <small>Controlla che il programma vada bene per la scheda vera. La prima volta può richiedere qualche minuto.</small></li>
    <li>
      <div class="row">Collega la scheda con il cavo USB, poi <button type="button" disabled={busy} onclick={() => void search()}>Cerca la scheda</button></div>
      {#if searched && !ports.length}<p class="warning">Nessuna porta trovata. Alcuni cavi USB danno solo corrente: provane un altro. Se serve, tieni premuto BOOT mentre colleghi la scheda.</p>{/if}
      {#if ports.length}<label>Porta<select bind:value={port} disabled={busy}><option value="">Scegli…</option>{#each ports as p (p.port)}<option value={p.port}>{p.board ?? p.label} · {p.port}</option>{/each}</select></label>{/if}
    </li>
    <li>
      {#if asking}
        <div class="ask" role="alertdialog" aria-label="Conferma caricamento">
          <p><b>Il programma che si trova ora sulla scheda verrà sostituito</b> e non si potrà recuperare da qui. Controlla anche che i collegamenti veri siano uguali a quelli dello schema.</p>
          <button type="button" class="primary" onclick={() => void work('upload')}>Sì, carica su {port}</button>
          <button type="button" onclick={() => (asking = false)}>Annulla</button>
        </div>
      {:else}<button type="button" class="primary" disabled={busy || !port} onclick={() => (asking = true)}>{busy && what === 'upload' ? 'Carico…' : 'Carica sulla scheda'}</button>{#if !port}<small> Prima cerca e scegli la scheda.</small>{/if}{/if}
    </li>
  </ol>
{/if}
{#if error}<p class="error">{error}</p>{/if}
{#if job}
  <p class:error={job.state === 'failed'} class="phase" role="status">{job.state === 'running' ? job.phase || 'Lavoro in corso…' : job.summary || (job.state === 'done' ? (what === 'upload' ? 'Programma caricato sulla scheda.' : 'Compilazione riuscita.') : 'Non riuscito: leggi i messaggi qui sotto.')}</p>
  {#if job.log}<details open={job.state === 'failed'}><summary>Messaggi completi</summary><pre>{job.log}</pre></details>{/if}
{/if}

<style>
  ol{margin:0;padding-left:20px;display:grid;gap:10px}
  .ask{border:1px solid #d9a441;background:#3a2f1c;border-radius:7px;padding:10px}
  .ask p{margin:0 0 8px}
  .phase{margin:10px 0 4px}
  pre{max-height:220px;overflow:auto;background:#10161d;padding:10px;border-radius:6px;font-size:11px;white-space:pre-wrap;overflow-wrap:anywhere}
  summary{cursor:pointer;font-size:12px}
</style>
