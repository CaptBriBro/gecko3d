<script lang="ts">
 import Viewport from './Viewport.svelte';
 import type {AssistantProposal,AssistantPreview} from '$lib/models/assistant';
 let {proposal,preview,busy,acknowledged,onAcknowledge,onPreview,onApply,onDiscard}:{proposal:AssistantProposal;preview:AssistantPreview|null;busy:boolean;acknowledged:boolean;onAcknowledge:(value:boolean)=>void;onPreview:()=>void;onApply:()=>void;onDiscard:()=>void}=$props();
 let view=$state<'electronics'|'cad'|'combined'>('combined');
 let meshes=$derived(preview?(view==='electronics'?preview.assembly.meshes:view==='cad'?preview.cad.meshes:[...preview.assembly.meshes,...preview.cad.meshes.filter(m=>!preview?.assembly.meshes.some(a=>a.id===m.id))]):[]);
</script>
<div class="proposal"><div class="row"><b>Proposta · {proposal.model}</b><button disabled={busy} onclick={onDiscard}>Scarta</button></div>
 <p>{proposal.draft.message}</p>{#each proposal.draft.questions as question}<p class="warning">Domanda: {question}</p>{/each}
 {#if proposal.draft.operations.length}<details open><summary>{proposal.draft.operations.length} operazioni proposte (JSON)</summary><pre>{JSON.stringify(proposal.draft.operations,null,2)}</pre></details><button class="primary" disabled={busy} onclick={onPreview}>Calcola anteprima e verifica</button>{:else}<p class="muted">Risposta informativa, nessuna modifica richiesta.</p>{/if}
 {#if preview}<div class="row"><button class:chosen={view==='electronics'} onclick={()=>view='electronics'}>Elettronica</button><button class:chosen={view==='cad'} onclick={()=>view='cad'}>CAD</button><button class:chosen={view==='combined'} onclick={()=>view='combined'}>Insieme</button></div><div class="preview"><Viewport {meshes}/></div>
 <h3>Modifiche effettive</h3><ul>{#each preview.changes as change}<li>{change}</li>{/each}</ul>
 {#each preview.blockers as b}<p class="error">Bloccante: {b}</p>{/each}{#each preview.warnings as w}<p class="warning">{w}</p>{/each}
 {#each preview.assembly.collisions??[] as collision}{#if collision.status!=='clear'}<p class="warning">{collision.message}</p>{/if}{/each}
 <label class="check"><input type="checkbox" checked={acknowledged} disabled={busy||!!preview.blockers.length} onchange={e=>onAcknowledge(e.currentTarget.checked)}/> Ho verificato la proposta, le connessioni e gli avvisi.</label>
 <button class="primary" disabled={busy||!acknowledged||!!preview.blockers.length||!preview.changes.length} onclick={onApply}>Applica modifiche al progetto</button>
 <p class="muted">Applicare non significa salvare su disco: usa Salva progetto per rendere persistenti anche cronologia e annullamento.</p>
 {:else}{#each proposal.draft.warnings as w}<p class="warning">{w}</p>{/each}{/if}</div>
<style>.proposal>.row:first-child{justify-content:space-between}.proposal p{white-space:pre-wrap;overflow-wrap:anywhere}.preview{height:365px}.chosen{border-color:#69c7b2;background:#29463f}details{margin:10px 0}summary{cursor:pointer;color:#aec4d5}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:230px;overflow:auto;background:#18222c;padding:10px;border-radius:6px;font-size:11px}li{margin:5px 0;overflow-wrap:anywhere}</style>
