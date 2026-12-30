<script lang="ts">
 import type {PolygonProfile,SketchConstraint,SketchConstraintKind} from '$lib/models/parametric';
 import {api} from '$lib/services/api';
 import DimensionInput from './DimensionInput.svelte';
 let {profile,onChange}:{profile:PolygonProfile;onChange:(p:PolygonProfile)=>void}=$props();
 const labels:Record<SketchConstraintKind,string>={fix:'Punto fisso',horizontal:'Orizzontale',vertical:'Verticale',length:'Lunghezza lato',parallel:'Parallelismo',perpendicular:'Perpendicolarità',equal:'Lati uguali',angle:'Angolo orientato',distance:'Distanza tra vertici'};
 let kind=$state<SketchConstraintKind>('fix'),a=$state(0),b=$state(1),value=$state(10),x=$state(0),y=$state(0),edit=$state<number|null>(null),busy=$state(false),notice=$state(''),error=$state('');
 let pair=$derived(['parallel','perpendicular','equal','angle','distance'].includes(kind));
 let scalar=$derived(['length','angle','distance'].includes(kind));
 let vertices=$derived(kind==='fix'||kind==='distance');
 function begin(i:number,c:SketchConstraint){edit=i;kind=c.kind;a=c.a;b=c.b??1;value=c.value??10;x=c.point?.[0]??0;y=c.point?.[1]??0;notice='';error=''}
 function reset(){edit=null;kind='fix';a=0;b=1;value=10;x=0;y=0}
 async function solve(cs:SketchConstraint[]){
  if(busy)return;busy=true;notice='';error='';const before=JSON.stringify(profile);
  try{const r=await api.solveSketch(JSON.parse(before).points,cs);if(before!==JSON.stringify(profile))throw Error('Profilo cambiato durante il calcolo. Ripetere.');onChange({kind:'polygon',points:r.points,constraints:cs});notice=r.fully_constrained?'Vincolato localmente (0 gradi di libertà).':`${r.degrees_of_freedom} gradi di libertà locali residui.`;reset()}
  catch(e){error=String(e)}finally{busy=false}
 }
 function save(){const c:SketchConstraint={kind,a};if(pair)c.b=b;if(scalar)c.value=value;if(kind==='fix')c.point=[x,y];const next=[...(profile.constraints??[])];if(edit===null)next.push(c);else next[edit]=c;void solve(next)}
 function summary(c:SketchConstraint){const prefix=c.kind==='fix'||c.kind==='distance'?'P':'L';return `${labels[c.kind]} · ${prefix}${c.a+1}${c.b!=null?` / ${prefix}${c.b+1}`:''}${c.value!=null?` · ${c.value}${c.kind==='angle'?'°':' mm'}`:''}${c.point?` · (${c.point.join(', ')})`:''}`}
</script>
<details>
 <summary>Vincoli sketch ({profile.constraints?.length??0})</summary>
 <p class="muted">Lato Li = vertice Pi → P successivo, incluso il lato di chiusura. Angoli orientati dal primo lato al secondo, in gradi.</p>
 {#if profile.points.length>32}<p class="muted">Massimo 32 vertici per il solver.</p>{:else}
  {#each profile.constraints??[] as c,i}<div class="row"><span>{summary(c)}</span><button disabled={busy} onclick={()=>begin(i,c)}>Modifica</button><button disabled={busy} onclick={()=>solve((profile.constraints??[]).filter((_,j)=>i!==j))}>Rimuovi</button></div>{/each}
  <label>Vincolo<select bind:value={kind} disabled={busy}>{#each Object.entries(labels) as [key,label]}<option value={key}>{label}</option>{/each}</select></label>
  <div class="fields"><label>{vertices?'Primo vertice':'Primo lato'}<select bind:value={a} disabled={busy}>{#each profile.points as _,i}<option value={i}>{vertices?'P':'L'}{i+1}</option>{/each}</select></label>
   {#if pair}<label>{vertices?'Secondo vertice':'Secondo lato'}<select bind:value={b} disabled={busy}>{#each profile.points as _,i}<option value={i}>{vertices?'P':'L'}{i+1}</option>{/each}</select></label>{/if}
   {#if scalar}<DimensionInput label={kind==='angle'?'Angolo °':'Quota mm'} min={kind==='angle'?-180:.0001} max={kind==='angle'?180:20000} {value} onChange={v=>value=v}/>{/if}
   {#if kind==='fix'}<DimensionInput label="X mm" value={x} onChange={v=>x=v}/><DimensionInput label="Y mm" value={y} onChange={v=>y=v}/><button disabled={busy} onclick={()=>{const p=profile.points[a];if(p){x=p[0];y=p[1]}}}>Usa punto attuale</button>{/if}
  </div>
  <div class="row"><button disabled={busy||(pair&&a===b)||(edit===null&&(profile.constraints?.length??0)>=96)} onclick={save}>{edit===null?'Aggiungi e risolvi':'Aggiorna e risolvi'}</button>{#if edit!==null}<button disabled={busy} onclick={reset}>Annulla modifica</button>{/if}<button disabled={busy} onclick={()=>solve([...(profile.constraints??[])])}>Ricalcola</button></div>
  {#if busy}<p class="muted">Calcolo…</p>{/if}{#if notice}<p class="muted">{notice}</p>{/if}{#if error}<p class="error">{error}</p>{/if}
  <p class="muted">Il backend risolve e controlla il profilo prima di applicarlo. I gradi di libertà sono una stima locale; le lavorazioni successive richiedono la normale verifica CAD.</p>
 {/if}
</details>
