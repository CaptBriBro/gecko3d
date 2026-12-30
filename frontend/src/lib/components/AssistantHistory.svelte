<script lang="ts">
 import type {AssistantHistoryEntry} from '$lib/models/assistant';
 let {entries,busy,onUndo}:{entries:AssistantHistoryEntry[];busy:boolean;onUndo:()=>void}=$props();
</script>
<div class="row"><b>Cronologia approvata · {entries.length}/8</b><button disabled={busy||!entries.length} onclick={onUndo}>Annulla ultima modifica AI</button></div>
<p class="muted">La cronologia è salvata nel progetto. L'annullamento è consentito soltanto se non rischia di cancellare successive modifiche manuali.</p>
{#each [...entries].reverse() as entry (entry.id)}<details><summary>{entry.instruction}</summary><small>{new Date(entry.timestamp).toLocaleString()} · {entry.model}</small><p>{entry.message}</p><ul>{#each entry.changes as change}<li>{change}</li>{/each}</ul></details>{:else}<p class="muted">Nessuna modifica AI approvata.</p>{/each}
<style>details{padding:10px;border:1px solid #3b4b5a;margin:5px 0;border-radius:6px;background:#1b2530;overflow-wrap:anywhere}summary{cursor:pointer;font-size:12px}p,li{white-space:pre-wrap;line-height:1.5}.row{justify-content:space-between}</style>
