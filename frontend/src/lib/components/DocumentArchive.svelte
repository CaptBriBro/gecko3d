<script lang="ts">
 import {onMount} from 'svelte';import {api} from '$lib/services/api';import type {DatasheetAsset} from '$lib/models/builder';import PdfPageViewer from './PdfPageViewer.svelte';
 let {ids=[],onChange,onUse}:{ids?:string[];onChange?:(ids:string[])=>void;onUse?:(f:File)=>void}=$props();
 let docs=$state<DatasheetAsset[]>([]),error=$state(''),busy=$state(false),opened=$state<File|null>(null),hash=$state('');
 async function refresh(){try{docs=await api.documents()}catch(e){error=String(e)}}
 onMount(()=>{void refresh()});
 async function upload(e:Event){const input=e.currentTarget as HTMLInputElement;const file=input.files?.[0];input.value='';if(!file)return;busy=true;error='';try{const d=await api.archivePdf(file);await refresh();if(onChange&&!ids.includes(d.sha256))onChange([...ids,d.sha256])}catch(e){error=String(e)}finally{busy=false}}
 async function open(d:DatasheetAsset,use=false){busy=true;error='';try{const f=new File([await api.documentFile(d.sha256)],d.filename,{type:'application/pdf'});if(use&&onUse)onUse(f);else{hash=d.sha256;opened=f}}catch(e){error=String(e)}finally{busy=false}}
</script>
<h3>Archivio datasheet</h3><label>Salva PDF in locale<input type="file" accept=".pdf,application/pdf" onchange={upload} disabled={busy}/></label>
{#each docs as d (d.sha256)}<div class="pin-editor"><b>{d.filename}</b><p class="muted">{d.pages} pagine · {(d.size/1024).toFixed(0)} KB · {d.sha256.slice(0,12)}…</p><div class="row"><button disabled={busy} onclick={()=>open(d)}>Apri PDF</button>{#if onUse}<button disabled={busy} onclick={()=>open(d,true)}>Usa nell’analisi</button>{/if}{#if onChange}<button onclick={()=>onChange?.(ids.includes(d.sha256)?ids.filter(x=>x!==d.sha256):[...ids,d.sha256])}>{ids.includes(d.sha256)?'Scollega':'Associa'}</button>{/if}</div></div>{:else}<p class="muted">Nessun PDF archiviato.</p>{/each}
{#each ids.filter(id=>!docs.some(d=>d.sha256===id)) as id}<p class="warning">Fonte {id.slice(0,12)}… non presente in archivio. Carica il PDF originale per riassociarla.</p>{/each}
{#if opened}<button onclick={()=>opened=null}>Chiudi PDF</button><PdfPageViewer file={opened} regions={[]} expectedHash={hash}/>{/if}{#if error}<p class="error">{error}</p>{/if}
