<script lang="ts">
 import type {Project} from '$lib/models/project';
 import type {OrganicAsset} from '$lib/models/organic';
 import {placeAsset} from '$lib/services/organicScene';
 import {placements} from '$lib/editor/organicPlacements';
 let {project,asset,onUpdate}:{project:Project;asset:OrganicAsset;onUpdate?:(p:Project)=>void}=$props();
 let busy=$state(false),error=$state(''),done=$state('');
 const inScene=$derived(placements(project).filter(p=>p.asset_id===asset.id).length);
 async function add(){if(!onUpdate||busy)return;busy=true;error='';try{onUpdate(await placeAsset(project,asset.id));done='Aggiunto alla scena 3D: spostalo e ruotalo in Studio3D.'}catch(e){error=e instanceof Error?e.message:String(e)}finally{busy=false}}
</script>
<div class="actions">
 {#if onUpdate}<button disabled={busy} onclick={add}>Aggiungi alla scena 3D{inScene?` (già ${inScene})`:''}</button>{/if}
 <small>Per scavare (elettronica, tubi, viti) usa qui sotto <b>Guscio</b>, <b>Vani per componenti</b>, <b>Canali</b> e <b>Porte</b>: ogni passaggio salva una nuova versione e l'originale resta intatto.</small>
 {#if done}<small class="ok">{done}</small>{/if}
 {#if error}<small role="alert" class="error">{error}</small>{/if}
</div>
<style>.actions{display:flex;flex-direction:column;gap:6px;margin:10px 0;padding:8px 10px;border-left:3px solid #39c}.actions button{align-self:flex-start}.ok{color:#3a7}.error{color:#d55}</style>
