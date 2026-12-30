<script lang="ts">
 import {onMount} from 'svelte';
 import {draftKey,draftStamp,decodeDraft,writeDraft,removeDraft,type DraftData,type DraftRecord} from '$lib/workflow/guidedDraft';
 let {projectId,revision,data,disabled=false,autoRestore=false,onRestore,onDirty=()=>{}}:{projectId:string;revision:number;data:DraftData;disabled?:boolean;autoRestore?:boolean;onRestore:(d:DraftData)=>void;onDirty?:(v:boolean)=>void}=$props();
 let record=$state<DraftRecord|null>(null),raw=$state<string|null>(null),available=$state(false),problem=$state(''),message=$state(''),baseline=$state(''),ready=$state(false),corrupt=$state(false);
 let stamp=$derived.by(()=>{try{return draftStamp(data)}catch{return '!invalid'}});let dirty=$derived(ready&&stamp!==baseline);
 $effect(()=>onDirty(dirty));
 function refresh(){problem='';message='';record=null;corrupt=false;try{raw=localStorage.getItem(draftKey(projectId,data.kind));available=true;if(raw!==null){try{record=decodeDraft(raw,projectId,data.kind)}catch(e){corrupt=true;problem=String(e)}}}catch(e){available=false;problem='Salvataggio locale non disponibile. '+String(e)}}
 onMount(()=>{baseline=stamp;ready=true;refresh();if(autoRestore&&record)restore();return()=>onDirty(false)});
 function save(){if(disabled||!available)return;if(raw!==null&&!window.confirm('Sostituire il salvataggio di questa attività?'))return;try{raw=writeDraft(localStorage,projectId,revision,data,raw);record=decodeDraft(raw,projectId,data.kind);corrupt=false;baseline=stamp;problem='';message='Misure salvate su questo dispositivo.'}catch(e){problem='Non salvato. '+String(e);message=''}}
 function restore(){if(disabled||!record)return;if(dirty&&!window.confirm('Sostituire le misure non salvate con quelle archiviate?'))return;try{const actual=localStorage.getItem(draftKey(projectId,data.kind));if(actual!==raw||actual===null)throw Error('Salvataggio cambiato. Premi Aggiorna.');const next=decodeDraft(actual,projectId,data.kind);onRestore(next.data);baseline=draftStamp(next.data);problem='';message='Misure ripristinate. Calcola di nuovo il modello prima di scaricarlo.'}catch(e){problem=String(e)}}
 function discard(){if(disabled||!available||raw===null||!window.confirm('Eliminare le misure salvate? I file già esportati restano intatti.'))return;try{removeDraft(localStorage,projectId,data.kind,raw);refresh();baseline='';message='Salvataggio eliminato.'}catch(e){problem=String(e)}}
</script>
<section aria-label="Salvataggio delle misure"><strong>Riprendi il lavoro</strong><p>Salva le misure anche se non sono complete. Restano in questo browser, per questo progetto e questa attività. Nessun file 3D o approvazione viene salvato qui.</p>
 {#if record}<small>Ultimo salvataggio: {new Date(record.updated).toLocaleString('it-IT')}{record.revision!==revision?' · Il progetto è cambiato di revisione. Ricontrolla componenti e quote.':''}</small>{:else if corrupt}<small>Il salvataggio non è leggibile. Puoi eliminarlo o sostituirlo esplicitamente.</small>{:else}<small>Nessun salvataggio per questa attività.</small>{/if}
 <div class="actions"><button type="button" disabled={disabled||!available||stamp==='!invalid'} onclick={save}>Salva misure</button><button type="button" disabled={disabled||!record} onclick={restore}>Riprendi misure salvate</button><button type="button" disabled={disabled} onclick={refresh}>Aggiorna</button></div>
 {#if raw!==null}<details><summary>Gestisci salvataggio</summary><button type="button" disabled={disabled||!available} onclick={discard}>Elimina salvataggio</button></details>{/if}
 {#if dirty}<p role="status">Misure modificate, non ancora salvate.</p>{/if}{#if problem}<p role="alert">{problem}</p>{/if}{#if message}<p role="status">{message}</p>{/if}
</section>
<style>section{border:1px solid #536978;border-radius:8px;padding:12px;margin:12px 0}.actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}p{margin:5px 0;font-size:.88rem}small{display:block}details{margin-top:8px}</style>
