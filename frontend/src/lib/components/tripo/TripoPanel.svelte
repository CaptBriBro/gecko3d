<script lang="ts">
 import {onMount} from 'svelte';
 import {api} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {OrganicAsset} from '$lib/models/organic';
 import type {TripoStatus,TripoSettings,TripoPlan,TripoTask,TripoView} from '$lib/models/tripo';
 import {viewsProblem,generationMode,storageHostFromError} from '$lib/editor/tripoViews';
 import TripoConnectionCard from './TripoConnectionCard.svelte';
 import TripoViewsUploader from './TripoViewsUploader.svelte';
 import TripoSettingsForm from './TripoSettingsForm.svelte';
 import TripoProposalDialog from './TripoProposalDialog.svelte';
 import TripoTaskProgress from './TripoTaskProgress.svelte';
 import TripoLibrary from './TripoLibrary.svelte';
 import TripoImportDialog from './TripoImportDialog.svelte';
 import TripoHostApproval from './TripoHostApproval.svelte';
 type Tab='nuovo'|'libreria'|'impostazioni';
 let {project,onImported,initialTab='nuovo',multiView=false,title='Da foto a modello 3D con Tripo'}:{project:Project;onImported:(a:OrganicAsset)=>void;initialTab?:Tab;multiView?:boolean;title?:string}=$props();

 let status=$state<TripoStatus|null>(null),settings=$state<TripoSettings|null>(null),tab=$state<Tab>('nuovo');
 // menu entries (Genera / Da più viste / Libreria / Impostazioni) open the matching section
 $effect(()=>{tab=initialTab});
 let views=$state<Partial<Record<TripoView,File>>>({}),plan=$state<TripoPlan|null>(null),texturePlan=$state<TripoPlan|null>(null),importPlan=$state<TripoPlan|null>(null);
 let taskId=$state(''),readyTask=$state<TripoTask|null>(null),host=$state(''),retry=$state<(()=>Promise<void>)|null>(null);
 let busy=$state(false),error=$state(''),info=$state(''),libraryKey=$state(0);
 const connected=$derived(status?.stato==='collegato');
 const chosen=$derived(Object.fromEntries(Object.entries(views).filter(([,f])=>f).map(([k,f])=>[k,{name:f!.name,size:f!.size,type:f!.type}])));
 const problem=$derived(viewsProblem(chosen)),mode=$derived(generationMode(chosen));

 const errText=(e:unknown)=>e instanceof Error?e.message:String(e);
 async function guard(fn:()=>Promise<void>,again?:()=>Promise<void>){if(busy)return;busy=true;error='';try{await fn()}catch(e){const h=storageHostFromError(e);if(h&&again){host=h;retry=()=>again()}else error=errText(e)}finally{busy=false}}
 async function loadStatus(){const s=await api.tripoStatus();status=s;if(s.settings)settings=s.settings;return s}
 onMount(()=>{let alive=true,timer:ReturnType<typeof setTimeout>|undefined;
  (async()=>{try{const s=await loadStatus();if(s.login_ricordato&&s.stato!=='collegato')status=await api.tripoConnect()}catch(e){error=errText(e)}})();
  async function poll(){if(!alive)return;if(status?.stato==='attesa_browser'){try{await loadStatus()}catch{}}timer=setTimeout(poll,2000)}
  timer=setTimeout(poll,2000);return()=>{alive=false;if(timer)clearTimeout(timer)}});

 const connect=()=>guard(async()=>{status=await api.tripoConnect()});
 const logout=()=>guard(async()=>{status=await api.tripoLogout();plan=null;importPlan=null;texturePlan=null});

 let saveTimer:ReturnType<typeof setTimeout>|undefined;
 function changeSettings(s:TripoSettings){settings=s;clearTimeout(saveTimer);saveTimer=setTimeout(async()=>{try{settings=await api.tripoSaveSettings(s);info='Impostazioni salvate.'}catch(e){error=errText(e)}},400)}

 const propose=()=>guard(async()=>{readyTask=null;plan=await api.tripoProposeGeneration(views)});
 const approve=()=>guard(async()=>{if(!plan)return;const t=await api.tripoApproveGeneration(plan.id);plan=null;taskId=t.id??'';info='Generazione avviata: puoi continuare a lavorare, lo stato si aggiorna da solo.'});
 async function cancel(p:TripoPlan|null){if(p)await api.tripoCancelPlan(p.id).catch(()=>{});}
 function done(t:TripoTask){libraryKey++;if(t.pronto){readyTask=t;info='Modello pronto.';if(settings?.importa_automaticamente)void startImport(t)}}

 const startImport=(t:TripoTask)=>guard(async()=>{if(!t.id)return;importPlan=await api.tripoProposeImport(t.id)});
 async function runImport(size:number,name:string){const p=importPlan;if(!p)return;const exec=async()=>{const a=await api.tripoApproveImport(project.id,p.id,size,name);importPlan=null;readyTask=null;libraryKey++;info=`Importato «${a.name}» (${a.mm_per_unit.toPrecision(4)} mm/unità).`;onImported(a)};await guard(exec,exec)}
 async function approveHost(){const h=host,again=retry;if(!h)return;await guard(async()=>{settings=await api.tripoApproveHost(h);host='';retry=null});if(again&&!host)await guard(again,again)}

 const startTexture=(t:TripoTask)=>guard(async()=>{if(t.id)texturePlan=await api.tripoProposeTexture(t.id,!!settings?.pbr)});
 const approveTexture=()=>guard(async()=>{if(!texturePlan)return;const t=await api.tripoApproveTexture(texturePlan.id);texturePlan=null;taskId=t.id??'';tab='nuovo'});
