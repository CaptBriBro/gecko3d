<script lang="ts">
  import { tick } from 'svelte';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  let box: HTMLPreElement | undefined = $state();
  let line = $state('');
  let follow = true;
  $effect(() => { run.serial; if (follow) void tick().then(() => { if (box) box.scrollTop = box.scrollHeight; }); });
  function send(e: Event) { e.preventDefault(); run.send(line + '\n'); line = ''; }
</script>

<pre bind:this={box} class="serial" aria-label="Messaggi del programma" onscroll={() => { if (box) follow = box.scrollHeight - box.scrollTop - box.clientHeight < 30; }}>{run.serial || 'Qui compaiono i messaggi scritti con Serial.println(…).'}</pre>
<form class="row" onsubmit={send}>
  <input aria-label="Testo da inviare al programma" placeholder="Scrivi al programma…" bind:value={line} maxlength="1000" disabled={!run.active} />
  <button type="submit" disabled={!run.active}>Invia</button>
  <button type="button" onclick={() => run.clearSerial()}>Pulisci</button>
</form>

<style>
  .serial{height:190px;overflow:auto;margin:0;padding:10px;background:#10161d;border:1px solid #303d4e;border-radius:6px;font:12px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
  input{flex:1}
</style>
