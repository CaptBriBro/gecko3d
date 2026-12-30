<script lang="ts">
 import type {Project,Vec3} from '$lib/models/project';
 import type {AssemblyInstance,AssemblyCommand} from '$lib/models/assemblyClasses';
 import InterferencePanel from './InterferencePanel.svelte';
 import type {SweepReport,InterferenceReport} from '$lib/models/interference';
 import {api} from '$lib/services/api';
 let {project,instance,busy,onCommand}:{project:Project;instance:AssemblyInstance;busy:boolean;onCommand:(c:AssemblyCommand)=>Promise<void>}=$props();
 let parent=$state(''),axis=$state('Z'),minimum=$state(0),maximum=$state(20),travel=$state(0),sweep=$state<SweepReport|null>(null),message=$state(''),scanning=$state(false),clearance=$state(0),report=$state<InterferenceReport|null>(null);
 $effect(()=>{const joint=instance.slider;parent=instance.parent??'';minimum=joint?.minimum??0;maximum=joint?.maximum??20;travel=joint?.travel??0;axis=joint?.axis[0]===1?'X':joint?.axis[1]===1?'Y':'Z';sweep=null;report=null});
 async function scan(){scanning=true;message='';try{const snapshot=project;const result=await api.sweep(snapshot,instance.id,5,clearance);if(snapshot!==project)throw Error('Progetto modificato durante la scansione');sweep=result}catch(e){message=String(e)}finally{scanning=false}}
 async function checkGap(){scanning=true;message='';try{const snapshot=project;const result=await api.clearance(snapshot,clearance,instance.members);if(snapshot!==project)throw Error('Progetto modificato');report=result}catch(e){message=String(e)}finally{scanning=false}}
 function define(){const vector:Vec3=axis==='X'?[1,0,0]:axis==='Y'?[0,1,0]:[0,0,1];void onCommand({kind:'assembly_slider_define',instance:instance.id,parent,axis:vector,minimum,maximum,travel:minimum})}
</script>
<details><summary>Giunto lineare · corsa controllata</summary>
 {#if instance.slider}<p>Asse: {instance.slider.axis.join(', ')} · corsa {instance.slider.minimum} … {instance.slider.maximum} mm</p>
 <label>Posizione lungo la guida (mm)<input type="range" min={instance.slider.minimum} max={instance.slider.maximum} step="0.1" bind:value={travel}/></label><p>{travel} mm</p>
 <button disabled={busy||scanning} onclick={()=>onCommand({kind:'assembly_slider_set',instance:instance.id,travel})}>Applica posizione</button>
 <label>Gioco minimo mm<input type="number" min="0" max="100" step=".05" bind:value={clearance}/></label><button disabled={busy||scanning} onclick={checkGap}>Controlla gioco attuale</button><InterferencePanel {report}/><button disabled={busy||scanning} onclick={scan}>Controlla 5 posizioni della corsa</button>
 <button disabled={busy||scanning} onclick={()=>onCommand({kind:'assembly_slider_release',instance:instance.id})}>Rimuovi vincolo lineare</button>
 {#if sweep}<p class="muted">Controllo discreto, non certifica l'intera traiettoria.</p>{#each sweep.samples as sample}<p>{sample.travel.toFixed(2)} mm: {sample.error??`${sample.report.issues.length} segnalazioni`}{sample.report.complete?'':' · verifica incompleta'}</p>{#each sample.report.issues as issue}<p class="warning">{issue.message}</p>{/each}{/each}{/if}
 {:else}<p class="muted">Scegli il gruppo fisso. La posizione corrente corrisponderà all'inizio della corsa.</p><label>Genitore<select bind:value={parent}><option value="">Seleziona</option>{#each (project.cad_assembly_instances??[]).filter(i=>i.id!==instance.id) as i}<option value={i.id}>{i.name}</option>{/each}</select></label>
 <label>Asse<select bind:value={axis}><option>X</option><option>Y</option><option>Z</option></select></label><div class="fields"><label>Minimo mm<input type="number" bind:value={minimum}/></label><label>Massimo mm<input type="number" bind:value={maximum}/></label></div><button disabled={busy||!parent||!(maximum>minimum)} onclick={define}>Crea vincolo</button>{/if}
 {#if message}<p role="status">{message}</p>{/if}
</details>
