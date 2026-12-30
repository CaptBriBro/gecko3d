<script lang="ts">
 import type {Project,Vec3} from '$lib/models/project';
 import type {AnchorPoint,AssemblyCommand,AssemblyDefinition,AssemblyInstance} from '$lib/models/assemblyClasses';
 let {project,definition,instance,busy,onCommand}:{project:Project;definition?:AssemblyDefinition;instance?:AssemblyInstance;busy:boolean;onCommand:(c:AssemblyCommand)=>Promise<void>}=$props();
 let name=$state(''),point=$state<AnchorPoint>(['0','0','0']),parent=$state(''),own=$state(''),target=$state(''),offset=$state<Vec3>([0,0,0]);
 let nestAxis=$state<'x'|'y'>('x');
 let moduleAxis=$state<'x'|'y'|'z'>('z'),keyMode=$state(false),lowerIndex=$state(0),upperIndex=$state(0),adapterText=$state('{"lower_diameter":14,"upper_diameter":16,"bore":9,"lower_insert":2,"upper_insert":2,"bridge_height":5}'),error=$state('');
 const modules=['modular_nest','box_closure','modular_outworld','tower_nest'];
 function connectModule(){error='';try{const adapter=moduleAxis==='z'?JSON.parse(adapterText):undefined;if(moduleAxis==='z'&&(!adapter||typeof adapter!=='object'||Array.isArray(adapter)))throw Error('Oggetto JSON raccordo richiesto');void onCommand({kind:'assembly_module_mate',instance:instance!.id,parent,mode:moduleAxis==='z'?'vertical':keyMode?'key':'rail',axis:moduleAxis,...(moduleAxis==='z'?{adapter,lower_index:lowerIndex,upper_index:upperIndex}:{})})}catch(e){error=String(e)}}

 let ownDef=$derived(project.cad_assembly_templates?.find(d=>d.id===instance?.template_id));
 let candidates=$derived((project.cad_assembly_instances??[]).filter(i=>i.id!==instance?.id&&!i.revolute));
 let parentDef=$derived(project.cad_assembly_templates?.find(d=>d.id===candidates.find(i=>i.id===parent)?.template_id));
 $effect(()=>{parent=instance?.parent??'';const m=instance?.mate;if(m&&'axis' in m){if('mode' in m){moduleAxis=m.axis;keyMode=m.mode==='key';lowerIndex=m.lower_index;upperIndex=m.upper_index;if(m.adapter)adapterText=JSON.stringify(m.adapter,null,2)}else nestAxis=m.axis;own='';target='';offset=[0,0,0]}else{own=m?.own??'';target=m?.target??'';offset=m?[...m.offset]:[0,0,0]}});
</script>
<details><summary>Punti di aggancio parametrici</summary>
 {#if definition}<p>Classe: {definition.name}. Coordinate locali in mm, numeri o formule (es. m1_width / 2).</p>
 {#each Object.entries(definition.anchors??{}) as [key,a]}<p>{key}: {a.point.join(', ')}</p>{/each}
 <label>Nome del nuovo punto<input bind:value={name} placeholder="mount"/></label>
 {#each ['X','Y','Z'] as axis,j}<label>{axis}<input bind:value={point[j]}/></label>{/each}
 <button disabled={busy||!name.trim()} onclick={()=>onCommand({kind:'assembly_anchor_define',template:definition!.id,name,point})}>Salva punto nella classe</button>{/if}
 {#if instance&&!instance.revolute&&!instance.slider}<p>Istanza: {instance.name}. Allineamento per traslazione, non orientamento.</p>
 {#if instance.mate}<p>Vincolo attivo: {'axis' in instance.mate?`Innesto modulo asse ${instance.mate.axis.toUpperCase()}`:`${instance.mate.own} → ${instance.mate.target}`}</p><button disabled={busy} onclick={()=>onCommand({kind:'assembly_anchor_release',instance:instance!.id})}>Rimuovi aggancio</button>{/if}
 <label>Gruppo di riferimento<select bind:value={parent} onchange={()=>target=''}><option value="">Seleziona</option>{#each candidates as i}<option value={i.id}>{i.name}</option>{/each}</select></label>
 {#if ownDef?.recipe.kind==='modular_nest'&&parentDef?.recipe.kind==='modular_nest'}
 <label>Innesto tra moduli<select bind:value={nestAxis}><option value="x">Destra → sinistra (+X)</option><option value="y">Sopra → sotto (+Y)</option></select></label>
 <button disabled={busy||!parent||!!instance.parent} onclick={()=>onCommand({kind:'assembly_nest_mate',instance:instance!.id,parent,axis:nestAxis})}>Collega moduli e mantieni allineamento</button>
 <p>Albero di moduli in posa assembly, con un genitore per figlio. I controlli geometrici sono eseguiti dal backend.</p>
 {/if}
 {#if modules.includes(String(ownDef?.recipe.kind))&&modules.includes(String(parentDef?.recipe.kind))}
 <label>Connessione persistente XYZ<select bind:value={moduleAxis}><option value="x">Guide complementari +X</option><option value="y">Guide complementari +Y</option><option value="z">Raccordo passante +Z</option></select></label>
 {#if moduleAxis!=='z'}<label><input type="checkbox" bind:checked={keyMode}/> Due guide femmina + chiave removibile (formicai)</label>{/if}
 {#if moduleAxis==='z'}<label>Indice attacco superiore del genitore (da 0)<input type="number" min="0" max="7" step="1" bind:value={lowerIndex}/></label><label>Indice attacco inferiore del figlio (da 0)<input type="number" min="0" max="7" step="1" bind:value={upperIndex}/></label><label>Quote raccordo (JSON)<textarea rows="5" bind:value={adapterText}></textarea></label>{/if}
 <button disabled={busy||!parent||!!instance.parent} onclick={connectModule}>Crea connessione XYZ persistente</button>
 <p>Albero a traslazione, raccordo non portante. Per la torre inferiore rimuovi il tappo nella ricetta. Rotazioni arbitrarie non supportate.</p>
 {#if error}<p role="alert">{error}</p>{/if}
 {/if}
 <label>Punto mobile<select bind:value={own}><option value="">Seleziona</option>{#each Object.keys(ownDef?.anchors??{}) as key}<option value={key}>{key}</option>{/each}</select></label>
 <label>Punto fisso<select bind:value={target}><option value="">Seleziona</option>{#each Object.keys(parentDef?.anchors??{}) as key}<option value={key}>{key}</option>{/each}</select></label>
 {#each ['X','Y','Z'] as axis,j}<label>Offset {axis} (mm)<input type="number" step="any" bind:value={offset[j]}/></label>{/each}
 <button disabled={busy||!parent||!own||!target} onclick={()=>onCommand({kind:'assembly_anchor_mate',instance:instance!.id,parent,own,target,offset})}>Allinea e vincola</button>{/if}
</details>
