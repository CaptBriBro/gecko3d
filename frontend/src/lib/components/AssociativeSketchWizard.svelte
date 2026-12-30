<script lang="ts">
 import type {Project,CadObject,Mesh} from '$lib/models/project';
 import type {FaceHit} from '$lib/models/face';
 import type {Profile} from '$lib/models/parametric';
 import type {MechanicalResult} from '$lib/models/mechanical';
 import {api} from '$lib/services/api';
 import SketchProfile from './SketchProfile.svelte';
 import DimensionInput from './DimensionInput.svelte';
 import Viewport from './Viewport.svelte';
 let {project,hit,onApply}:{project:Project;hit:FaceHit|null;onApply:(objects:CadObject[],ids:string[])=>void}=$props();
 let profile=$state<Profile>({kind:'circle',x:0,y:0,radius:1}),kind=$state<'oriented_extrude_cut'|'oriented_extrude_add'>('oriented_extrude_cut'),height=$state(2);
 let result=$state<MechanicalResult|null>(null),base=$state.raw<Project|null>(null),meshes=$state.raw<Mesh[]>([]),busy=$state(false),error=$state(''),stamp=$state('');
 let liveApplied=$state(false),liveCreatedId=$state(''),lastAutoSig=$state(''),autoTimer:ReturnType<typeof setTimeout>|null=null;
 let key=$derived(JSON.stringify({hit,profile,kind,height}));
 let current=$derived(project.cad_objects.find(o=>o.id===hit?.id));
 $effect(()=>{
  const sig=key;
  if(!hit||!current?.timeline||busy||sig===lastAutoSig)return;
  if(autoTimer)clearTimeout(autoTimer);
  autoTimer=setTimeout(()=>{if(sig!==lastAutoSig&&!busy){lastAutoSig=sig;void generate()}},380);
  return()=>{if(autoTimer)clearTimeout(autoTimer)};
 });
 async function generate(){
  if(!hit||!current?.timeline||busy)return;
  const snapshot=project;busy=true;result=null;error='';liveApplied=false;
  const oldIds=new Set((current.timeline?.features??[]).map(f=>f.id));
  const targetProject=liveCreatedId?{...snapshot,cad_objects:snapshot.cad_objects.map(o=>o.id===hit.id&&o.timeline?{...o,timeline:{...o.timeline,features:o.timeline.features.filter(f=>f.id!==liveCreatedId)}}:o)}:snapshot;
  try{
   const r=await api.mechanical(targetProject,{kind:'advanced_cad',object_id:hit.id,face:{point:hit.point,normal:hit.normal,x_dir:hit.x_dir},feature:{kind,height,section:{plane:{origin:[0,0,0],normal:[0,0,1],x_dir:[1,0,0]},profile:$state.snapshot(profile)}}});
   if(snapshot!==project)throw Error('Progetto cambiato: ripetere.');
   const created=(r.objects.find(o=>o.id===hit.id)?.timeline?.features??[]).find(f=>!oldIds.has(f.id));
   if(created)liveCreatedId=created.id;
   liveApplied=true;
   onApply(r.objects,r.printable_ids);
  }catch(e){error=String(e);liveApplied=false}finally{busy=false}
 }
</script>
<p class="muted">Attiva Selezione faccia e clicca una superficie piana di un corpo parametrico autonomo. Il backend conserva un riferimento geometrico relativo, non l'indice del triangolo.</p>
{#if hit&&current?.timeline}<p>{current.name} · Punto {hit.point.map(x=>x.toFixed(2)).join(', ')} mm</p>{:else}<p class="muted">Nessuna faccia parametrica selezionata.</p>{/if}
<label>Lavorazione<select bind:value={kind}><option value="oriented_extrude_cut">Taglio verso l'interno</option><option value="oriented_extrude_add">Estrusione verso l'esterno</option></select></label>
<DimensionInput label="Altezza / profondità mm" value={height} min={.001} onChange={v=>height=v}/>
<SketchProfile allowConstraints={true} {profile} onChange={p=>profile=p}/>
<div style="font-size:11px;padding:4px 8px;border-radius:5px;border:1px solid {error?'#c95860':liveApplied?'#3f9d85':'#3d5064'};background:{error?'#3c1b20':liveApplied?'#17342c':'#1b2633'};color:{error?'#ffc8cd':liveApplied?'#c2f7e8':'#b4c6d8'}" role="status">
 {#if busy}Aggiornamento in corso…{:else if error}✕ Geometria non valida{:else if liveApplied}✓ Applicato live sul pezzo{:else}Seleziona una faccia per applicare live{/if}
</div>
{#if error}<div class="mech-inline-error" role="alert">{error}</div>{/if}
