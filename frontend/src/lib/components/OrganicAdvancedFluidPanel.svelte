<script lang="ts">
 import {api} from '$lib/services/api';
 import type {OrganicAsset,BendRecipe,ReducerRecipe,OpenChannelRecipe,OpenChannelReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,asset,onSaved}:{projectId:string;asset:OrganicAsset;onSaved:()=>Promise<void>}=$props();
 const bend:BendRecipe={points_mm:[[0,0,0],[30,0,0],[30,30,0]],inner_diameter_mm:4,wall_mm:2,bend_radius_mm:10,separation_mm:2};
 const reducer:ReducerRecipe={first_diameter_mm:8,second_diameter_mm:4,wall_mm:2,transition_mm:12,first_collar_mm:6,second_collar_mm:6};
 const open:OpenChannelRecipe={points_mm:[[-30,-4,-20],[0,-4,-20],[0,30,-20]],inner_diameter_mm:3,wall_mm:2,bend_radius_mm:6,separation_mm:2,voxel_mm:.5,protected_boxes:[]};
 let mode=$state<'bend'|'reducer'|'open'>('bend'),recipe=$state(JSON.stringify(bend,null,2)),busy=$state(false),error=$state(''),blob=$state<Blob|null>(null),report=$state<OpenChannelReport|null>(null),section=$state(false),axis=$state<'x'|'y'|'z'>('z'),offset=$state(-20);
 function reset(){recipe=JSON.stringify(mode==='bend'?bend:mode==='reducer'?reducer:open,null,2);blob=null;report=null;error=''}
 async function run(save=false){if(busy)return;busy=true;blob=null;report=null;error='';const pid=projectId,id=asset.id;try{
  const options=JSON.parse(recipe);if(mode!=='open'){const b=await api.organicAdvancedFluidKit(pid,mode,options);if(pid!==projectId||id!==asset.id)return;const url=URL.createObjectURL(b),a=document.createElement('a');a.href=url;a.download=`fluidic-${mode}.zip`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)}
  else if(save){const r=await api.organicOpenChannel(pid,id,options);if(pid!==projectId||id!==asset.id)return;report=r.report;blob=await api.organicDownload(pid,r.asset.id);await onSaved()}
  else {const b=await api.organicOpenChannelPreview(pid,id,options,section?offset:undefined,axis);if(pid===projectId&&id===asset.id)blob=b}
 }catch(e){error=String(e)}finally{busy=false}}
</script>
<section><h3>Fluidic avanzato — curve, riduttori, condotti passanti</h3>
<p>Tubi CAD con archi tangenti e riduttori coassiali. Il condotto organico è ricostruito su voxel, con due bocche, modello neutro e originale texturizzato conservato. Non è una verifica di tenuta.</p>
<label>Modalità <select bind:value={mode} onchange={reset} disabled={busy}><option value="bend">Tubo curvo CAD</option><option value="reducer">Riduttore CAD</option><option value="open">Condotto passante nella mesh</option></select></label>
{#if mode==='open'}<p>Usare la mesh genitore prima dei canali sigillati. Coordinate locali in mm, estremi fuori dall'inviluppo. Adattare l'esempio al modello selezionato; dichiarare i volumi protetti per vani aperti.</p>{/if}
<label for="advanced-fluid-recipe">Ricetta parametrica JSON</label><textarea id="advanced-fluid-recipe" rows="16" bind:value={recipe} disabled={busy}></textarea>
{#if mode==='open'}<label><input type="checkbox" bind:checked={section} disabled={busy}/> Sezione anteprima</label>{#if section}<label>Asse <select bind:value={axis}><option value="x">X</option><option value="y">Y</option><option value="z">Z</option></select>Quota mm <input type="number" step="any" bind:value={offset}/></label>{/if}<button disabled={busy} onclick={()=>run()}>Anteprima</button><button disabled={busy} onclick={()=>run(true)}>Genera e archivia</button>{:else}<button disabled={busy} onclick={()=>run()}>Esporta STEP/STL e rapporto ZIP</button>{/if}<button disabled={busy} onclick={reset}>Ripristina esempio</button>
{#if busy}<p>Calcolo locale…</p>{/if}{#if error}<p role="alert">{error}</p>{/if}{#if report}<p>{report.ports.length} bocche · {report.bends} curve · {report.removed_voxel_mm3.toFixed(2)} mm³ rimossi (voxel) · {report.enclosed_void_voxels_preserved} voxel di vuoti chiusi preservati.</p><p>{report.note}</p>{/if}{#if blob}{#key blob}<OrganicViewport {blob}/>{/key}{/if}</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}label{display:flex;gap:8px;align-items:center;margin:8px 0}textarea{width:100%;font-family:monospace;box-sizing:border-box}button{margin:4px}</style>