</script>

<section class="tripo">
 <h3>{title}</h3>
 <TripoConnectionCard {status} {busy} onConnect={connect} onLogout={logout}/>
 {#if connected}
  <div class="tabs" role="tablist">
   <button role="tab" aria-selected={tab==='nuovo'} class:on={tab==='nuovo'} onclick={()=>tab='nuovo'}>Nuovo da foto</button>
   <button role="tab" aria-selected={tab==='libreria'} class:on={tab==='libreria'} onclick={()=>tab='libreria'}>I miei modelli Tripo</button>
   <button role="tab" aria-selected={tab==='impostazioni'} class:on={tab==='impostazioni'} onclick={()=>tab='impostazioni'}>Impostazioni</button>
  </div>
  {#if tab==='nuovo'}
   {#if multiView}<p class="small">Più viste: carica la foto frontale e, dallo stesso oggetto, sinistra, retro e destra. Tripo ricostruisce meglio la forma nascosta.</p>{/if}
   <TripoViewsUploader bind:views disabled={busy||!!plan}/>
   {#if problem}<p class="small">{problem}</p>{/if}
   {#if !plan}<button disabled={busy||!!problem} onclick={propose}>Prepara generazione{mode?` (${mode})`:''}</button>{/if}
   {#if plan}<TripoProposalDialog {plan} {busy} title="Generare il modello 3D?" onApprove={approve} onCancel={()=>{void cancel(plan);plan=null}}/>{/if}
   {#if taskId}<TripoTaskProgress {taskId} onDone={done}/>{/if}
   {#if readyTask}<button disabled={busy} onclick={()=>startImport(readyTask!)}>Importa il modello nel progetto</button>{/if}
  {:else if tab==='libreria'}
   <TripoLibrary projectId={project.id} {busy} refreshKey={libraryKey} onImport={startImport} onTexture={startTexture}/>
   {#if texturePlan}<TripoProposalDialog plan={texturePlan} {busy} title={texturePlan.tipo==='pbr'?'Generare materiali PBR?':'Rifare la texture?'} onApprove={approveTexture} onCancel={()=>{void cancel(texturePlan);texturePlan=null}}/>{/if}
  {:else if settings}
   <TripoSettingsForm {settings} disabled={busy} onChange={changeSettings}/>
  {/if}
  {#if importPlan&&settings}<TripoImportDialog plan={importPlan} defaultSize={settings.lato_reale_mm_predefinito} {busy} onConfirm={runImport} onCancel={()=>{void cancel(importPlan);importPlan=null}}/>{/if}
  {#if host}<TripoHostApproval {host} {busy} onApprove={approveHost} onCancel={()=>{host='';retry=null}}/>{/if}
 {/if}
 {#if error}<p role="alert" class="error">{error}</p>{/if}
 {#if info&&!error}<p class="info">{info}</p>{/if}
</section>
<style>.tripo{border:1px solid #8886;border-radius:10px;padding:12px 14px;margin:12px 0}.tabs{display:flex;gap:6px;margin:10px 0;flex-wrap:wrap}.tabs button{border-radius:999px;padding:4px 12px}.tabs .on{font-weight:700;outline:2px solid #39c}.small{font-size:.9em;opacity:.85}.error{color:#d55}.info{color:#3a7}</style>
