<script lang="ts">
 import {api} from '$lib/services/api';import type {Evidence} from '$lib/models/project';import PdfPageViewer from './PdfPageViewer.svelte';
 let {evidence}:{evidence:Evidence}=$props();
 let file=$state<File|null>(null),error=$state(''),busy=$state(false);
 async function open(){busy=true;error='';try{if(!evidence.sha256)throw Error('Fonte senza hash: ricarica e verifica il PDF originale.');file=new File([await api.documentFile(evidence.sha256)],evidence.document??'datasheet.pdf',{type:'application/pdf'})}catch(e){error=String(e)}finally{busy=false}}
</script>
<p class="muted">{evidence.document??'Datasheet'} · p. {evidence.page} · {evidence.excerpt}</p>
<button onclick={open} disabled={busy||!evidence.sha256}>Apri fonte archiviata</button>{#if file}<button onclick={()=>file=null}>Chiudi</button><PdfPageViewer {file} regions={[]} focus={{page:evidence.page,box:evidence.box}} expectedHash={evidence.sha256??null}/>{/if}{#if error}<p class="error">{error}</p>{/if}
