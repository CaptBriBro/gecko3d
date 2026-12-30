<script lang="ts">
 import {api,download} from '$lib/services/api';
 import type {OrganicAsset,PrintJobOptions,PrintJobReport,DrainDirection} from '$lib/models/organic';
 let {projectId,asset}:{projectId:string;asset:OrganicAsset}=$props();
 let axis=$state<DrainDirection>('+z'),x=$state(220),y=$state(220),z=$state(250),margin=$state(5),nozzle=$state(.4),layer=$state(.2),material=$state<PrintJobOptions['material']>('PLA');
 let busy=$state(false),error=$state(''),report=$state<PrintJobReport|null>(null),saved=$state('');
 const recipe=():PrintJobOptions=>({build_axis:axis,bed_mm:[x,y,z],edge_margin_mm:margin,nozzle_mm:nozzle,layer_mm:layer,material});
 const stamp=()=>JSON.stringify([projectId,asset.id,recipe()]);let current=$derived(saved===stamp());
 async function run(exporting=false){if(busy)return;busy=true;error='';const pid=projectId,id=asset.id,o=recipe(),s=stamp();try{if(exporting){const b=await api.organicPrintJobExport(pid,id,o);if(s===stamp())download(b,'print-job.zip')}else{report=null;const r=await api.organicPrintJobStudy(pid,id,o);if(s===stamp()){report=r;saved=s}}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section><h3>Preparazione geometrica per slicer</h3><p>Orienta il modello selezionato e posizionalo sul piatto, in mm. Esporta 3MF Core e STL più suggerimenti JSON. Non esegue lo slicer né genera G-code.</p>
<fieldset disabled={busy}><label>Asse di costruzione <select bind:value={axis}>{#each ['+x','-x','+y','-y','+z','-z'] as d}<option value={d}>{d}</option>{/each}</select></label>
<label>Piatto X <input type="number" min="1" bind:value={x}/> Y <input type="number" min="1" bind:value={y}/> Altezza Z <input type="number" min="1" bind:value={z}/></label>
<label>Margine bordo (mm) <input type="number" min="0" step=".5" bind:value={margin}/></label>
<label>Ugello (mm) <input type="number" min=".1" step=".05" bind:value={nozzle}/> Strato (mm) <input type="number" min=".05" step=".05" bind:value={layer}/></label>
<label>Materiale indicativo <select bind:value={material}>{#each ['PLA','PETG','ABS','ASA','TPU','other'] as m}<option value={m}>{m}</option>{/each}</select></label></fieldset>
<button disabled={busy} onclick={()=>run()}>Verifica ingombri</button><button disabled={busy||!current||!report} onclick={()=>run(true)}>Esporta kit slicer</button>
{#if error}<p role="alert">{error}</p>{/if}{#if report&&current}<p>Ingombri {report.size_mm.map(v=>v.toFixed(2)).join(' × ')} mm. Volume {report.volume_mm3.toFixed(2)} mm³. {report.note}</p>{:else if report}<p>Studio obsoleto: ricalcolare.</p>{/if}</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}fieldset{border:0;padding:0}label{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}input[type=number]{width:75px}button{margin:4px}</style>
