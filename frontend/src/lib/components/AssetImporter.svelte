<script lang="ts">
 import {api} from '$lib/services/api';import type {Component} from '$lib/models/project';import type {Footprint,StepReference} from '$lib/models/assets';import FootprintPreview from './FootprintPreview.svelte';
 let {component,onChange}:{component:Component;onChange:(c:Component)=>void}=$props();
 let footprint=$state<Footprint|null>(null),step=$state<StepReference|null>(null),rotation=$state(0),busy=$state(false),message=$state(''),error=$state(''),file=$state<File|null>(null);
 async function run<T>(work:()=>Promise<T>,done:(r:T)=>void){busy=true;error='';message='';try{done(await work())}catch(e){error=String(e)}finally{busy=false}}
 function uploadFootprint(e:Event){const f=(e.currentTarget as HTMLInputElement).files?.[0];if(f)void run(()=>api.importFootprint(f),r=>footprint=r)}
 function uploadStep(e:Event){file=(e.currentTarget as HTMLInputElement).files?.[0]??null;step=null}
 function inspectStep(){if(file)void run(()=>api.importStep(file!,rotation),r=>step=r)}
 function applyFootprint(){if(footprint)void run(()=>api.applyFootprint(component,footprint!),r=>{onChange(r);footprint=null;message='Footprint associato; verifica la funzione dei pin e l’origine.'})}
 function applyStep(){if(step)void run(()=>api.applyStep(component,step!),r=>{onChange(r);step=null;message='STEP associato. Verifica orientamento e posizione dei connettori.'})}
</script>
<h3>Footprint KiCad</h3>
<label class="upload">Importa .kicad_mod<input type="file" accept=".kicad_mod" onchange={uploadFootprint} disabled={busy}/></label>
{#if footprint}<FootprintPreview {footprint}/>{#each footprint.warnings as w}<p class="warning">{w}</p>{/each}<button class="primary" disabled={busy} onclick={applyFootprint}>Associa pad per numero</button>{:else if component.footprint}<FootprintPreview footprint={component.footprint}/><button onclick={()=>onChange({...component,footprint:null,verified:false})}>Scollega footprint (conserva pin)</button>{/if}
<h3>Modello meccanico STEP</h3>
<label class="upload">Carica modello .step / .stp<input type="file" accept=".step,.stp" onchange={uploadStep} disabled={busy}/></label>
<div class="row"><label>Rotazione iniziale Z<select bind:value={rotation} disabled={busy}>{#each [0,90,180,270] as a}<option value={a}>{a}°</option>{/each}</select></label><button disabled={!file||busy} onclick={inspectStep}>Analizza STEP</button></div>
{#if step}<p><b>{step.filename}</b> · {step.solids} solidi</p><p>{step.width.toFixed(3)} × {step.length.toFixed(3)} × {step.height.toFixed(3)} mm</p><button class="primary" disabled={busy} onclick={applyStep}>Associa modello al componente</button>{:else if component.step_model}<p>{component.step_model.filename} · {component.step_model.solids} solidi</p><button onclick={()=>onChange({...component,step_model:null,package_recipe:null,verified:false})}>Scollega STEP</button>{/if}
<p class="muted">Normalizzazione STEP: centro XY, fondo Z=0, rotazione indicata. Non vengono caricati percorsi esterni KiCad. Dimensioni, origine, allineamento pin e porte devono essere controllati; le dimensioni del componente possono aumentare.</p>
{#if busy}<p class="muted">Analisi in corso…</p>{/if}{#if error}<p class="error">{error}</p>{/if}{#if message}<p class="muted">{message}</p>{/if}
