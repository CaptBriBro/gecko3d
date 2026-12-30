<script lang="ts">
 import {api} from '$lib/services/api';
 import type {OrganicAsset,OrganicPick,MeshGridOptions,MeshGridPattern,MeshGridReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,asset,sourceBlob,onSaved}:{projectId:string;asset:OrganicAsset;sourceBlob:Blob|null;onSaved:()=>Promise<void>}=$props();
 let center=$state<[number,number,number]>([0,0,0]),normal=$state<[number,number,number]>([0,1,0]),xdir=$state<[number,number,number]>([1,0,0]);
 let width=$state(30),height=$state(40),front=$state(20),depth=$state(20),voxel=$state(.6),pitch=$state(8),pitch2=$state(6),variable=$state(false),web=$state(2),border=$state(2),angle=$state(0),pattern=$state<MeshGridPattern>('hex'),seed=$state(0);
 let keep=$state(false),kx=$state(0),ky=$state(0),kr=$state(3),busy=$state(false),error=$state(''),report=$state<MeshGridReport|null>(null),resultBlob=$state<Blob|null>(null),showSource=$state(false),saved=$state('');
 function pick(p:OrganicPick){center=p.point.map(x=>x*asset.mm_per_unit) as [number,number,number];normal=p.normal;xdir=p.x_dir;resultBlob=null;report=null;saved=''}
 function options():MeshGridOptions{return {center_mm:[...center],normal:[...normal],x_dir:[...xdir],width_mm:width,height_mm:height,front_mm:front,depth_mm:depth,voxel_mm:voxel,pitch_mm:pitch,pitch_right_mm:variable?pitch2:null,web_mm:web,border_mm:border,angle_deg:angle,pattern,seed,keepouts:keep?[{center_mm:[kx,ky],radius_mm:kr}]:[]}}
 const valid=$derived([...center,...normal,...xdir,width,height,front,depth,voxel,pitch,pitch2,web,border,angle,seed,kx,ky,kr].every(Number.isFinite)&&voxel>0&&web>=3*voxel-1e-9&&border>=3*voxel-1e-9&&Math.min(pitch,variable?pitch2:pitch)-web>=4*voxel-1e-9&&Math.min(width,height)>2*border&&depth>=4*voxel-1e-9&&front>0&&Math.hypot(...normal)>0&&Math.hypot(...xdir)>0&&(!keep||kr>0));
 async function run(save:boolean){if(busy||!valid)return;busy=true;error='';report=null;resultBlob=null;saved='';const pid=projectId,id=asset.id,opt=options();try{if(save){const r=await api.organicGrid(pid,id,opt);if(pid!==projectId||id!==asset.id)return;report=r.report;saved=r.asset.id;resultBlob=await api.organicDownload(pid,r.asset.id);await onSaved()}else{const b=await api.organicGridPreview(pid,id,opt);if(pid===projectId&&id===asset.id)resultBlob=b}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section>
 <h3>Griglia proiettata su guscio organico (sperimentale)</h3>
 <p>Seleziona un guscio chiuso con una cavità già presente. La lavorazione rimuove soltanto la prima parete lungo la normale, se trova spazio libero dietro. Il derivato viene ricostruito a voxel con materiale neutro: l'originale texturizzato rimane nell'archivio.</p>
 {#if sourceBlob}<button onclick={()=>showSource=!showSource}>{showSource?'Nascondi selezione':'Apri modello texturizzato e seleziona superficie'}</button>{#if showSource}<OrganicViewport blob={sourceBlob} onPick={pick}/>{/if}{:else}<p>Premi «Visualizza modello» per la selezione grafica; in alternativa immetti le coordinate.</p>{/if}
 <fieldset disabled={busy}>
 <label>Centro locale (mm) X <input type="number" step="any" bind:value={center[0]}/> Y <input type="number" step="any" bind:value={center[1]}/> Z <input type="number" step="any" bind:value={center[2]}/></label>
 <label>Normale X <input type="number" step="any" bind:value={normal[0]}/> Y <input type="number" step="any" bind:value={normal[1]}/> Z <input type="number" step="any" bind:value={normal[2]}/></label>
 <label>Asse X locale <input type="number" step="any" bind:value={xdir[0]}/> <input type="number" step="any" bind:value={xdir[1]}/> <input type="number" step="any" bind:value={xdir[2]}/></label>
 <label>Larghezza (mm) <input type="number" step="any" bind:value={width}/> Altezza (mm) <input type="number" step="any" bind:value={height}/></label>
 <label>Estensione verso esterno (mm) <input type="number" step="any" bind:value={front}/> Profondità massima (mm) <input type="number" step="any" bind:value={depth}/></label>
 <label>Pattern <select bind:value={pattern}><option value="hex">Esagonale</option><option value="square">Quadrato</option><option value="round">Circolare</option><option value="diamond">Romboidale</option><option value="triangle">Triangolare</option><option value="voronoi">Voronoi</option></select></label>
 {#if pattern==='voronoi'}<label>Seed riproducibile <input type="number" min="0" step="1" bind:value={seed}/></label>{/if}
 <label>Passo (mm) <input type="number" step="any" bind:value={pitch}/> Nervatura (mm) <input type="number" step="any" bind:value={web}/> Cornice (mm) <input type="number" step="any" bind:value={border}/></label>
 <label><input type="checkbox" bind:checked={variable}/> Due zone con passo indipendente</label>{#if variable}<label>Passo zona destra (mm) <input type="number" step="any" bind:value={pitch2}/></label>{/if}
 <label>Rotazione (°) <input type="number" step="any" bind:value={angle}/> Risoluzione voxel (mm) <input type="number" step="any" bind:value={voxel}/></label>
 <label><input type="checkbox" bind:checked={keep}/> Zona piena circolare nel piano di proiezione</label>{#if keep}<label>X (mm) <input type="number" step="any" bind:value={kx}/> Y (mm) <input type="number" step="any" bind:value={ky}/> Raggio (mm) <input type="number" step="any" bind:value={kr}/></label>{/if}
 </fieldset>
 <button disabled={busy||!valid} onclick={()=>run(false)}>Calcola anteprima</button><button disabled={busy||!valid} onclick={()=>run(true)}>Genera e archivia derivato</button>
 {#if busy}<p>Calcolo locale…</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
 {#if report}<p>{report.holes} aperture · {report.skipped} omesse · volume rimosso stimato {(100*report.removed_fraction).toFixed(2)}% del materiale voxelizzato. Scostamento voxel iniziale {(100*report.voxelization_error_fraction).toFixed(2)}%. {report.note}</p><small>Asset {saved}; ripetere sul genitore per cambiare ricetta.</small>{/if}
 {#if resultBlob}{#key resultBlob}<OrganicViewport blob={resultBlob}/>{/key}{/if}
 <small>Dimensioni riferite al piano di proiezione: non equivalgono a spessori geodetici certificati. Nervatura e cornice almeno tre voxel. La griglia passante non è impermeabile.</small>
</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}label{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}input[type=number]{width:85px}button{margin:4px}fieldset{border:0;padding:0}</style>
