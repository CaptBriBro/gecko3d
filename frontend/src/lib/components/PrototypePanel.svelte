<script lang="ts">
 import PrototypeGeometry from '$lib/components/PrototypeGeometry.svelte';
 import Panel from '$lib/components/Panel.svelte';
 import {api} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {ERCReport,PrototypeRecipe,PrototypeReport,PrototypeRoutingReport,PrototypeRoutingOptions} from '$lib/models/schematic';
 let {project}:{project:Project}=$props();
 const example:PrototypeRecipe={boards:[{id:'BB1',kind:'breadboard',rows:10,columns:10,split:5},{id:'MF1',kind:'perfboard',rows:10,columns:15,origin:[40,0,0]}],placements:[],wires:[]};
 let instId=$state(''),anchorPin=$state(''),boardId=$state('BB1'),row=$state(2),column=$state(2),rotation=$state<0|90|180|270>(0),side=$state<'top'|'bottom'>('top'),source=$state<'pins'|'footprint'>('pins');
 let chosen=$derived(project.instances.find(i=>i.id===instId));
 let availablePins=$derived(project.components.find(c=>c.id===chosen?.component_id)?.pins??[]);
 function addMount(){try{const data=JSON.parse(recipe) as PrototypeRecipe;if(!chosen||!availablePins.some(p=>p.number===anchorPin))throw Error('Seleziona istanza e pin');const b=data.boards.find(b=>b.id===boardId);if(!b||!Number.isInteger(row)||!Number.isInteger(column)||row<0||column<0||row>=b.rows||column>=b.columns)throw Error('Basetta o foro inesistente');if(data.placements.some(p=>p.endpoint.instance_id===instId))throw Error('Rimuovere prima le associazioni manuali della stessa istanza');data.mounts=[...(data.mounts??[]).filter(m=>m.instance_id!==instId),{instance_id:instId,anchor:{board:boardId,row,column},anchor_pin:anchorPin,rotation,side,source}];recipe=JSON.stringify(data,null,2);error=''}catch(e){error=String(e)}}
 let recipe=$state(JSON.stringify(example,null,2));
 let erc=$state<ERCReport|null>(null),physical=$state<PrototypeReport|null>(null),checkedProject=$state.raw<Project|null>(null),checkedRecipe=$state(''),busy=$state(false),error=$state('');
 let current=$derived(checkedProject===project),currentPhysical=$derived(current&&checkedRecipe===recipe);
 async function verify(logicalOnly=false){if(busy)return;busy=true;error='';const snapshot=project,source=recipe;erc=null;physical=null;try{const logical=await api.erc(snapshot);if(project!==snapshot)return;erc=logical;checkedProject=snapshot;if(logicalOnly)return;const r=await api.prototypeCheck(snapshot,JSON.parse(source));if(project!==snapshot||recipe!==source)return;physical=r;checkedRecipe=source}catch(e){error=String(e)}finally{busy=false}}
 let routing=$state<PrototypeRoutingReport|null>(null),routeSource=$state(''),routeProject=$state.raw<Project|null>(null),routeFingerprint=$state(''),routeOptions=$state<PrototypeRoutingOptions>({}),allowPartial=$state(false);
 let maxWire=$state(250),maxNew=$state(200),padCapacity=$state(3),preferBridge=$state(true),suggestCuts=$state(false),wiredCuts=$state(false),maxCuts=$state(100);
 let routeCurrent=$derived(routeProject===project&&routeSource===recipe);
 async function suggestRoutes(){if(busy)return;busy=true;error='';routing=null;allowPartial=false;const snapshot=project,source=recipe,fingerprint=JSON.stringify(project);const options:PrototypeRoutingOptions={max_wire_length:maxWire,max_new_wires:maxNew,solder_pad_capacity:padCapacity,prefer_solder_bridges:preferBridge,suggest_strip_cuts:suggestCuts,allow_wired_strip_cuts:wiredCuts,max_new_cuts:maxCuts};try{const result=await api.prototypeRoute(snapshot,JSON.parse(source),options);if(project!==snapshot||recipe!==source||JSON.stringify(project)!==fingerprint)return;routing=result;routeProject=snapshot;routeSource=source;routeFingerprint=fingerprint;routeOptions=options}catch(e){error=String(e)}finally{busy=false}}
 async function applyRoutes(){if(busy||!routing||!routeCurrent||routing.status==='blocked'||JSON.stringify(project)!==routeFingerprint||routing.status==='partial'&&!allowPartial)return;busy=true;error='';const snapshot=project,source=recipe,fingerprint=JSON.stringify(project),token=routing.approval_token;try{const approved=await api.prototypeApprove(snapshot,JSON.parse(source),routeOptions,token,allowPartial);if(project!==snapshot||recipe!==source||JSON.stringify(project)!==fingerprint){error='Progetto o ricetta modificati: ricalcolare';return}recipe=JSON.stringify(approved.recipe,null,2);routing=null;physical=null}catch(e){error=String(e)}finally{busy=false}}
 async function importRecipe(event:Event){const target=event.currentTarget as HTMLInputElement;const file=target.files?.[0];if(!file)return;try{if(file.size>500000)throw Error('Ricetta troppo grande');const obj=JSON.parse(await file.text());recipe=JSON.stringify(obj,null,2);error=''}catch(e){error=String(e)}finally{target.value=''}}
 function saveRecipe(){try{const data=JSON.stringify(JSON.parse(recipe),null,2);const url=URL.createObjectURL(new Blob([data],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='prototype-recipe.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){error=String(e)}}
</script>
<Panel title="ERC e prototipazione multi-basetta" subtitle="Una netlist · più breadboard, millefori e stripboard">
 <p class="muted">Ricetta fisica separata dal progetto: salva il JSON insieme al progetto. Gruppi conduttivi reali, coordinate zero-based (riga, colonna). Il controllo geometrico è nominale e separato dalla continuità; non simula saldatura o alimentazione.</p>
 <details><summary>Identificativi dei pin da usare nella ricetta</summary>
 {#each project.instances as inst (inst.id)}
 <p><b>{inst.label}</b> <code>{inst.id}</code> — {project.components.find(c=>c.id===inst.component_id)?.pins.map(p=>`${p.number}: ${p.name}`).join(', ')}</p>
 {/each}</details>
 <details><summary>Posiziona o aggiorna un componente THT</summary>
 <p>Indica il pin di ancoraggio e il foro. I restanti terminali vengono ricavati dalle coordinate del componente o del footprint importato. Per SMD usare un adattatore con pin THT esplicitamente definiti.</p>
 <div class="row"><label>Istanza<select bind:value={instId} onchange={()=>anchorPin=''}><option value="">Seleziona</option>{#each project.instances as i}<option value={i.id}>{i.label}</option>{/each}</select></label><label>Pin<select bind:value={anchorPin}><option value="">Seleziona</option>{#each availablePins as p}<option value={p.number}>{p.number}</option>{/each}</select></label></div>
 <div class="row"><label>ID basetta<input bind:value={boardId}/></label><label>Riga<input type="number" min="0" max="99" bind:value={row}/></label><label>Colonna<input type="number" min="0" max="99" bind:value={column}/></label></div>
 <div class="row"><label>Rotazione<select bind:value={rotation}>{#each [0,90,180,270] as a}<option value={a}>{a}°</option>{/each}</select></label><label>Lato<select bind:value={side}><option value="top">Superiore</option><option value="bottom">Inferiore</option></select></label><label>Geometria<select bind:value={source}><option value="pins">Coordinate pin THT dichiarate</option><option value="footprint">Footprint KiCad THT</option></select></label></div>
 <button onclick={addMount}>Inserisci / aggiorna nella ricetta</button>
 </details>
 <label>Ricetta JSON<textarea rows="14" bind:value={recipe} spellcheck="false"></textarea></label>
 <div class="row"><button disabled={busy} onclick={()=>verify()}>Verifica ERC e continuità</button><button disabled={busy} onclick={()=>verify(true)}>Solo ERC</button><button onclick={saveRecipe}>Salva ricetta JSON</button><label>Importa ricetta<input type="file" accept=".json,application/json" onchange={importRecipe}/></label></div>
 <details><summary>Proposta automatica di collegamenti e tagli</summary>
 <p>Anteprima non distruttiva: conserva i collegamenti esistenti. Lunghezza minima fra terminali, non un percorso reale. Verificare sempre accessibilità, saldabilità ed ERC.</p>
 <div class="row"><label>Limite lunghezza nominale (mm)<input type="number" min="1" max="2000" bind:value={maxWire}/></label><label>Nuovi collegamenti max<input type="number" min="0" max="800" bind:value={maxNew}/></label><label>Usi nominali per piazzola saldabile<input type="number" min="2" max="4" bind:value={padCapacity}/></label></div>
 <label><input type="checkbox" bind:checked={preferBridge}/>Preferisci ponti di stagno tra fori adiacenti</label>
 <label><input type="checkbox" bind:checked={suggestCuts}/>Proponi tagli stripboard</label>
 {#if suggestCuts}<label><input type="checkbox" bind:checked={wiredCuts}/>Consenti proposte anche su stripboard già cablate (conserva fili e tagli esistenti)</label><label>Numero massimo nuovi tagli<input type="number" min="0" max="5000" bind:value={maxCuts}/></label>{/if}
 <button disabled={busy} onclick={suggestRoutes}>Calcola proposta senza applicare</button>
 {#if routing&&routeCurrent}
 <h3>Proposta: {routing.status==='complete'?'continuità nominale completa':routing.status==='partial'?'parziale':'bloccata'}</h3>
 <p>{routing.added.length} nuovi collegamenti · {routing.cuts_added.length} tagli proposti</p>
 {#each routing.diagnostics as d}<p><b>{d.code}</b> — {d.message}</p>{/each}
 {#each routing.cuts_added as c}<p>Taglio {c.board}: riga {c.row}, tra colonne {c.column} e {c.column+1}</p>{/each}
 {#each routing.added as a}<p><b>{a.net_id}</b> — {a.wire.kind}: {a.wire.first.board} ({a.wire.first.row},{a.wire.first.column}) → {a.wire.second.board} ({a.wire.second.row},{a.wire.second.column}) · {a.straight_mm} mm nominali</p>{/each}
 {#if routing.status!=='blocked'}<PrototypeGeometry geometry={routing.after.geometry} recipe={routing.recipe}/>{/if}
 {#if routing.status==='partial'}<label><input type="checkbox" bind:checked={allowPartial}/>Accetto espressamente la proposta parziale (reti ancora aperte)</label>{/if}
 <button disabled={busy||routing.status==='blocked'||(routing.status==='partial'&&!allowPartial)||(!routing.added.length&&!routing.cuts_added.length)} onclick={applyRoutes}>Verifica e approva proposta per la ricetta locale</button>
 <small>{routing.note}</small>
 {:else if routing}<p>Proposta non più attuale: ricalcolare.</p>{/if}
 </details>
 {#if error}<p class="error" role="alert">{error}</p>{/if}
 {#if erc&&current}<h3>ERC: {erc.error_count} errori · {erc.warning_count} avvisi</h3>{#each erc.issues as i}<p class:error={i.severity==='error'}><b>{i.code}</b> — {i.message}</p>{/each}<small>{erc.note}</small>{/if}
 {#if physical&&currentPhysical}<h3>Continuità: {physical.complete?'completa nominalmente':'incompleta o incompatibile'}</h3><p>{physical.boards} basette · {physical.placed_pins} pin assegnati · {physical.wires.length} collegamenti manuali</p>{#each physical.nets as n}<p>{n.name}: {n.connected?'connessa':`${n.groups} gruppi, ${n.missing.length} pin mancanti`}</p>{/each}{#each physical.issues as i}<p class:error={i.severity==='error'}><b>{i.code}</b> — {i.message}</p>{/each}<small>{physical.note}</small>{#if physical.geometry}<PrototypeGeometry geometry={physical.geometry} recipe={JSON.parse(recipe)}/>{/if}{:else if physical}<p class="muted">Ricetta o progetto modificati: ripetere il controllo.</p>{/if}
</Panel>
<style>textarea{width:100%;font-family:monospace;box-sizing:border-box}code{overflow-wrap:anywhere}p{overflow-wrap:anywhere}</style>
