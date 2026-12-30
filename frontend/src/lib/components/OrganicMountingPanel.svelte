<script lang="ts">
 import {api,download} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {OrganicAsset,MountingRecipe,MountingReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {project,asset,onSaved}:{project:Project;asset:OrganicAsset;onSaved:()=>Promise<void>}=$props();
 const full={width_mm:80,depth_mm:55,height_mm:24,wall_mm:2.5,floor_mm:3,corner_mm:4,lid_mm:3,lip_depth_mm:2.5,lip_wall_mm:1.2,fit_clearance_mm:.35,screw_xy_mm:[[-31,-18],[31,-18],[-31,18],[31,18]],boss_diameter_mm:7,screw_pilot_mm:2.6,screw_depth_mm:8,screw_clearance_mm:3.4,head_diameter_mm:6,head_depth_mm:1.5,posts:[-19,19].flatMap(x=>[-10,10].map(y=>({xy_mm:[x,y],diameter_mm:6,height_mm:5,pilot_mm:2.5,pilot_depth_mm:3}))),frame_opening_mm:null,panel_overlap_mm:2,panel_thickness_mm:1,panel_clearance_mm:.25};
 let mode=$state<'standalone'|'organic'>('organic'),recipe=$state(JSON.stringify({cartridge:full,center_mm:[0,0,-45],angle_deg:15,installation_clearance_mm:1,organic_wall_mm:2,anchor_height_mm:5,anchors:[{xy_mm:[0,-18]},{xy_mm:[0,18]}],electronics:null,electronics_center_mm:null},null,2));
 let report=$state<MountingReport|null>(null),preview=$state<Blob|null>(null),busy=$state(false),error=$state(''),confirmed=$state(false),saved=$state(''),last=$state('');
 const stamp=()=>JSON.stringify([project,asset.id,asset.sha256,recipe,mode]);let current=$derived(last===stamp());
 function parse():MountingRecipe{const r=JSON.parse(recipe) as MountingRecipe;if(r.electronics)r.electronics.project=project;return r}
 async function file(e:Event){const input=e.currentTarget as HTMLInputElement;const f=input.files?.[0];if(!f)return;try{if(f.size>4000000)throw Error('Ricetta troppo grande');const obj=JSON.parse(await f.text());if(obj.cartridge)recipe=JSON.stringify(obj,null,2);else if(obj.project&&obj.recipe){const r=parse();r.electronics=obj;r.electronics_center_mm=[0,0,r.cartridge.height_mm?Number(r.cartridge.height_mm)/2:12];recipe=JSON.stringify(r,null,2)}else{const r=parse();r.cartridge=obj;recipe=JSON.stringify(r,null,2)}report=null;preview=null;confirmed=false;error=''}catch(e){error=String(e)}finally{input.value=''}}
 async function run(action:'study'|'preview'|'apply'|'export'){if(busy)return;if(mode==='organic'&&action!=='study'&&(!current||!report))return;if(mode==='organic'&&(action==='apply'||action==='export')&&!confirmed)return;busy=true;error='';const start=stamp(),pid=project.id,id=asset.id;try{const r=parse();if(mode==='standalone'){const b=await api.organicCartridgeKit(pid,r.cartridge);if(start===stamp())download(b,'cartridge.zip')}else if(action==='study'){report=null;preview=null;confirmed=false;saved='';const q=await api.organicMountingStudy(pid,id,r);if(start!==stamp())throw Error('Studio obsoleto');report=q;last=start}else if(action==='preview'){const b=await api.organicMountingPreview(pid,id,r);if(start!==stamp())throw Error('Studio obsoleto');preview=b}else if(action==='apply'){const q=await api.organicMountingApply(pid,id,r,report!.snapshot,confirmed);saved=q.asset.id;confirmed=false;await onSaved()}else{const b=await api.organicMountingExport(pid,id,r,report!.snapshot,confirmed);if(start!==stamp())throw Error('Studio obsoleto');download(b,'organic-mounting.zip');confirmed=false}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section><h3>Cartuccia meccanica e appoggi organici</h3>
<p>Cartuccia CAD con viti, distanziali, labbro, cornice e pannello opzionale. La modalità organica ricava una sede nuova dal modello pieno, con appoggi integrali opzionali e fori di fissaggio allineati. Scala attuale: {asset.mm_per_unit} mm/unità.</p>
<label>Modalità <select bind:value={mode} disabled={busy}><option value="organic">Sede organica e cartuccia</option><option value="standalone">Cartuccia CAD indipendente</option></select></label>
<label>Importa ricetta completa, cartuccia o richiesta Organic Enclosure <input type="file" accept=".json,application/json" onchange={file} disabled={busy}/></label>
<label for="mounting-recipe">Parametri JSON (mm locali)</label><textarea id="mounting-recipe" rows="18" bind:value={recipe} disabled={busy}></textarea>
<p>Il centro della cartuccia è nel frame mesh; `electronics_center_mm` è nel frame cartuccia con fondo Z=0. I parametri iniziali sono dimostrativi e vanno adattati. L'elettronica opzionale viene ricalcolata sul progetto corrente.</p>
{#if mode==='standalone'}<button disabled={busy} onclick={()=>run('export')}>Esporta cartuccia STEP/STL</button>{:else}<button disabled={busy} onclick={()=>run('study')}>Calcola studio</button>{/if}
{#if error}<p role="alert">{error}</p>{/if}{#if busy}<p>Calcolo locale…</p>{/if}
{#if mode==='organic'&&report&&current}<p>Sede: {report.pocket_mm.map(v=>v.toFixed(2)).join(' × ')} mm · {report.anchor_count} appoggi integrali · {report.cartridge.screw_count} viti coperchio · {report.cartridge.post_count} distanziali.</p>
{#if report.electronics}<p>Ingombri nominali ECAD verificati: {report.electronics.entries.length}.</p>{/if}<p>{report.note}</p>
<button disabled={busy} onclick={()=>run('preview')}>Anteprima corpo e riferimenti</button>
<label><input type="checkbox" bind:checked={confirmed} disabled={busy}/> Ho revisionato lo studio; approvo la generazione del derivato o il kit.</label><button disabled={busy||!confirmed} onclick={()=>run('apply')}>Archivia sede</button><button disabled={busy||!confirmed} onclick={()=>run('export')}>Esporta assemblaggio</button>
{#if saved}<p>Asset {saved}</p>{/if}{#if preview}{#key preview}<OrganicViewport blob={preview}/>{/key}<small>Anteprima non stampabile.</small>{/if}
{:else if report&&mode==='organic'}<p>Studio obsoleto, ricalcolare.</p>{/if}
<small>Non sono ancora verificati viti commerciali, accesso utensili, ritenzione pannello/coperchio organico, tenuta o resistenza. Non lavorare su un derivato con cavità preesistenti.</small>
</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}textarea{width:100%;font-family:monospace;box-sizing:border-box}label{display:flex;gap:8px;align-items:center;margin:8px 0}button{margin:4px}</style>
