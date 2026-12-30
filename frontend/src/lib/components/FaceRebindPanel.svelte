<script lang="ts">
 import type {Project,CadObject,Mesh} from '$lib/models/project';
 import type {FaceHit} from '$lib/models/face';
 import type {MechanicalResult} from '$lib/models/mechanical';
 import {api} from '$lib/services/api';
 import Viewport from './Viewport.svelte';
 let {project,onApply}:{project:Project;onApply:(objects:CadObject[],ids:string[])=>void}=$props();
 let objectId=$state(''),featureId=$state(''),busy=$state(false),error=$state('');
 let body=$derived(project.cad_objects.find(o=>o.id===objectId));
 let features=$derived((body?.timeline?.features??[]).filter(f=>f.enabled&&(f.kind==='oriented_extrude_add'||f.kind==='oriented_extrude_cut')&&f.face_reference));
 let key=$derived(JSON.stringify([objectId,featureId]));
 let source=$state.raw<Project|null>(null),stamp=$state(''),prefix=$state<Mesh[]>([]),hit=$state<FaceHit|null>(null),result=$state<MechanicalResult|null>(null),after=$state<Mesh[]>([]);
 let valid=$derived(source===project&&stamp===key&&prefix.length>0);
 function reset(){source=null;prefix=[];hit=null;result=null;after=[];error='';}
 async function load(){
  if(busy||!features.some(f=>f.id===featureId))return;
  reset();busy=true;const snapshot=project,signature=key;
  try{const r=await api.previewFaceRebind(snapshot,objectId,featureId);if(r.errors.length||!r.meshes.length)throw Error(r.errors.join(' · ')||'Prefisso vuoto');if(snapshot!==project||signature!==key)throw Error('Progetto o selezione modificati');prefix=r.meshes;source=snapshot;stamp=signature;}catch(e){error=String(e)}finally{busy=false}
 }
 function choose(h:FaceHit){if(!valid||busy||h.id!==objectId)return;hit=h;result=null;after=[];error='';}
 async function calculate(){
  if(!valid||!hit||busy)return;
  busy=true;result=null;after=[];error='';const snapshot=project,signature=key,pick=$state.snapshot(hit);
  try{const r=await api.mechanical(snapshot,{kind:'face_rebind',object_id:objectId,feature_id:featureId,face:{point:pick.point,normal:pick.normal,x_dir:pick.x_dir}});const m=await api.mesh(r.objects);if(m.errors.length)throw Error(m.errors.join(' · '));if(snapshot!==project||signature!==key)throw Error('Progetto o selezione modificati');after=m.meshes;result=r;}catch(e){error=String(e)}finally{busy=false}
 }
 function apply(){if(!busy&&valid&&result){const r=result;reset();onApply(r.objects,r.printable_ids)}}
</script>
<p class="muted">Ripara un'estrusione associativa autonoma selezionando la faccia nel corpo prima della lavorazione. La nuova faccia e il suo orientamento definiscono il piano dello sketch. Non usare la geometria finale.</p>
<label>Corpo<select value={objectId} disabled={busy} onchange={e=>{objectId=e.currentTarget.value;featureId='';reset()}}><option value="">Scegli corpo…</option>{#each project.cad_objects.filter(o=>o.timeline) as o}<option value={o.id}>{o.name}</option>{/each}</select></label>
<label>Lavorazione<select value={featureId} disabled={busy} onchange={e=>{featureId=e.currentTarget.value;reset()}}><option value="">Scegli lavorazione…</option>{#each features as f}<option value={f.id}>{f.label||f.kind} · {f.id}</option>{/each}</select></label>
<button disabled={busy||!features.some(f=>f.id===featureId)} onclick={load}>Mostra geometria precedente</button>
{#if valid}
 <p>Seleziona un punto interno a una faccia piana nella vista seguente.</p>
 <div style="height:340px"><Viewport meshes={prefix} onFacePick={choose}/></div>
 {#if hit}<p>Punto: {hit.point.map(v=>v.toFixed(3)).join(', ')} mm · normale: {hit.normal.map(v=>v.toFixed(3)).join(', ')}</p>{/if}
 <button disabled={busy||!hit} onclick={calculate}>Verifica rigenerazione completa</button>
 {#if result}<div style="height:340px"><Viewport meshes={after}/></div>{#each result.warnings as w}<p class="warning">{w}</p>{/each}<button class="primary" disabled={busy} onclick={apply}>Applica nuovo riferimento</button>{/if}
{/if}
{#if busy}<p class="muted">Calcolo…</p>{/if}
{#if error}<p class="error">{error}</p>{/if}
