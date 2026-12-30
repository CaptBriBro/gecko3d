<script lang="ts">
 import {api} from '$lib/services/api';import type {OrganicAsset,RigRecipe,RigInspection,RigPart} from '$lib/models/organic';import OrganicViewport from './OrganicViewport.svelte';import OrganicHingePanel from './OrganicHingePanel.svelte';
 let {projectId,asset,onSaved}:{projectId:string;asset:OrganicAsset;onSaved:()=>void|Promise<void>}=$props();
 let provider=$state<'local'|'tripo'>('local'),recipe=$state<RigRecipe|null>(null),parts=$state<RigPart[]>([]),inspection=$state<RigInspection|null>(null),sourceId=$state(''),preview=$state<Blob|null>(null),busy=$state(false),error=$state(''),saved=$state(''),json=$state('');
 async function run(action:'suggest'|'inspect'|'preview'|'save'){
  if(busy)return;busy=true;error='';saved='';const pid=projectId,id=asset.id;
  try{if(action==='suggest'){const r=await api.organicRigSuggest(pid,id);if(projectId!==pid||asset.id!==id)return;recipe=r.recipe;parts=r.parts;sourceId=id;preview=null;json=JSON.stringify(recipe,null,2)}
  else if(action==='inspect'){const r=await api.organicRigInspect(pid,id);if(projectId!==pid||asset.id!==id)return;inspection=r;if(asset.source==='local'&&asset.stage==='rig'&&asset.parent_id&&r.recipe){const original=await api.organicRigSuggest(pid,asset.parent_id);if(projectId!==pid||asset.id!==id)return;if(original.recipe.source_sha256!==r.recipe.source_sha256)throw Error('Ricetta non corrispondente al genitore');recipe=r.recipe;parts=original.parts;sourceId=asset.parent_id;json=JSON.stringify(recipe,null,2)}}
  else {if(!recipe||!sourceId)return;const snapshot=JSON.parse(JSON.stringify(recipe)) as RigRecipe;if(action==='preview'){const blob=await api.organicRigPreview(pid,sourceId,snapshot);if(projectId===pid&&asset.id===id)preview=blob}else{const r=await api.organicRigSave(pid,sourceId,snapshot);if(projectId===pid&&asset.id===id){saved=r.asset.name;await onSaved()}}}
  }catch(e){error=String(e)}finally{busy=false}}
 function useJson(){try{const next=JSON.parse(json) as RigRecipe;if(!recipe||next.source_sha256!==recipe.source_sha256||!Array.isArray(next.joints)||next.joints.length!==parts.length||new Set(next.joints.map(j=>j.node)).size!==parts.length||next.joints.some(j=>!parts.some(p=>p.node===j.node)||!Number.isFinite(j.minimum)||!Number.isFinite(j.maximum)||!Number.isFinite(j.angle)))throw Error('Ricetta non compatibile con la sorgente');recipe=next;error='';preview=null}catch(e){error=String(e)}}
 function name(id:number){return parts.find(p=>p.node===id)?.name??String(id)}
</script>
<h3>Scheletro e articolazioni virtuali</h3>
<label>Motore <select bind:value={provider}><option value="local">Locale · parti rigide</option><option value="tripo">Tripo MCP · rigging remoto</option></select></label>
{#if provider==='tripo'}<p>Usare il client MCP autorizzato: schema tripo_rig_model, call, poll ed esportazione GLB. Importare il risultato come stadio rig con genitore originale. Nessun invio o consumo crediti automatico.</p><button disabled={busy} onclick={()=>run('inspect')}>Ispeziona scheletro importato</button>
{:else}<p>Proposta MST geometrica da parti già segmentate; i pivot sono in unità di scena GLB, non mm. Nessuna inferenza anatomica o verifica collisioni.</p><button disabled={busy} onclick={()=>run('suggest')}>Proponi gerarchia locale</button><button disabled={busy} onclick={()=>run('inspect')}>Ispeziona / riapri rig locale</button>{/if}
{#if inspection}<p>{inspection.bones.length} nodi scheletro · {inspection.skins} skin · {inspection.animations} animazioni.</p>{/if}
{#if recipe&&provider==='local'}
 <fieldset disabled={busy}><legend>Articolazioni · posa</legend>
 {#each recipe.joints as j (j.node)}<div><strong>{name(j.node)}</strong> · genitore {j.parent===null?'radice':name(j.parent)}<label> Angolo (°) <input type="range" min={j.minimum} max={j.maximum} step="1" bind:value={j.angle} onchange={()=>{preview=null;json=JSON.stringify(recipe,null,2)}}/> {j.angle}°</label></div>{/each}
 <button onclick={()=>{if(recipe){for(const j of recipe.joints)j.angle=0;json=JSON.stringify(recipe,null,2);preview=null}}}>Posa zero</button>
 <details><summary>Modifica gerarchia, pivot, asse e limiti (JSON)</summary><button onclick={()=>{json=JSON.stringify(recipe,null,2)}}>Ricarica ricetta</button><textarea rows="12" bind:value={json}></textarea><button onclick={useJson}>Usa JSON</button></details>
 </fieldset>
 <button disabled={busy} onclick={()=>run('preview')}>Calcola anteprima senza archiviare</button><button disabled={busy} onclick={()=>run('save')}>Archivia posa come GLB</button>
 {#if sourceId}<OrganicHingePanel {projectId} {sourceId} {recipe}/>{/if}
 {#if preview}{#key preview}<OrganicViewport blob={preview}/>{/key}{/if}
{/if}
{#if saved}<p>Archiviato: {saved}</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
<style>fieldset{margin:8px 0;display:grid;gap:8px}textarea{width:100%;font-family:monospace}button{margin:4px}</style>
