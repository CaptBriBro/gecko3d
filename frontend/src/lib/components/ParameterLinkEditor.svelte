<script lang="ts">
 import type {Project} from '$lib/models/project';
 import type {AssemblyInstance,AssemblyCommand,FormulaSource,ElectronicDimension,ParameterLink} from '$lib/models/assemblyClasses';
 let {project,instance,busy,onCommand}:{project:Project;instance:AssemblyInstance;busy:boolean;onCommand:(command:AssemblyCommand)=>void|Promise<void>}=$props();
 let target=$state(''),sourceKey=$state(''),sourceParam=$state(''),scaleText=$state('1'),offsetText=$state('0');
 let mode=$state<'affine'|'formula'>('affine'), expression=$state('a + b'), alias=$state('a');
 let formulaSources=$state<Record<string,FormulaSource>>({});
 let electronicKey=$state(''), dimension=$state<ElectronicDimension>('width');
 let electronic=$derived(project.instances.find(i=>i.id===electronicKey));
 let component=$derived(project.components.find(c=>c.id===electronic?.component_id));
 let validAlias=$derived(/^[A-Za-z][A-Za-z0-9_]{0,79}$/.test(alias)&&!Object.hasOwn(formulaSources,alias)&&Object.keys(formulaSources).length<16);
 function addElectronic(){if(validAlias&&electronic&&component?.verified)formulaSources={...formulaSources,[alias]:{electronic_instance:electronic.id,dimension}}}
 function electronicComponent(id:string){return project.components.find(c=>c.id===project.instances.find(i=>i.id===id)?.component_id)}
 function validSource(ref:FormulaSource){return 'electronic_instance' in ref ? !!electronicComponent(ref.electronic_instance)?.verified : sources.some(i=>i.id===ref.source_instance&&typeof i.values[ref.source_parameter]==='number')}
 function stale(ref:FormulaSource){if(!('electronic_instance' in ref))return false;const c=electronicComponent(ref.electronic_instance);return !c?.verified||c.id!==ref.component_id||c[ref.dimension]!==ref.captured_value}
 let links=$derived(instance.parameter_links??{});
 let hasElectronic=$derived(Object.values(links).some(link=>'expression' in link&&Object.values(link.sources).some(ref=>'electronic_instance' in ref)));
 let definition=$derived(project.cad_assembly_templates?.find(d=>d.id===instance.template_id));
 let targets=$derived(Object.keys(instance.values).filter(k=>typeof instance.values[k]==='number'&&!definition?.formulas?.[k]&&!links[k]));
 let sources=$derived((project.cad_assembly_instances??[]).filter(i=>i.id!==instance.id));
 let source=$derived(sources.find(i=>i.id===sourceKey));
 let sourceParams=$derived(Object.keys(source?.values??{}).filter(k=>typeof source?.values[k]==='number'));
 let scale=$derived(Number(scaleText)),offset=$derived(Number(offsetText));
 let valid=$derived(targets.includes(target)&&!!source&&sourceParams.includes(sourceParam)&&!!scaleText.trim()&&!!offsetText.trim()&&Number.isFinite(scale)&&Number.isFinite(offset)&&Math.abs(scale)<=1e6&&Math.abs(offset)<=1e9);
 function sourceLabel(ref:FormulaSource){if('electronic_instance' in ref)return `${project.instances.find(i=>i.id===ref.electronic_instance)?.label??ref.electronic_instance}.${ref.dimension}${ref.captured_value===undefined?'':` = ${ref.captured_value} mm${stale(ref)?' (OBSOLETO)':''}`}`;return `${(project.cad_assembly_instances??[]).find(i=>i.id===ref.source_instance)?.name??ref.source_instance}.${ref.source_parameter}`}
 function describe(link:ParameterLink){return 'expression' in link ? `${link.expression} (${Object.entries(link.sources).map(([k,v])=>`${k}=${sourceLabel(v)}`).join(', ')})` : `${sourceLabel(link)} × ${link.scale} + ${link.offset}`}
 let canAddSource=$derived(!!source&&sourceParams.includes(sourceParam)&&/^[A-Za-z][A-Za-z0-9_]{0,79}$/.test(alias)&&!Object.hasOwn(formulaSources,alias)&&Object.keys(formulaSources).length<16);
 let validFormula=$derived(targets.includes(target)&&expression.trim().length>0&&expression.length<=200&&Object.values(formulaSources).length>0&&Object.values(formulaSources).every(validSource));
 function addSource(){if(canAddSource&&source)formulaSources={...formulaSources,[alias]:{source_instance:source.id,source_parameter:sourceParam}}}
 function removeSource(key:string){formulaSources=Object.fromEntries(Object.entries(formulaSources).filter(([k])=>k!==key))}
 function addFormula(){if(validFormula)void onCommand({kind:'assembly_parameter_link',instance:instance.id,parameter:target,link:{expression,sources:formulaSources}})}
 function add(){if(valid&&source)void onCommand({kind:'assembly_parameter_link',instance:instance.id,parameter:target,link:{source_instance:source.id,source_parameter:sourceParam,scale,offset}})}
