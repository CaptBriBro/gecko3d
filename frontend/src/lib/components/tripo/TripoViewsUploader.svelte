<script lang="ts">
 import type {TripoView} from '$lib/models/tripo';
 import {VIEW_ORDER,VIEW_LABELS} from '$lib/editor/tripoViews';
 let {views=$bindable({}),disabled=false}:{views?:Partial<Record<TripoView,File>>;disabled?:boolean}=$props();
 let urls=$state<Partial<Record<TripoView,string>>>({});
 $effect(()=>{const next:Partial<Record<TripoView,string>>={};for(const v of VIEW_ORDER){const f=views[v];if(f)next[v]=URL.createObjectURL(f)}urls=next;return()=>{for(const u of Object.values(next))if(u)URL.revokeObjectURL(u)}});
 function set(v:TripoView,f:File|undefined|null){views={...views,[v]:f??undefined}}
 function pick(v:TripoView,e:Event){set(v,(e.currentTarget as HTMLInputElement).files?.[0]);(e.currentTarget as HTMLInputElement).value=''}
 function drop(v:TripoView,e:DragEvent){e.preventDefault();if(!disabled)set(v,e.dataTransfer?.files?.[0])}
</script>
<p class="hint">Basta la foto <b>frontale</b>; aggiungendo sinistra, retro e destra la forma nascosta viene ricostruita meglio. Sfondo neutro, oggetto intero e ben illuminato.</p>
<div class="grid">
 {#each VIEW_ORDER as v (v)}
  <label class="slot" class:filled={!!views[v]} ondragover={(e)=>e.preventDefault()} ondrop={(e)=>drop(v,e)}>
   <span>{VIEW_LABELS[v]}{v==='front'?' *':''}</span>
   {#if urls[v]}<img src={urls[v]} alt={'Vista '+VIEW_LABELS[v]}/>{:else}<em>Trascina o scegli una foto</em>{/if}
   <input type="file" accept="image/png,image/jpeg,image/webp" {disabled} onchange={(e)=>pick(v,e)}/>
   {#if views[v]}<button type="button" {disabled} onclick={(e)=>{e.preventDefault();set(v,null)}}>Rimuovi</button>{/if}
  </label>
 {/each}
</div>
<style>.hint{margin:6px 0}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}.slot{display:flex;flex-direction:column;gap:6px;align-items:center;border:1px dashed #8888;border-radius:8px;padding:8px;cursor:pointer;min-height:150px;justify-content:center;text-align:center}.slot.filled{border-style:solid}.slot img{max-width:100%;max-height:110px;object-fit:contain;border-radius:4px}.slot input{max-width:100%;font-size:.8em}em{opacity:.7;font-size:.9em}</style>
