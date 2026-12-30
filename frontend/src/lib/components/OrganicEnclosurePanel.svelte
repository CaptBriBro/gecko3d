<script lang="ts">
 import {api,download} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {HybridRecipe,HybridSpatialSettings} from '$lib/models/schematic';
 import type {OrganicAsset,OrganicEnclosurePlacement,OrganicEnclosureRequest,OrganicEnclosureReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {project,asset,onSaved}:{project:Project;asset:OrganicAsset;onSaved:()=>Promise<void>}=$props();
 let source=$state(''),settings=$state('{}'),x=$state(0),y=$state(0),z=$state(0),angle=$state(0),clearance=$state(1),wall=$state(2),split=$state(true),cadIds=$state<string[]>([]);
 let report=$state<OrganicEnclosureReport|null>(null),preview=$state<Blob|null>(null),stampSaved=$state(''),confirmed=$state(false),busy=$state(false),error=$state(''),saved=$state('');
 const stamp=()=>JSON.stringify([project,asset.id,asset.sha256,source,settings,x,y,z,angle,clearance,wall,split,cadIds]);
 let current=$derived(stampSaved===stamp());
 let candidates=$derived(project.cad_objects.filter(o=>o.visible&&o.type!=='line'&&!o.manufacturing_reference&&o.reference_kind!=='electronics'));
 function request():OrganicEnclosureRequest{const placement:OrganicEnclosurePlacement={center_mm:[x,y,z],angle_deg:angle,clearance_mm:clearance,wall_mm:wall,split,cad_ids:[...cadIds]};return {project,recipe:JSON.parse(source) as HybridRecipe,settings:JSON.parse(settings) as HybridSpatialSettings,placement}}
 async function file(e:Event){const input=e.currentTarget as HTMLInputElement;const f=input.files?.[0];if(!f)return;try{if(f.size>1000000)throw Error('Ricetta troppo grande');const obj=JSON.parse(await f.text());source=JSON.stringify(obj.recipe??obj,null,2);if(obj.settings){const s={...obj.settings,supports:[],openings:[],allow_unmodeled:false};settings=JSON.stringify(s,null,2)}error=''}catch(e){error=String(e)}finally{input.value=''}}
 async function run(action:'study'|'preview'|'apply'|'export'){if(busy)return;if(action!=='study'&&(!current||!report))return;if((action==='apply'||action==='export')&&!confirmed)return;busy=true;error='';const start=stamp(),pid=project.id,id=asset.id;try{const req=request();if(action==='study'){report=null;preview=null;confirmed=false;saved='';const r=await api.organicEnclosureStudy(pid,id,req);if(start!==stamp())throw Error('Studio obsoleto');report=r;stampSaved=start}else if(action==='preview'){const b=await api.organicEnclosurePreview(pid,id,req);if(start!==stamp())throw Error('Studio obsoleto');preview=b}else if(action==='apply'){const r=await api.organicEnclosureApply(pid,id,req,report!.snapshot,confirmed);if(start!==stamp())throw Error('Ricetta cambiata durante l’archiviazione: verificare gli asset');saved=r.asset.id;confirmed=false;await onSaved()}else{const b=await api.organicEnclosureExport(pid,id,req,report!.snapshot,confirmed);if(start!==stamp())throw Error('Studio obsoleto');download(b,'organic-enclosure.zip');confirmed=false}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section>
 <h3>Contenitore organico da assemblaggio ECAD/CAD</h3>
 <p>Importa la ricetta ibrida già approvata. Il motore ricalcola continuità, ERC, ingombri e percorsi spaziali. Tutto l’assemblaggio viene racchiuso in un vano rettangolare orientabile; il progetto originale non cambia. Scala del modello: {asset.mm_per_unit} mm/unità.</p>
 <label>Ricetta ibrida JSON <input type="file" accept=".json,application/json" onchange={file} disabled={busy}/></label>
 <textarea rows="5" bind:value={source} placeholder="Incolla la ricetta HybridRecipe" disabled={busy}></textarea>
 <details><summary>Parametri routing (JSON)</summary><textarea rows="5" bind:value={settings} disabled={busy}></textarea><small>Supporti e aperture del case rettangolare non sono trasferiti. Devono rimanere vuoti; nessun corpo non modellato.</small></details>
 <fieldset disabled={busy}><legend>Posizione del centro del vano (mm locali della mesh)</legend>
 <label>X <input type="number" step="any" bind:value={x}/> Y <input type="number" step="any" bind:value={y}/> Z <input type="number" step="any" bind:value={z}/></label>
 <label>Rotazione Z (°) <input type="number" min="-180" max="180" bind:value={angle}/></label>
 <label>Gioco (mm) <input type="number" min=".5" max="15" step=".1" bind:value={clearance}/> Parete minima (mm) <input type="number" min=".1" max="30" step=".1" bind:value={wall}/></label>
 <label><input type="checkbox" bind:checked={split}/> Separa corpo e coperchio sopra l’assemblaggio (solo sorgente a superficie connessa)</label>
 {#if candidates.length}<details><summary>Solidi CAD indipendenti da includere</summary>{#each candidates as c (c.id)}<label><input type="checkbox" value={c.id} bind:group={cadIds}/>{c.name}</label>{/each}</details>{/if}</fieldset>
 <button onclick={()=>run('study')} disabled={busy||!source.trim()}>Calcola studio</button>
 {#if error}<p role="alert">{error}</p>{/if}
 {#if report&&current}
 <p>Ingombro: {report.assembly_size_mm.map(v=>v.toFixed(2)).join(' × ')} mm · {report.entries.filter(e=>e.kind==='board').length} supporti elettronici · {report.entries.filter(e=>e.kind==='wire').length} cablaggi · {report.entries.filter(e=>e.kind==='cad').length} solidi CAD.</p>
 <p>Materiale rimosso: {report.cavity.removed_mm3.toFixed(2)} mm³. {report.split?`Piano di apertura Z = ${report.split.offset_mm.toFixed(2)} mm.`:'Vano sigillato.'}</p>
 <p>{report.note}</p>
 {#if report.split}<button disabled={busy} onclick={()=>run('preview')}>Visualizza corpo con riferimenti 3D</button>{/if}
 <label><input type="checkbox" bind:checked={confirmed} disabled={busy}/> Ho verificato la configurazione; approvo la generazione del derivato o l’esportazione.</label>
 <button disabled={busy||!confirmed} onclick={()=>run('apply')}>Archivia vano completo</button><button disabled={busy||!confirmed} onclick={()=>run('export')}>Esporta kit GLB/STL e ricetta</button>
 {#if saved}<p>Vano archiviato: {saved}</p>{/if}
 {#if preview}{#key preview}<OrganicViewport blob={preview}/>{/key}<small>Anteprima non stampabile: include ingombri elettronici, cavi approssimati e riferimenti CAD.</small>{/if}
 {:else if report}<p>Studio obsoleto. Ricalcola dopo ogni modifica.</p>{/if}
 <small>Il corpo e il coperchio non dispongono ancora di fissaggi, distanziali, guarnizioni o ingressi. I componenti e i cablaggi sono inviluppi nominali, non un montaggio certificato.</small>
</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}textarea{width:100%;font-family:monospace;box-sizing:border-box}label{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}input[type=number]{width:75px}button{margin:4px}</style>
