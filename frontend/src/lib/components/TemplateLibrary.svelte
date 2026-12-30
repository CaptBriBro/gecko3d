<script lang="ts">
 import FormulaEditor from '$lib/components/FormulaEditor.svelte';
 import InterferencePanel from '$lib/components/InterferencePanel.svelte';
 import type {InterferenceReport} from '$lib/models/interference';
 let report=$state<InterferenceReport|null>(null),formulas=$state<Record<string,string>>({});
 import {api,download} from '$lib/services/api';
 import type {Project,Vec3} from '$lib/models/project';
 import type {TemplateCommand,TemplateDefinition,TemplateValues} from '$lib/models/templates';
 import {readBinding} from '$lib/models/templates';
 let {project,selected,onApply}:{project:Project;selected:string;onApply:(p:Project,id:string)=>void}=$props();
 let className=$state('Supporto'),templateKey=$state(''),instanceName=$state(''),values=$state<TemplateValues>({}),instanceValues=$state<TemplateValues>({}),location=$state<Vec3>([0,0,0]),copyLocation=$state<Vec3>([0,0,0]),busy=$state(false),message=$state(''),custom=$state(false),bindingText=$state('');
 let definitions=$derived(project.cad_templates??[]),current=$derived(project.cad_objects.find(o=>o.id===selected)),definition=$derived(definitions.find(d=>d.id===templateKey)??definitions[0]),linked=$derived(definitions.find(d=>d.id===current?.template_id));
 $effect(()=>{const d=definition;values=d?Object.fromEntries(Object.entries(d.bindings).filter(([k])=>!d.formulas?.[k]).map(([k,p])=>[k,readBinding(d.body,p[0])??0])):{};});
 $effect(()=>{const d=linked,o=current;instanceValues=d&&o?Object.fromEntries(Object.entries(d.bindings).filter(([k])=>!d.formulas?.[k]).flatMap(([k,p])=>{const v=readBinding(o,p[0]);return v===undefined?[]:[[k,v]]})):{};copyLocation=o?[...o.position] as Vec3:[0,0,0]});
 async function execute(command:TemplateCommand){if(busy)return;busy=true;message='';report=null;try{const snapshot=project,r=await api.template(snapshot,command);if(project!==snapshot)throw Error('Progetto modificato durante il calcolo: ripeti.');onApply(r.project,r.selected);report=r.interference??null;message='Operazione completata. Salva il progetto per conservare le classi.'}catch(e){message=String(e)}finally{busy=false}}
 function define(){if(!current)return;try{execute({kind:'define',object_id:current.id,name:className,bindings:custom?JSON.parse(bindingText):null,formulas})}catch(e){message=String(e)}}
 async function importFile(e:Event){try{const f=(e.currentTarget as HTMLInputElement).files?.[0];if(!f)return;if(f.size>1000000)throw Error('File troppo grande');await execute({kind:'import',definition:JSON.parse(await f.text()) as TemplateDefinition})}catch(e){message=String(e)}}
 function exportDefinition(){if(definition)download(new Blob([JSON.stringify(definition,null,2)],{type:'application/json'}),definition.name+'.forma-class.json')}
 function python(){if(!definition)return;const args=Object.entries(values).map(([k,v])=>`${k}=${v}`).join(', ');return `${definition.name} = cad.template(${JSON.stringify(definition.name)})\npart = ${definition.name}(${args}${args?', ':''}location=(${location.join(', ')}))`}
</script>
<p class="muted">Una classe conserva la ricetta originale e le quote. Ogni istanza è un corpo indipendente, modificabile senza alterare le altre. Salva il progetto oppure esporta la definizione JSON per riutilizzarla altrove.</p>
<h3>Definisci classe dal corpo selezionato</h3>
<p>{current?.name??'Seleziona un corpo nella scena'}</p><label>Nome classe Python<input bind:value={className} placeholder="SupportoPCB"/></label>
<label class="check"><input type="checkbox" bind:checked={custom}/> Binding personalizzati (JSON)</label>{#if custom}<textarea aria-label="Binding JSON" bind:value={bindingText} placeholder={'{"larghezza":["timeline.profile.width"]}'}></textarea>{/if}
<FormulaEditor bind:formulas/><button disabled={busy||!current} onclick={define}>Salva come classe</button>
<h3>Libreria classi ({definitions.length})</h3>
<label>Importa definizione<input type="file" accept=".json,application/json" onchange={importFile} disabled={busy}/></label>
{#if definition}<label>Classe<select value={definition.id} onchange={e=>templateKey=e.currentTarget.value}>{#each definitions as d}<option value={d.id}>{d.name}</option>{/each}</select></label>
{#each Object.keys(definition.bindings) as k}{#if definition.formulas?.[k]}<p class="muted">{k} = {definition.formulas[k]}</p>{:else}<label title={definition.bindings[k].join(', ')}>{k}<input type="number" step="any" bind:value={values[k]}/></label>{/if}{/each}
<label>Nome istanza (opzionale)<input bind:value={instanceName}/></label><div class="fields">{#each ['X','Y','Z'] as axis,i}<label>{axis}<input type="number" step="any" bind:value={location[i]}/></label>{/each}</div>
<div class="row"><button class="primary" disabled={busy} onclick={()=>execute({kind:'instantiate',template:definition!.id,values,name:instanceName||null,location})}>Istanzia</button><button onclick={exportDefinition}>Esporta classe</button></div><details><summary>Equivalente Python</summary><pre>{python()}</pre></details>
{/if}
{#if linked&&current}<h3>Istanza: {current.name} · {linked.name}</h3>{#each Object.keys(linked.bindings) as k}{#if linked.formulas?.[k]}<p class="muted">{k} = {linked.formulas[k]} · {readBinding(current,linked.bindings[k][0])}</p>{:else if k in instanceValues}<label>{k}<input type="number" step="any" bind:value={instanceValues[k]}/></label>{:else}<p class="warning">Binding non disponibile: {k}</p>{/if}{/each}
<button disabled={busy} onclick={()=>execute({kind:'modify',object_id:current!.id,values:instanceValues})}>Applica quote all'istanza</button><div class="fields">{#each ['X','Y','Z'] as axis,i}<label>Copia {axis}<input type="number" step="any" bind:value={copyLocation[i]}/></label>{/each}</div><div class="row"><button disabled={busy} onclick={()=>execute({kind:'copy',object_id:current!.id,values:instanceValues,location:copyLocation})}>Copia istanza</button><button disabled={busy} onclick={()=>execute({kind:'detach',object_id:current!.id})}>Scollega classe</button></div>{/if}
{#if message}<p role="status">{message}</p>{/if}{#if report}<p class="muted">Verifica dell’ultima operazione:</p><InterferencePanel {report}/>{/if}
<p class="muted">Supporta solidi autonomi e timeline, anche singoli pezzi dei gruppi generati. Una definizione di quel pezzo non modifica il generatore originale. I gruppi completi e le sezioni dipendenti restano gestiti dalle ricette originali. Se un taglio usa un altro corpo, integralo prima nella timeline.</p>
