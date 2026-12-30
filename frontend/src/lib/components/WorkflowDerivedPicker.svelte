<script lang="ts">
 import OrganicViewport from './OrganicViewport.svelte';
 import type {OrganicPick} from '$lib/models/organic';
 import type {SurfaceSource} from '$lib/models/unified';
 let {load,scale,disabled=false,onPick}:{load:()=>Promise<Blob>;scale:number;disabled?:boolean;onPick:(p:OrganicPick,s:SurfaceSource)=>void}=$props();
 let blob=$state<Blob|null>(null),source=$state<SurfaceSource|null>(null),busy=$state(false),error=$state('');
 async function open(){if(disabled||busy)return;busy=true;blob=null;source=null;error='';try{const data=await load();const hash=await crypto.subtle.digest('SHA-256',await data.arrayBuffer());if(disabled)return;source={sha256:Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join(''),mm_per_unit:scale};blob=data}catch(e){error=String(e)}finally{busy=false}}
</script>
<section><strong>Scegli la superficie da lavorare</strong><p>Apri il risultato della lavorazione precedente, poi usa «Seleziona superficie». Il punto selezionato rimane associato a quella geometria.</p>
<button disabled={busy||disabled} onclick={open}>{busy?'Ricalcolo…':'Apri il modello precedente'}</button>
{#if blob&&source&&!disabled}{#key blob}<OrganicViewport {blob} onPick={p=>{if(source&&!disabled)onPick(p,source)}}/>{/key}{/if}
{#if error}<p role="alert">{error}. Controlla e approva prima la lavorazione precedente.</p>{/if}
</section>
<style>section{border:1px solid #71849866;padding:10px;border-radius:8px;margin:10px 0}p{font-size:.85rem}section :global(.organic-viewport){height:280px}</style>
