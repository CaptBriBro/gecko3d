<script lang="ts">
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import type { HttpAnswer } from '$lib/models/firmware';
  let path = $state('/');
  let method = $state('GET');
  let body = $state('');
  // a key can be secret: it lives only while this panel is open
  let headerName = $state('');
  let headerValue = $state('');
  let answer = $state<HttpAnswer | null>(null);
  let error = $state('');
  let busy = $state(false);
  async function ask(e: Event) {
    e.preventDefault();
    const id = run.sessionId;
    if (!id) return;
    busy = true;
    error = '';
    try { answer = await api.firmwareHttp(id, { method, path: path.startsWith('/') ? path : '/' + path, body: method === 'GET' ? '' : body, headers: headerName.trim() ? { [headerName.trim()]: headerValue } : {} }); }
    catch (x) { error = x instanceof Error ? x.message : String(x); }
    finally { busy = false; }
  }
</script>

<p class="muted">Il programma ha un server web: apri qui le sue pagine. La rete è simulata: nessun altro può collegarsi.</p>
<form class="row" onsubmit={ask}>
  <select aria-label="Tipo di richiesta" bind:value={method}><option value="GET">Apri</option><option value="POST">Invia (POST)</option></select>
  <input aria-label="Indirizzo della pagina" bind:value={path} maxlength="2000" />
  <button type="submit" disabled={!run.active || busy}>{busy ? 'Attendi…' : 'Vai'}</button>
</form>
{#if method === 'POST'}<label>Dati da inviare<textarea rows="2" bind:value={body}></textarea></label>{/if}
<details>
  <summary>Il programma chiede una chiave?</summary>
  <p class="muted">Scrivi il nome dell’intestazione letta dal programma con <code>server.header(…)</code> e il suo valore. Non vengono salvati.</p>
  <div class="row">
    <input aria-label="Nome dell’intestazione" placeholder="Nome, es. X-API-Key" bind:value={headerName} maxlength="60" autocomplete="off" />
    <input aria-label="Valore dell’intestazione" placeholder="Valore" type="password" bind:value={headerValue} maxlength="500" autocomplete="off" />
  </div>
</details>
{#if error}<p class="error">{error}</p>{/if}
{#if answer}
  <small>Risposta {answer.status}</small>
  {#if /html/i.test(answer.content_type)}<iframe title="Pagina del programma" sandbox="" srcdoc={answer.body}></iframe>
  {:else}<pre>{answer.body}</pre>{/if}
{/if}

<style>
  .row input{flex:1}
  .row select{flex:none}
  iframe{width:100%;height:280px;background:#fff;border:1px solid #3c4a5a;border-radius:6px;margin-top:6px}
  pre{max-height:240px;overflow:auto;background:#10161d;padding:10px;border-radius:6px;white-space:pre-wrap;overflow-wrap:anywhere}
</style>
