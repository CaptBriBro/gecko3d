<script lang="ts">
 import HybridSpatialPanel from '$lib/components/HybridSpatialPanel.svelte';
 import Panel from '$lib/components/Panel.svelte';
 import {api} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {HybridRecipe,HybridCheck,HybridRoutingReport,PrototypeRoutingOptions} from '$lib/models/schematic';
 let {project}:{project:Project}=$props();
 let source=$state(JSON.stringify({boards:[],carriers:[],placements:[],mounts:[],wires:[]},null,2));
 let checked=$state<HybridCheck|null>(null),proposal=$state<HybridRoutingReport|null>(null),snapshot=$state(''),busy=$state(false),error=$state(''),partial=$state(false);
 let selected=$state(''),carrierId=$state('MOD1'),carrierKind=$state<'pcb'|'module'>('module'),originX=$state(0),originY=$state(0),originZ=$state(0);
 const options:PrototypeRoutingOptions={};
 function stamp(){return JSON.stringify(project)+'\n'+source}
 let current=$derived(snapshot===stamp());
 function addCarrier(){try{const r=JSON.parse(source) as HybridRecipe;const ids=selected.split(',').map(s=>s.trim()).filter(Boolean);if(!ids.length)throw Error('Indicare gli ID delle istanze');if(r.carriers.some(c=>c.id===carrierId))throw Error('ID carrier già presente');const terminals=ids.flatMap(id=>{const i=project.instances.find(v=>v.id===id);if(!i)throw Error('Istanza inesistente: '+id);return (project.components.find(c=>c.id===i.component_id)?.pins??[]).map(p=>({endpoint:{instance_id:id,pin:p.number},mode:'internal' as const}))});r.carriers.push({id:carrierId,kind:carrierKind,instances:ids,terminals,origin:[originX,originY,originZ]});source=JSON.stringify(r,null,2);error=''}catch(e){error=String(e)}}
 async function run(mode:'check'|'route'|'approve'){if(busy)return;busy=true;error='';const start=stamp();try{const recipe=JSON.parse(source) as HybridRecipe;if(mode==='check'){const r=await api.hybridCheck(project,recipe);if(stamp()!==start)throw Error('Progetto modificato: ripetere');checked=r;proposal=null;snapshot=start}else if(mode==='route'){const r=await api.hybridRoute(project,recipe,options);if(stamp()!==start)throw Error('Progetto modificato: ripetere');proposal=r;checked=null;partial=false;snapshot=start}else{if(!proposal||!current)throw Error('Proposta obsoleta');const r=await api.hybridApprove(project,recipe,options,proposal.approval_token,partial);if(stamp()!==start)throw Error('Progetto modificato: ripetere');source=JSON.stringify(r.recipe,null,2);proposal=null;checked=null;snapshot=''}}catch(e){error=String(e)}finally{busy=false}}
 async function load(e:Event){const input=e.currentTarget as HTMLInputElement;const f=input.files?.[0];if(!f)return;try{if(f.size>1000000)throw Error('File troppo grande');source=JSON.stringify(JSON.parse(await f.text()),null,2);error=''}catch(e){error=String(e)}finally{input.value=''}}
 function save(){try{const url=URL.createObjectURL(new Blob([JSON.stringify(JSON.parse(source),null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='hybrid-recipe.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){error=String(e)}}
</script>
<Panel title="Assemblaggio elettronico ibrido" subtitle="PCB + breadboard + millefori + moduli">
 <p>Ricetta locale indipendente. Il PCB viene ricalcolato dal layout corrente; i terminali esterni devono essere dichiarati. Salva il JSON insieme al progetto. Nessuna verifica fisica dei connettori.</p>
 <details><summary>Aggiungi carrier PCB o modulo</summary><p>Inserisci gli ID delle istanze separati da virgola. Tutti i pin sono inizialmente interni; modifica la modalità dei terminali nel JSON (PCB: solder solo THT; modulo: plug o solder dichiarato).</p>
 <p>{project.instances.map(i=>`${i.label}: ${i.id}`).join(' · ')}</p>
 <label>ID carrier<input bind:value={carrierId}/></label><label>Tipo<select bind:value={carrierKind}><option value="module">Modulo</option><option value="pcb">PCB</option></select></label><label>ID istanze<input bind:value={selected}/></label>
 <div class="row"><label>X<input type="number" bind:value={originX}/></label><label>Y<input type="number" bind:value={originY}/></label><label>Z<input type="number" bind:value={originZ}/></label></div><button onclick={addCarrier}>Aggiungi alla ricetta</button></details>
 <label>Ricetta ibrida JSON<textarea rows="14" bind:value={source} spellcheck="false"></textarea></label>
 <div class="row"><button disabled={busy} onclick={()=>run('check')}>Verifica</button><button disabled={busy} onclick={()=>run('route')}>Proponi cablaggio</button><button onclick={save}>Salva JSON</button><label>Importa<input type="file" accept=".json,application/json" onchange={load}/></label></div>
 {#if error}<p class="error" role="alert">{error}</p>{/if}
 {#if current&&(checked||proposal)}
 {@const report=checked?.physical??proposal!.after}
 <h3>Continuità nominale: {report.complete?'completa':'incompleta'} · Geometria: {report.geometry.valid?'compatibile':'incompatibile'}</h3>
 <p>ERC: {(checked?.erc??proposal!.erc).error_count} errori · {(checked?.erc??proposal!.erc).warning_count} avvisi</p>
 {#each (checked?.erc??proposal!.erc).issues as i}<p>{i.code}: {i.message}</p>{/each}
 {#each (checked?.carriers??proposal!.carriers) as c}<p><b>{c.id}</b> · {c.kind} · {c.terminals.length} terminali · {c.internal_groups.length} gruppi interni</p>{#each c.terminals as t}<small>{t.column}: {t.endpoint.instance_id}/{t.endpoint.pin} ({t.mode}) · </small>{/each}{/each}
 {#each report.nets as n}<p>{n.name}: {n.connected?'connessa':`${n.groups} gruppi separati`}</p>{/each}
 {#each [...report.issues,...report.geometry.issues] as i}<p>{i.code}: {i.message}</p>{/each}
 {#if proposal}<h3>{proposal.status} · {proposal.added.length} fili e {proposal.cuts_added.length} tagli proposti</h3>{#each proposal.added as a}<p>{a.net_id}: {a.wire.kind} · {a.wire.first.board}/{a.wire.first.column} → {a.wire.second.board}/{a.wire.second.column}</p>{/each}{#each proposal.cuts_added as c}<p>Taglio {c.board}: {c.row}, {c.column}</p>{/each}{#each proposal.diagnostics as d}<p>{d.code}: {d.message}</p>{/each}
 {#if proposal.status==='partial'}<label><input type="checkbox" bind:checked={partial}/>Approvo esplicitamente la proposta parziale</label>{/if}
 <button disabled={busy||proposal.status==='blocked'||(proposal.status==='partial'&&!partial)} onclick={()=>run('approve')}>Ricalcola e approva nella ricetta locale</button>{/if}
 {:else if checked||proposal}<p>Risultato obsoleto: ripetere la verifica.</p>{/if}
</Panel>
<HybridSpatialPanel {project} {source}/>
<style>textarea{width:100%;font-family:monospace;box-sizing:border-box}p,small{overflow-wrap:anywhere}</style>
