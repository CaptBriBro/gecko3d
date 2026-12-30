<script lang="ts">
 import {api} from '$lib/services/api';
 import type {TripoTask} from '$lib/models/tripo';
 import {taskLabel} from '$lib/editor/tripoViews';
 import TripoThumb from './TripoThumb.svelte';
 let {projectId,busy=false,refreshKey=0,onImport,onTexture}:{projectId:string;busy?:boolean;refreshKey?:number;onImport:(t:TripoTask)=>void;onTexture:(t:TripoTask)=>void}=$props();
 let items=$state<TripoTask[]>([]),next=$state<string|number|null>(null),loading=$state(false),error=$state('');
 async function load(more=false){if(loading)return;loading=true;try{const page=await api.tripoLibrary(projectId,more&&next!=null?String(next):null);items=more?[...items,...page.voci]:page.voci;next=page.prossimo;error=''}catch(e){error=String(e)}finally{loading=false}}
 $effect(()=>{projectId;refreshKey;void load()});
</script>
<div class="bar"><strong>I miei modelli su Tripo</strong><button disabled={loading} onclick={()=>load()}>Aggiorna</button></div>
{#if error}<p role="alert" class="error">{error}</p>{/if}
{#if !items.length&&!loading&&!error}<p>Nessun modello trovato sul tuo account.</p>{/if}
<div class="grid">
 {#each items as t (t.id)}
  <article>
   {#if t.ha_anteprima&&t.id}<TripoThumb ref={t.id} alt={t.nome}/>{:else}<div class="ph"></div>{/if}
   <b title={t.nome}>{t.nome}</b>
   <small>{taskLabel(t)}{t.importato?' · già nel progetto':''}</small>
   <button disabled={busy||!t.pronto} onclick={()=>onImport(t)}>{t.importato?'Importa di nuovo':'Importa nel progetto'}</button>
   <button class="link" disabled={busy||!t.pronto} onclick={()=>onTexture(t)}>Rifai texture…</button>
  </article>
 {/each}
</div>
{#if next!=null}<button disabled={loading} onclick={()=>load(true)}>Mostra altri</button>{/if}
{#if loading}<p>Caricamento…</p>{/if}
<style>.bar{display:flex;gap:10px;align-items:center;margin:8px 0}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}article{border:1px solid #8886;border-radius:8px;padding:8px;display:flex;flex-direction:column;gap:4px}b{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ph{aspect-ratio:1;background:#8882;border-radius:6px}.link{background:none;border:none;text-decoration:underline;cursor:pointer;color:inherit;padding:0;text-align:left}.error{color:#d55}</style>
