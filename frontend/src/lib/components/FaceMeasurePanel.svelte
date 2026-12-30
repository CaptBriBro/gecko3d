<script lang="ts">
 import type {Project} from '$lib/models/project';
 import {api,type FaceMeasureResult} from '$lib/services/api';
 let {project,selected}:{project:Project;selected:string}=$props();
 let other=$state(''),result=$state<FaceMeasureResult|null>(null),base=$state.raw<Project|null>(null),first=$state(-1),second=$state(-1),busy=$state(false),error=$state('');
 let valid=$derived(result&&base===project&&result.object_id===selected&&result.other_id===(other||null));
 let angle=$derived(valid?result?.angles.find(a=>a.first_index===first&&a.second_index===second||!other&&a.first_index===second&&a.second_index===first):null);
 async function measure(){if(!selected||busy)return;busy=true;error='';result=null;const snapshot=project,id=selected,b=other;try{const r=await api.measureFaces(snapshot.cad_objects,id,b||undefined);if(snapshot!==project||id!==selected||b!==other)throw Error('Selezione cambiata.');base=snapshot;result=r;first=r.faces[0]?.index??-1;second=(r.other_faces??r.faces)[other?0:1]?.index??-1}catch(e){error=String(e)}finally{busy=false}}
</script>
<p class="muted">Facce piane B-rep del solido selezionato. Gli indici valgono solo per la geometria corrente.</p>
<label>Secondo corpo (facoltativo)<select bind:value={other}><option value="">Stesso corpo</option>{#each project.cad_objects.filter(o=>o.id!==selected&&o.type!=='line') as o}<option value={o.id}>{o.name}</option>{/each}</select></label>
<button disabled={busy||!selected||other===selected} onclick={measure}>{busy?'Calcolo…':'Misura'}</button>
{#if error}<p class="error">{error}</p>{/if}
{#if valid&&result}<label>Prima faccia<select bind:value={first}>{#each result.faces as f}<option value={f.index}>F{f.index+1} · {f.area_mm2.toFixed(2)} mm² · N ({f.normal.map(n=>n.toFixed(2)).join(', ')})</option>{/each}</select></label><label>Seconda faccia<select bind:value={second}>{#each result.other_faces??result.faces as f}<option value={f.index}>F{f.index+1} · {f.area_mm2.toFixed(2)} mm² · N ({f.normal.map(n=>n.toFixed(2)).join(', ')})</option>{/each}</select></label>{#if angle}<p>Angolo normali: {angle.normal_angle_deg.toFixed(2)}° · Angolo piani: {angle.plane_angle_deg.toFixed(2)}°</p>{:else}<p class="muted">Seleziona due facce distinte.</p>{/if}{/if}
