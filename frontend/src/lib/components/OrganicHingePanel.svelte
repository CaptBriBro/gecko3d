<script lang="ts">
 import {api,download} from '$lib/services/api';import type {HingeDimensions,HingeStudy} from '$lib/services/api';import type {RigRecipe} from '$lib/models/organic';import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,sourceId,recipe}:{projectId:string;sourceId:string;recipe:RigRecipe}=$props();
 let preview=$state<Blob|null>(null);
 let node=$state(-1),step=$state(15),busy=$state(false),error=$state(''),report=$state<HingeStudy|null>(null),checked=$state('');
 let dims=$state<HingeDimensions>({pin_diameter:5,radial_clearance:.25,wall:2,central_length:10,knuckle_length:6,axial_clearance:.3,leaf_length:12,leaf_thickness:3,mounting_diameter:3});
 let signature=$derived(JSON.stringify({projectId,sourceId,recipe,node,step,dims}));
 let fields:{key:keyof HingeDimensions;label:string}[]=[{key:'pin_diameter',label:'Diametro perno'},{key:'radial_clearance',label:'Gioco radiale'},{key:'wall',label:'Parete barilotto'},{key:'central_length',label:'Lunghezza snodo centrale'},{key:'knuckle_length',label:'Lunghezza snodi esterni'},{key:'axial_clearance',label:'Gioco assiale'},{key:'leaf_length',label:'Lunghezza foglia'},{key:'leaf_thickness',label:'Spessore foglia'},{key:'mounting_diameter',label:'Foro fissaggio'}];
 async function run(exportKit:boolean){if(busy||node<0||!sourceId)return;busy=true;error='';const snap=signature;const r=JSON.parse(JSON.stringify(recipe)) as RigRecipe;const d=JSON.parse(JSON.stringify(dims)) as HingeDimensions;try{if(exportKit){if(checked!==snap||!report?.motion.clear_at_samples)return;const b=await api.organicHingeExport(projectId,sourceId,r,node,d,step);if(signature===snap)download(b,'hinge-kit.zip')}else{report=null;preview=null;checked='';const result=await api.organicHingeStudy(projectId,sourceId,r,node,d,step);if(signature===snap){report=result;checked=snap}}}catch(e){error=String(e)}finally{busy=false}}
 async function view(){if(busy||checked!==signature)return;busy=true;error='';const snap=signature;try{const blob=await api.organicHingePreview(projectId,sourceId,JSON.parse(JSON.stringify(recipe)),node,JSON.parse(JSON.stringify(dims)),step);if(signature===snap)preview=blob}catch(e){error=String(e)}finally{busy=false}}
</script>
<fieldset disabled={busy}>
 <legend>Giunto fisico · cerniera CAD</legend>
 <p>Kit indipendente, in posa zero. Non modifica o fissa automaticamente il giunto alla mesh.</p>
 <label>Articolazione <select bind:value={node}><option value={-1}>Seleziona</option>{#each recipe.joints.filter(j=>j.parent!==null) as j}<option value={j.node}>Nodo {j.node} → genitore {j.parent}</option>{/each}</select></label>
 {#each fields as f}<label>{f.label} (mm) <input type="number" step="any" bind:value={dims[f.key]}/></label>{/each}
 <label>Passo massimo controllo (°) <input type="number" min="5" max="90" bind:value={step}/></label>
 <button disabled={node<0} onclick={()=>run(false)}>Calcola studio B-rep</button>
 {#if report&&checked===signature}<p>Pivot (mm): {report.origin_mm.map(n=>n.toFixed(2)).join(', ')} · {report.motion.samples.length} pose · {report.motion.clear_at_samples?'Nessuna interferenza campionata':'Interferenze rilevate'}</p><p>{report.note}</p><button onclick={view}>Anteprima 3D con texture</button><button disabled={!report.motion.clear_at_samples} onclick={()=>run(true)}>Scarica kit STEP/STL + ricetta</button>{/if}
 {#if preview&&checked===signature}{#key preview}<OrganicViewport blob={preview}/>{/key}{/if}
 {#if error}<p role="alert">{error}</p>{/if}
</fieldset>
<style>fieldset{display:grid;gap:6px;margin:12px 0}input{width:7em}</style>
