<script lang="ts">
 import type {Feature,AdvancedFeature,SketchSection,Vec3} from '$lib/models/parametric';
 import SectionEditor from './SectionEditor.svelte';
 import DimensionInput from './DimensionInput.svelte';
 let {feature,onChange}:{feature:Feature & Exclude<AdvancedFeature,{kind:'feature_pattern'}>;onChange:(f:Feature)=>void}=$props();
 function patch(key:string,value:unknown){onChange({...feature,[key]:value} as Feature)}
 function sectionAt(i:number,s:SketchSection){if('sections' in feature)patch('sections',feature.sections.map((x,j)=>i===j?s:x))}
 function axis(key:'axis_start'|'axis_end',i:number,v:number){if('axis_start' in feature){const a=[...feature[key]] as Vec3;a[i]=v;patch(key,a)}}
</script>
{#if feature.kind==='shell'}
 <DimensionInput label="Spessore parete mm" min={.001} value={feature.thickness} onChange={v=>patch('thickness',v)}/>
 <DimensionInput label="Profondità svuotamento mm (0 = auto)" min={0} value={feature.depth??0} onChange={v=>patch('depth',v>0?v:null)}/>
 <label>Normale apertura locale<select value={feature.opening} onchange={e=>patch('opening',e.currentTarget.value)}>{#each ['+X','-X','+Y','-Y','+Z','-Z'] as d}<option value={d}>{d}</option>{/each}</select></label>
{:else if 'sections' in feature}
 {#each feature.sections as section,i}<details open={i===0}><summary>Sezione {i+1}</summary><SectionEditor {section} onChange={s=>sectionAt(i,s)}/><button disabled={feature.sections.length<=2} onclick={()=>{'sections' in feature&&patch('sections',feature.sections.filter((_,j)=>i!==j))}}>Rimuovi sezione</button></details>{/each}
 <button disabled={feature.sections.length>=8} onclick={()=>{if('sections' in feature){const s=feature.sections[feature.sections.length-1];const origin:Vec3=[s.plane.origin[0]+s.plane.normal[0]*5,s.plane.origin[1]+s.plane.normal[1]*5,s.plane.origin[2]+s.plane.normal[2]*5];patch('sections',[...feature.sections,{...s,plane:{...s.plane,origin}}])}}}>+ Sezione</button>
 <label><input type="checkbox" checked={feature.ruled} onchange={e=>patch('ruled',e.currentTarget.checked)}/> Loft rigato</label>
{:else}
 {#if 'face_reference' in feature && feature.face_reference}
  <p class="muted">Riferimento associativo alla faccia salvato. Il piano viene risolto dal backend; non modificabile qui.</p>
  <SectionEditor section={feature.section} onChange={s=>patch('section',s)} fixedPlane={true}/>
 {:else}
  <SectionEditor section={feature.section} onChange={s=>patch('section',s)}/>
 {/if}
 {#if 'axis_start' in feature}
  {#each ['axis_start','axis_end'] as key}<div class="fields">{#each ['X','Y','Z'] as label,i}<DimensionInput label={`${key==='axis_start'?'Inizio asse':'Fine asse'} ${label}`} value={feature[key as 'axis_start'|'axis_end'][i]} onChange={v=>axis(key as 'axis_start'|'axis_end',i,v)}/>{/each}</div>{/each}
  <DimensionInput label="Angolo °" min={.001} max={360} value={feature.angle} onChange={v=>patch('angle',v)}/>
 {:else if 'path' in feature}
  <p class="muted">Il primo punto coincide con l'origine del piano; il primo tratto è normale al profilo.</p>
  {#each feature.path as point,i}<div class="fields">{#each ['X','Y','Z'] as a,j}<DimensionInput label={`Punto ${i+1} ${a}`} value={point[j]} onChange={v=>{if('path' in feature)patch('path',feature.path.map((p,k)=>k===i?p.map((x,l)=>l===j?v:x):p))}}/>{/each}<button disabled={feature.path.length<=2} onclick={()=>{'path' in feature&&patch('path',feature.path.filter((_,k)=>k!==i))}}>Rimuovi</button></div>{/each}
  <button disabled={feature.path.length>=32} onclick={()=>{if('path' in feature){const last=feature.path[feature.path.length-1];patch('path',[...feature.path,[last[0]+5,last[1],last[2]]])}}}>+ Punto</button>
 {:else if 'mode' in feature}
  <DimensionInput label="Altezza mm" min={.001} value={feature.height} onChange={v=>patch('height',v)}/>
  <label>Tipo<select value={feature.mode} onchange={e=>{if('mode' in feature)onChange({...feature,mode:e.currentTarget.value,count:e.currentTarget.value==='mirror'?2:feature.count} as Feature)}}><option value="linear">Lineare</option><option value="circular">Circolare</option><option value="mirror">Specchio</option></select></label>
  {#each ['X','Y','Z'] as a,i}<DimensionInput label={`Vettore ${a}`} value={feature.vector[i]} onChange={v=>{'vector' in feature&&patch('vector',feature.vector.map((x,j)=>i===j?v:x))}}/>{/each}
  {#if feature.mode!=='linear'}{#each ['X','Y','Z'] as a,i}<DimensionInput label={`Origine ${a}`} value={feature.origin[i]} onChange={v=>{'origin' in feature&&patch('origin',feature.origin.map((x,j)=>i===j?v:x))}}/>{/each}{/if}
  {#if feature.mode!=='mirror'}<DimensionInput label="Numero totale" min={2} max={32} step={1} value={feature.count} onChange={v=>patch('count',v)}/>{/if}
  {#if feature.mode==='circular'}<DimensionInput label="Passo angolare °" min={.001} max={359} value={feature.angle_step} onChange={v=>patch('angle_step',v)}/>{/if}
 {:else}<DimensionInput label="Altezza mm" min={.001} value={feature.height} onChange={v=>patch('height',v)}/>{/if}
{/if}
<p class="muted">Il backend verifica profilo, orientamento, intersezione e validità del solido. Per le estrusioni con riferimento salvato il piano è ricalcolato dal B-rep.</p>
