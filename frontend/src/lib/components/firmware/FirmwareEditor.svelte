<script lang="ts">
  import { onDestroy } from 'svelte';
  import CppEditor from './CppEditor.svelte';
  import { download } from '$lib/services/api';
  import { MAX_FILE_CHARS, cleanFileName, fileNameProblem, lineMarks, putFile } from '$lib/editor/firmwarePlan';
  import type { Diagnostic, SourceFile } from '$lib/models/firmware';

  let { files, diagnostics, onFiles, onRun }: {
    files: SourceFile[];
    diagnostics: Diagnostic[];
    onFiles: (files: SourceFile[]) => void;
    onRun: () => void;
  } = $props();

  let current = $state('');
  let draft = $state<{ name: string; content: string } | null>(null);
  let timer: ReturnType<typeof setTimeout> | null = null;
  let input: HTMLInputElement | undefined = $state();
  let problem = $state('');
  let naming = $state<{ old: string | null; name: string } | null>(null);
  let removing = $state(false);
  let goto = $state<{ line: number; nonce: number } | null>(null);

  let file = $derived(files.find((f) => f.name === current) ?? files[0]);
  let content = $derived(draft && draft.name === file?.name ? draft.content : file?.content ?? '');
  let marks = $derived(lineMarks(diagnostics, file?.name ?? ''));
  let problems = $derived(diagnostics.filter((d) => d.severity !== 'note'));

  // typing is kept here and saved in the project after a short rest: one undo step per pause, not per key
  function type(next: string) {
    if (!file) return;
    if (next.length > MAX_FILE_CHARS) { problem = 'Il file è troppo lungo (al massimo 200.000 caratteri).'; return; }
    problem = '';
    draft = { name: file.name, content: next };
    if (timer) clearTimeout(timer);
    timer = setTimeout(flush, 700);
  }
  /** Saves what has just been typed. */
  export function flush(): SourceFile[] {
    if (timer) clearTimeout(timer);
    timer = null;
    const d = draft;
    if (!d) return files;
    draft = null;
    const next = files.map((f) => (f.name === d.name ? { ...f, content: d.content } : f));
    if (files.some((f) => f.name === d.name && f.content !== d.content)) { onFiles(next); return next; }
    return files;
  }
  onDestroy(() => { flush(); });

  function open(name: string) { flush(); current = name; removing = false; naming = null; }
  async function load(e: Event) {
    const el = e.currentTarget as HTMLInputElement;
    const picked = [...(el.files ?? [])];
    el.value = '';
    let next = flush();
    problem = '';
    try {
      const sketches = picked.filter((f) => /\.ino$/i.test(f.name));
      // a new sketch takes the place of the old one: two of them would define setup() twice
      if (sketches.length) {
        if (next.some((f) => f.name.endsWith('.ino') && f.content.trim()) && !confirm('Il programma aperto verrà sostituito dal file scelto. Continuo?')) return;
        next = next.filter((f) => !f.name.endsWith('.ino'));
      }
      for (const f of picked) {
        if (f.size > MAX_FILE_CHARS) throw Error(`«${f.name}» è troppo grande.`);
        next = putFile(next, cleanFileName(f.name), await f.text());
      }
      if (picked.length) { onFiles(next); current = cleanFileName((sketches[0] ?? picked[0]).name); }
    } catch (x) { problem = x instanceof Error ? x.message : String(x); }
  }
  function save() { if (file) download(new Blob([content], { type: 'text/plain' }), file.name); }
  function rename() {
    if (!naming) return;
    const name = naming.name.trim();
    problem = fileNameProblem(name, files, naming.old ?? '');
    if (problem) return;
    const base = flush();
    onFiles(naming.old ? base.map((f) => (f.name === naming!.old ? { ...f, name } : f)) : putFile(base, name, ''));
    current = name;
    naming = null;
  }
  function remove() {
    if (!file) return;
    draft = null;
    onFiles(files.filter((f) => f.name !== file.name));
    current = '';
    removing = false;
  }
  function show(d: Diagnostic) {
    if (files.some((f) => f.name === d.file)) open(d.file);
    if (d.line) goto = { line: d.line, nonce: (goto?.nonce ?? 0) + 1 };
  }
</script>

<div class="tabs" role="tablist" aria-label="File del programma">
  {#each files as f (f.name)}
    <button type="button" role="tab" aria-selected={f.name === file?.name} class:active={f.name === file?.name} onclick={() => open(f.name)}>{f.name}</button>
  {/each}
  <button type="button" title="Aggiungi un file" aria-label="Aggiungi un file" onclick={() => (naming = { old: null, name: 'altro.h' })}>+</button>
  <span class="gap"></span>
  <button type="button" onclick={() => input?.click()}>Carica file .ino</button>
  <button type="button" disabled={!file} onclick={save}>Salva come file</button>
  <input bind:this={input} type="file" accept=".ino,.h,.hpp,.cpp,.c" multiple hidden onchange={(e) => void load(e)} />
</div>

{#if naming}
  <form class="row" onsubmit={(e) => { e.preventDefault(); rename(); }}>
    <input aria-label="Nome del file" bind:value={naming.name} />
    <button type="submit" class="primary">{naming.old ? 'Rinomina' : 'Crea il file'}</button>
    <button type="button" onclick={() => { naming = null; problem = ''; }}>Annulla</button>
  </form>
{/if}
{#if problem}<p class="error">{problem}</p>{/if}

{#if file}
  {#key file.name}
    <CppEditor value={content} {marks} onChange={type} onRun={() => { flush(); onRun(); }} {goto} />
  {/key}
  <div class="row foot">
    <small>Cmd/Ctrl + Invio avvia il programma</small>
    <span class="gap"></span>
    <button type="button" class="mini" onclick={() => (naming = { old: file!.name, name: file!.name })}>Rinomina</button>
    {#if removing}
      <span>Togliere «{file.name}»?</span>
      <button type="button" class="mini" onclick={remove}>Sì, togli</button>
      <button type="button" class="mini" onclick={() => (removing = false)}>No</button>
    {:else}
      <button type="button" class="mini" onclick={() => (removing = true)}>Togli file</button>
    {/if}
  </div>
{/if}

{#if problems.length}
  <ul class="problems" aria-label="Errori nel programma">
    {#each problems.slice(0, 12) as d, i (i)}
      <li class={d.severity}>
        <button type="button" onclick={() => show(d)}><b>{d.file && d.line ? `${d.file}, riga ${d.line}` : d.severity === 'error' ? 'Errore' : 'Avviso'}</b> {d.message}</button>
      </li>
    {/each}
    {#if problems.length > 12}<li><small>…e altri {problems.length - 12}. Correggi i primi: spesso gli altri spariscono.</small></li>{/if}
  </ul>
{/if}

<style>
  .tabs{display:flex;gap:4px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
  .tabs button{padding:5px 10px;font-size:12px}
  .tabs button.active{background:#2c665c;border-color:#69c7b2}
  .gap{flex:1}
  .foot{margin:6px 0 0}
  .mini{padding:3px 8px;font-size:11px}
  .problems{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:4px}
  .problems li{border-left:3px solid #cfa06a}
  .problems li.error{border-color:#dc817b;padding:0;background:none}
  .problems li.warning{padding:0;background:none}
  .problems button{width:100%;text-align:left;font-size:12px;background:#22303d;border:0;border-radius:0 5px 5px 0;white-space:pre-wrap;overflow-wrap:anywhere}
</style>
