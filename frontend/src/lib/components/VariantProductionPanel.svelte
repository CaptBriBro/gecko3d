<script lang="ts">
 import SpicePanel from '$lib/components/SpicePanel.svelte';
 import Panel from '$lib/components/Panel.svelte';
 import {api} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {ProductionRequest,ProductionReport,DCRecipe,DCReport} from '$lib/models/production';
 let {project}:{project:Project}=$props();
 let source=$state(''),settings=$state(''),useSpatial=$state(false),slack=$state(.15),allowance=$state(5),dcSource=$state(JSON.stringify({ground_net_id:'',elements:[]},null,2));
 let report=$state<ProductionReport|null>(null),dc=$state<DCReport|null>(null),busy=$state(false),error=$state(''),productionStamp=$state(''),dcStamp=$state('');
 const stamp=()=>JSON.stringify([project,source,useSpatial,settings,slack,allowance]);
 const ds=()=>JSON.stringify([project,dcSource]);
 let current=$derived(productionStamp===stamp()),dcCurrent=$derived(dcStamp===ds());
 function request():ProductionRequest{return {project,recipe:JSON.parse(source),spatial:useSpatial?JSON.parse(settings||'{}'):null,slack,allowance_mm:allowance}}
 function save(blob:Blob,name:string){const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 async function load(e:Event,kind:'recipe'|'settings'|'dc'){const input=e.currentTarget as HTMLInputElement;const file=input.files?.[0];if(!file)return;try{if(file.size>2_000_000)throw Error('File troppo grande');const txt=JSON.stringify(JSON.parse(await file.text()),null,2);if(kind==='recipe')source=txt;else if(kind==='settings')settings=txt;else dcSource=txt;error=''}catch(e){error=String(e)}finally{input.value=''}}
 async function generate(download=false){if(busy)return;busy=true;error='';const start=stamp();try{const req=request();if(download){if(!report||!current)throw Error('Rigenera il report');const zip=await api.productionExport(req);if(start!==stamp())throw Error('Ricetta modificata durante la verifica');save(zip,'forma-variant-review.zip')}else{const r=await api.productionReport(req);if(start!==stamp())throw Error('Ricetta modificata durante la verifica');report=r;productionStamp=start}}catch(e){error=String(e)}finally{busy=false}}
 async function solve(){if(busy)return;busy=true;error='';const start=ds();try{const result=await api.simulateDC(project,JSON.parse(dcSource) as DCRecipe);if(start!==ds())throw Error('Modello modificato durante il calcolo');dc=result;dcStamp=start}catch(e){error=String(e)}finally{busy=false}}
</script>
<Panel title="Montaggio multi-basetta" subtitle="Distinta per ricetta, mappe di saldatura e pacchetto PCB">
 <p>Importa la ricetta approvata dello Schema. Il pacchetto contiene mappe SVG (non dime), BOM CSV, lista fili e tagli; Gerber solo per varianti compatibili. Riesegue i controlli sul backend.</p>
 <label>Ricetta JSON<input type="file" accept=".json,application/json" onchange={e=>load(e,'recipe')}/><textarea rows="7" bind:value={source}></textarea></label>
 <label><input type="checkbox" bind:checked={useSpatial}/> Ricalcola studio spaziale ibrido per le lunghezze</label>
 {#if useSpatial}<label>Parametri spaziali JSON<input type="file" accept=".json,application/json" onchange={e=>load(e,'settings')}/><textarea rows="4" bind:value={settings} placeholder={'{}'}></textarea></label>{/if}
 <div class="row"><label>Riserva (frazione)<input type="number" min="0" max="1" step=".05" bind:value={slack}/></label><label>Extra per terminale (mm)<input type="number" min="0" max="100" step=".5" bind:value={allowance}/></label></div>
 <div class="row"><button disabled={busy||!source.trim()} onclick={()=>generate()}>Verifica variante</button><button disabled={busy||!report||!current} onclick={()=>generate(true)}>Esporta ZIP per revisione</button></div>
 {#if report&&current}<h3>{report.ready_for_review?'Piano nominale per revisione':'Incompleto — non montare'}</h3><p>{report.boards.length} supporti · {report.bom.length} componenti · {report.wires.length} collegamenti · {report.cuts.length} tagli</p>{#each report.wires as w}<p>W{w.index+1}: {w.first.board}:{w.first.row}:{w.first.column} → {w.second.board}:{w.second.row}:{w.second.column} · {w.kind} · {w.cut_estimate_mm===null?`distanza minima ${w.straight_mm} mm`:`stima taglio ${w.cut_estimate_mm} mm`}</p>{/each}<small>{report.note}</small>{:else if report}<p>Report obsoleto: ripetere verifica.</p>{/if}
</Panel>
<Panel title="Simulazione DC e netlist SPICE" subtitle="Calcolo numerico R/V/I dichiarati, non simulatore SPICE esterno">
 <p>Modella esplicitamente tutte le istanze come resistori (Ω), sorgenti di tensione (V) o di corrente (A). Indica la rete di riferimento e la polarità. Nessuna inferenza dai nomi dei componenti.</p>
 <details><summary>ID delle reti e dei pin</summary>{#each project.nets as n}<p>{n.name}: {n.id}</p>{/each}{#each project.instances as i}<p>{i.label}: {i.id} — {project.components.find(c=>c.id===i.component_id)?.pins.map(p=>p.number).join(', ')}</p>{/each}</details>
 <label>Modello DC JSON<input type="file" accept=".json,application/json" onchange={e=>load(e,'dc')}/><textarea rows="7" bind:value={dcSource}></textarea></label>
 <div class="row"><button disabled={busy} onclick={solve}>Calcola punto di lavoro</button><button disabled={busy||!dc||!dcCurrent} onclick={()=>dc&&save(new Blob([dc.spice],{type:'text/plain'}),'circuit.op.cir')}>Esporta SPICE</button></div>
 {#if dc&&dcCurrent}{#each dc.nodes as n}<p>{n.name}: {n.voltage_v.toPrecision(6)} V</p>{/each}{#each dc.elements as e}<p>{e.label}: {e.current_a.toPrecision(6)} A · {e.power_w.toPrecision(6)} W</p>{/each}<p>Bilancio potenze: {dc.power_balance_w.toExponential(3)} W</p><small>{dc.note}</small>{:else if dc}<p>Simulazione obsoleta: ricalcolare.</p>{/if}
 {#if error}<p class="error" role="alert">{error}</p>{/if}
</Panel>
<SpicePanel {project}/>
<style>textarea{width:100%;font-family:monospace;box-sizing:border-box}p{overflow-wrap:anywhere}label{display:block}</style>
