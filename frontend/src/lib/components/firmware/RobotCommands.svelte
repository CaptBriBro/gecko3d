<script lang="ts">
  /** Which input gives which command to the robot. The program on the ESP32 is what reads them. */
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { deviceDef } from '$lib/editor/firmwarePlan';
  import { actionName, controlsProblem, readsCommands } from '$lib/editor/robotCommands';
  import type { RobotControls } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, group, latest, onApplied }: { project: Project; group: string; latest: () => Project; onApplied: (p: Project, notes: string[]) => void } = $props();

  let saved = $derived(project.firmware?.controls?.group === group ? project.firmware.controls : null);
  let draft = $state<RobotControls | null>(null);
  let base = '';
  // follows the project, also after an undo
  $effect(() => {
    const now = JSON.stringify(saved);
    if (now !== base) { base = now; draft = saved ? (JSON.parse(now) as RobotControls) : null; }
  });
  let dirty = $derived(!!draft && JSON.stringify(draft) !== JSON.stringify(saved));
  let reads = $derived(readsCommands(project));
  let problem = $derived(draft ? controlsProblem(draft) : '');
  let busy = $state(false);
  let error = $state('');
  let done = $state(false);
  let buttons = $derived(project.instances.filter((i) => deviceDef(run.library, project, i.id)?.model === 'button'));

  async function apply() {
    busy = true;
    error = '';
    const id = project.id;
    try {
      const r = await api.firmwareRobotCommands(latest(), group, draft ? ($state.snapshot(draft) as RobotControls) : null, !reads);
      if (project.id !== id) return;
      onApplied({ ...r.project, revision: project.revision }, r.notes);
      done = true;
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
    finally { busy = false; }
  }
  function add() {
    if (!draft) return;
    const n = draft.commands.length + 1;
    draft.commands.push({ action: actionName(`nuovo ${n}`, draft.commands.map((c) => c.action)), label: `Nuovo ${n}`, word: '', button: null });
  }
  /** The function takes the name of a new command until the program has it. */
  function rename(i: number, label: string) {
    const c = draft!.commands[i];
    c.label = label;
    if (!saved?.commands.some((k) => k.action === c.action)) c.action = actionName(label, draft!.commands.filter((_, k) => k !== i).map((k) => k.action));
  }
</script>

{#if !reads}<p class="warning">Il programma aperto non legge ancora questi comandi. Posso scriverne uno che li usa: prende il posto di quello aperto. Per tornare indietro usa Annulla.</p>{/if}
{#if !draft}
  <button type="button" class="primary" disabled={busy} onclick={() => void apply()}>{busy ? 'Scrivo…' : 'Aggiungi i comandi al robot'}</button>
{:else}
  <p class="muted">Scegli che cosa fa partire ogni comando. Il programma sull’ESP32 lo riceve e muove il robot: funziona così qui e sulla scheda vera.</p>
  <div class="ways">
    <label class="check"><input type="checkbox" bind:checked={draft.serial} />Terminale (cavo USB)</label>
    <label>Wi-Fi
      <select bind:value={draft.wifi}><option value="off">Spento</option><option value="ap">Il robot crea la sua rete</option><option value="station">Il robot si collega alla rete di casa</option></select>
    </label>
  </div>
  <table>
    <thead><tr><th>Comando</th><th>Parola nel terminale</th><th>Pulsante sulla scheda</th><th></th></tr></thead>
    <tbody>
      {#each draft.commands as c, i (i)}
        <tr>
          <td><input aria-label="Nome del comando" value={c.label} maxlength="30" oninput={(e) => rename(i, e.currentTarget.value)} title={`Nel programma: comando_${c.action}()`} /></td>
          <td><input aria-label={`Parola per ${c.label}`} class="word" bind:value={c.word} maxlength="20" disabled={!draft.serial} placeholder="nessuna" autocapitalize="off" spellcheck="false" /></td>
          <td><select aria-label={`Pulsante per ${c.label}`} value={c.button ?? ''} onchange={(e) => (c.button = e.currentTarget.value || null)}>
            <option value="">Nessuno</option><option value="new">Aggiungi un pulsante</option>
            {#each buttons as b (b.id)}<option value={b.id}>{b.label}</option>{/each}
          </select></td>
          <td>{#if c.action !== 'fermo'}<button type="button" class="mini" title="Togli il comando" aria-label={`Togli ${c.label}`} onclick={() => draft!.commands.splice(i, 1)}>×</button>{/if}</td>
        </tr>
      {/each}
    </tbody>
  </table>
  <div class="row">
    <button type="button" disabled={draft.commands.length >= 20} onclick={add}>+ Un comando tuo</button>
  </div>
  <label class="check"><input type="checkbox" bind:checked={draft.hold} />Con pulsanti e Wi-Fi cammina solo finché tieni premuto</label>
  {#if draft.wifi !== 'off'}<p class="note">Nome e password della rete sono nel file <b>rete.h</b> del programma: cambiali prima di caricarlo sulla scheda vera. Poi apri dal telefono l’indirizzo scritto nel terminale. Chi conosce la password può comandare il robot.</p>{/if}
  {#if problem}<p class="warning">{problem}</p>{/if}
  {#if dirty || !reads}
    <button type="button" class="primary" disabled={busy || !!problem} onclick={() => void apply()}>{busy ? 'Scrivo…' : reads ? 'Applica al programma' : 'Riscrivi il programma con i comandi'}</button>
    {#if dirty}<button type="button" disabled={busy} onclick={() => { draft = saved ? (JSON.parse(JSON.stringify(saved)) as RobotControls) : null; }}>Annulla le modifiche</button>{/if}
  {:else if done}<p class="note">Comandi nel programma. {run.active ? 'Premi Riavvia per provarli.' : 'Premi Avvia, poi usa i tasti sopra la scena.'}</p>{/if}
{/if}
{#if error}<p class="error">{error}</p>{/if}

<style>
  .ways{display:flex;flex-wrap:wrap;gap:14px;align-items:end;margin-bottom:8px}
  .check{display:flex;gap:6px;align-items:center;margin:8px 0}
  .check input{width:auto}
  table{width:100%;border-collapse:collapse;font-size:12px}
  th{text-align:left;font-weight:500;color:#9fb0c0;padding:2px 4px}
  td{padding:2px 4px}
  td input,td select{width:100%;min-width:0;margin:0}
  .word{font-family:ui-monospace,Menlo,monospace}
  .mini{padding:2px 8px}
  .row{margin:8px 0}
  .note{margin:6px 0;padding:6px 10px;border-left:3px solid #5b8fb5;background:#1f2d3b;font-size:12px}
</style>
