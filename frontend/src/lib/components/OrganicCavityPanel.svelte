<script lang="ts">
 import {api} from '$lib/services/api';
 import type {OrganicAsset,CavityOptions,CavityReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,asset,onSaved}:{projectId:string;asset:OrganicAsset;onSaved:()=>Promise<void>}=$props();
 const example:CavityOptions={wall_mm:2,partition_mm:2,cavities:[{id:'pcb',name:'PCB',kind:'box',center_mm:[0,0,-7],size_mm:[12,15,5],clearance_mm:.5,angle_deg:0,support_height_mm:3,posts:[{xy_mm:[-3,-5],diameter_mm:3,pilot_mm:1.2,pilot_depth_mm:2},{xy_mm:[3,5],diameter_mm:3}]},{id:'sensor',name:'Sensore',kind:'cylinder',center_mm:[0,0,3],size_mm:[6,6,6],clearance_mm:.5}]};
 let recipe=$state(JSON.stringify(example,null,2)),section=$state(true),sectionZ=$state(2.3),sectionAxis=$state<'x'|'y'|'z'>('y'),busy=$state(false),error=$state(''),blob=$state<Blob|null>(null),report=$state<CavityReport|null>(null),saved=$state('');
 async function run(save:boolean){if(busy)return;busy=true;error='';blob=null;report=null;saved='';const pid=projectId,id=asset.id;try{const opt=JSON.parse(recipe) as CavityOptions;if(save){const r=await api.organicCavity(pid,id,opt);if(pid!==projectId||id!==asset.id)return;report=r.report;saved=r.asset.id;blob=await api.organicDownload(pid,r.asset.id);await onSaved()}else{if(section&&!Number.isFinite(sectionZ))throw new Error('Quota non valida');const b=await api.organicCavityPreview(pid,id,opt,section?sectionZ:undefined,sectionAxis);if(pid===projectId&&id===asset.id)blob=b}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section>
 <h3>Camere interne e sedi componenti (locale)</h3>
 <p>Vani CAD sigillati, separati da materiale pieno. Coordinate locali della mesh in millimetri; verifica la scala ({asset.mm_per_unit} mm/unità). La ricetta esempio va adattata alla forma selezionata. Il modello originale e la texture esterna non vengono modificati.</p>
 <label for="cavity-recipe">Ricetta JSON: ingombri nominali, gioco, rotazione Z, distanziali e fori pilota</label>
 <textarea id="cavity-recipe" rows="18" bind:value={recipe} disabled={busy}></textarea>
 <label><input type="checkbox" bind:checked={section}/> Anteprima in sezione (solo visualizzazione)</label>
 {#if section}<label>Asse <select bind:value={sectionAxis}><option value="x">X</option><option value="y">Y</option><option value="z">Z</option></select> Quota locale (mm) <input type="number" step="any" bind:value={sectionZ}/></label>{/if}
 <button disabled={busy} onclick={()=>run(false)}>Calcola anteprima</button><button disabled={busy} onclick={()=>run(true)}>Genera e archivia vani</button><button disabled={busy} onclick={()=>{recipe=JSON.stringify(example,null,2);blob=null;report=null;saved='';error=''}}>Ripristina esempio</button>
 {#if busy}<p>Calcolo locale…</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
 {#if report}<p>{report.cavities.length} vani · {report.removed_mm3.toFixed(1)} mm³ rimossi · {report.material_volume_mm3.toFixed(1)} mm³ residui.</p>{#each report.cavities as c (c.id)}<p>{c.name}: {c.removed_mm3.toFixed(1)} mm³ · {c.posts} distanziali · {c.pilot_holes} fori pilota.</p>{/each}<p>{report.note}</p><small>Asset {saved}; selezionalo e usa il taglio planare per rendere accessibili i vani.</small>{/if}
 {#if blob}{#key blob}<OrganicViewport {blob}/>{/key}{/if}
 <small>Il controllo conservativo può rifiutare vani geometricamente possibili. Nessun montaggio automatico ECAD, verifica di accessibilità, filettatura, impermeabilità o certificazione strutturale.</small>
</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}label{display:flex;gap:8px;align-items:center;margin:8px 0}textarea{width:100%;font-family:monospace;box-sizing:border-box}button{margin:4px}</style>