</script>
<details>
 <summary>Collegamenti parametrici fra istanze</summary>
 <p class="muted">Destinazione = sorgente × fattore + offset. La rigenerazione coordinata avviene nel backend. Verifica unità e compatibilità delle quote; non sono convertite automaticamente.</p>
 {#each Object.entries(links) as [key,link] (key)}
  <div class="link"><span>{key} = {instance.values[key]} · {describe(link)}</span><button disabled={busy} onclick={()=>onCommand({kind:'assembly_parameter_unlink',instance:instance.id,parameter:key})}>Scollega quota</button></div>
 {/each}
 {#if hasElectronic}<button disabled={busy} onclick={()=>onCommand({kind:'assembly_electronic_refresh'})}>Aggiorna tutte le quote CAD/ECAD</button>{/if}
 <label>Quota destinazione<select bind:value={target}><option value="">Seleziona</option>{#each targets as key}<option value={key}>{key}</option>{/each}</select></label>
 <label>Tipo di collegamento<select bind:value={mode}><option value="affine">Affine</option><option value="formula">Formula multisorgente</option></select></label>
 <label>Istanza sorgente<select value={sourceKey} onchange={e=>{sourceKey=e.currentTarget.value;sourceParam=''}}><option value="">Seleziona</option>{#each sources as i}<option value={i.id}>{i.name}</option>{/each}</select></label>
 <label>Quota sorgente<select bind:value={sourceParam}><option value="">Seleziona</option>{#each sourceParams as key}<option value={key}>{key} ({source?.values[key]})</option>{/each}</select></label>
 {#if mode==='affine'}
 <label>Fattore<input inputmode="decimal" bind:value={scaleText}/></label>
 <label>Offset<input inputmode="decimal" bind:value={offsetText}/></label>
 <button disabled={busy||!valid} onclick={add}>Collega e rigenera</button>
 {:else}
 <label>Alias della sorgente<input bind:value={alias} maxlength="80"/></label>
 <button disabled={busy||!canAddSource} onclick={addSource}>Aggiungi sorgente CAD</button>
 <label>Istanza elettronica confermata<select bind:value={electronicKey}><option value="">Seleziona</option>{#each project.instances.filter(i=>project.components.some(c=>c.id===i.component_id&&c.verified)) as i}<option value={i.id}>{i.label}</option>{/each}</select></label>
 <label>Quota nominale locale (mm)<select bind:value={dimension}><option value="width">Larghezza</option><option value="length">Lunghezza</option><option value="height">Altezza</option><option value="pcb_thickness">Spessore PCB</option></select></label>
 <button disabled={busy||!validAlias||!component?.verified} onclick={addElectronic}>Aggiungi sorgente ECAD</button>
 {#each Object.entries(formulaSources) as [key,ref] (key)}
  <div class="link"><span>{key} = {sourceLabel(ref)}</span><button disabled={busy} onclick={()=>removeSource(key)}>Rimuovi alias</button></div>
 {/each}
 <label>Formula (+ − × ÷: usare + - * /)<input bind:value={expression} maxlength="200"/></label>
 <button disabled={busy||!validFormula} onclick={addFormula}>Collega formula e rigenera</button>
 <p class="muted">Il backend valida gli alias, i cicli e la geometria. Non eseguire codice nelle formule.</p>
 {/if}
 <p class="muted">Per modificare una quota collegata usa la sorgente. Scollegando si mantiene il valore corrente; la copia di un'istanza rimane indipendente.</p>
</details>
<style>.link{display:flex;flex-direction:column;gap:4px;padding:5px 0;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}</style>
