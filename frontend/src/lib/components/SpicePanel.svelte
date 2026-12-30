<script lang="ts">
 import Panel from '$lib/components/Panel.svelte';
 import {api} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {SpiceRecipe,SpiceReport,SpiceScalar} from '$lib/models/production';
 let {project}:{project:Project}=$props();
 let source=$state(JSON.stringify({ground_net_id:'',analysis:'ac',f_start:10,f_stop:10000,steps:100,elements:[]},null,2)),report=$state<SpiceReport|null>(null),stamp=$state(''),error=$state(''),busy=$state(false),net=$state('');
 const current=()=>JSON.stringify([project,source]);
 let active=$derived(stamp===current());
 let selected=$derived(net||report?.samples[0]?.voltages[1]?.net_id||'');
 function magnitude(v:SpiceScalar){return typeof v==='number'?v:Math.hypot(v.real,v.imag)}
 let values=$derived(report?.samples.map(s=>({x:s.x,y:magnitude(s.voltages.find(v=>v.net_id===selected)?.voltage_v??0)}))??[]);
 let lo=$derived(Math.min(0,...values.map(v=>v.y))),hi=$derived(Math.max(1e-12,...values.map(v=>v.y)));
 let plot=$derived(values.map((v,i)=>`${30+i*320/Math.max(1,values.length-1)},${160-140*(v.y-lo)/(hi-lo)}`).join(' '));
 function save(text:string,name:string){const url=URL.createObjectURL(new Blob([text],{type:'text/plain'}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 async function load(e:Event){const input=e.currentTarget as HTMLInputElement;const file=input.files?.[0];if(!file)return;try{if(file.size>500000)throw Error('Ricetta troppo grande');source=JSON.stringify(JSON.parse(await file.text()),null,2);error=''}catch(e){error=String(e)}finally{input.value=''}}
 async function run(exportOnly=false){if(busy)return;busy=true;error='';const snapshot=current();try{const recipe=JSON.parse(source) as SpiceRecipe;if(exportOnly){const out=await api.exportSpice(project,recipe);if(snapshot!==current())throw Error('Ricetta modificata');save(out.spice,'circuit.cir')}else{const out=await api.simulateSpice(project,recipe);if(snapshot!==current())throw Error('Ricetta modificata');report=out;stamp=snapshot;net=''}}catch(e){error=String(e)}finally{busy=false}}
</script>
<Panel title="Analisi RLC e SPICE" subtitle="DC, AC, transitorio lineare; semiconduttori solo export">
 <p>Specificare tutte le istanze, pin, riferimento e unità SI. AC: ampiezza picco e fase. Transitorio: energia iniziale zero e sorgenti costanti applicate da t=0. Diodi e BJT richiedono simulatore esterno.</p>
 <label>Ricetta JSON<input type="file" accept=".json,application/json" onchange={load}/><textarea rows="10" bind:value={source}></textarea></label>
 <div class="row"><button disabled={busy} onclick={()=>run()}>Simula RLC</button><button disabled={busy} onclick={()=>run(true)}>Esporta deck SPICE</button><button disabled={!active||!report} onclick={()=>report&&save(JSON.stringify(report,null,2),'spice-report.json')}>Salva report</button></div>
 {#if error}<p class="error" role="alert">{error}</p>{/if}
 {#if report&&active}<h3>{report.analysis} · {report.samples.length} campioni</h3><label>Rete<select bind:value={net}><option value="">Prima rete non di riferimento</option>{#each Object.keys(report.node_names) as id}<option value={id}>{id}</option>{/each}</select></label>
 <svg viewBox="0 0 380 205" role="img" aria-label="Tensione per campione"><path d="M30 10V160H350" stroke="currentColor" fill="none"/><polyline points={plot} stroke="#548db8" stroke-width="2" fill="none"/>{#if values.length===1}<circle cx="30" cy={160-140*(values[0].y-lo)/(hi-lo)} r="3" fill="#548db8"/>{/if}<text x="33" y="10" font-size="10" fill="currentColor">{hi.toPrecision(4)} V</text><text x="33" y="175" font-size="10" fill="currentColor">{lo.toPrecision(4)} V</text><text x="190" y="195" text-anchor="middle" font-size="11" fill="currentColor">{report.samples[0]?.x.toPrecision(4)} – {report.samples.at(-1)?.x.toPrecision(4)} {report.axis_unit}</text></svg>
 <small>{report.note}</small>{:else if report}<p>Report obsoleto: ricalcolare.</p>{/if}
</Panel>
<style>textarea{width:100%;font-family:monospace;box-sizing:border-box}svg{width:100%;max-height:300px}label{display:block}</style>
