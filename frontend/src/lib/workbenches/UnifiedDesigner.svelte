<script lang="ts">
 import {onMount} from 'svelte';
 import {api,download} from '$lib/services/api';
 import {projectStore} from '$lib/stores/project';
 import type {Project} from '$lib/models/project';
 import type {OrganicAsset} from '$lib/models/organic';
 import type {ProviderProfile} from '$lib/models/design';
 import type {UnifiedContext,UnifiedPackage,UnifiedProposal,UnifiedReview,UnifiedExecuteRequest,UnifiedKind} from '$lib/models/unified';
 import UnifiedWorkflowPanel from '$lib/components/UnifiedWorkflowPanel.svelte';
 import OrganicViewport from '$lib/components/OrganicViewport.svelte';
 let {project}:{project:Project}=$props();
 let instruction=$state(''),assetId=$state(''),assets=$state<OrganicAsset[]>([]),profiles=$state<ProviderProfile[]>([]),profile=$state('');
 let packageData=$state<UnifiedPackage|null>(null),preparedStamp=$state(''),consent=$state(false),draft=$state(''),proposal=$state<UnifiedProposal|null>(null),boundStamp=$state(''),boundDraft=$state(''),review=$state<UnifiedReview|null>(null),confirmed=$state(false),mesh=$state<Blob|null>(null),busy=$state(false),error=$state(''),result=$state('');
 const examples:Record<string,{message:string;action:({kind:UnifiedKind}&Record<string,unknown>)}>={
  rename:{message:'Rinomina il progetto',action:{kind:'project_patch',options:{message:'Rinomina',operations:[{kind:'rename_project',name:'Nuovo progetto'}]}}},
  segment:{message:'Segmentazione geometrica locale',action:{kind:'segment',options:{method:'crease',angle:45}}},
  lattice:{message:'Alleggerimento interno con Gyroid',action:{kind:'lattice',options:{pattern:'gyroid',period_mm:16,voxel_mm:1,skin_mm:3,threshold_low:.4,threshold_high:.4}}},
  bend:{message:'Tubo con raccordo tangente',action:{kind:'bent_tube',options:{points_mm:[[0,0,0],[30,0,0],[30,30,0]],inner_diameter_mm:4,wall_mm:2,bend_radius_mm:10,separation_mm:2}}},
  print:{message:'Prepara un modello per lo slicer',action:{kind:'print_job',options:{build_axis:'+z',bed_mm:[220,220,250],edge_margin_mm:5,nozzle_mm:.4,layer_mm:.2,material:'PETG'}}}
 };
 let template=$state('segment');
 const context=():UnifiedContext=>({project,asset_id:assetId||null,instruction});
 const stamp=()=>JSON.stringify(context());
 let prepared=$derived(!!packageData&&preparedStamp===stamp());
 let current=$derived(!!proposal&&boundStamp===stamp()&&boundDraft===draft);
 let selected=$derived(assets.find(a=>a.id===assetId));
 let canExecute=$derived(current&&!!review&&!review.blockers.length&&confirmed&&!busy);
 onMount(()=>{void refresh();});
 async function refresh(){try{const [a,p]=await Promise.all([api.organicList(project.id),api.profiles()]);assets=a;profiles=p}catch(e){error=String(e)}}
 function clearReview(){review=null;mesh=null;confirmed=false;result=''}
 function changed(){consent=false;clearReview()}
 function useExample(){const d=examples[template];draft=JSON.stringify({...d,questions:[],warnings:[]},null,2);instruction=d.message;changed()}
 function requestForReview(){if(!proposal||!current)throw Error('Convalidare nuovamente la proposta');return {...context(),proposal}}
 function requestForExecution(confirm:boolean):UnifiedExecuteRequest{if(!review)throw Error('Prima calcolare la revisione');return {...requestForReview(),review_hash:review.review_hash,confirmed:confirm}}
 async function run(action:'prepare'|'bind'|'generate'|'review'|'preview'|'execute'){
  if(busy)return;busy=true;error='';const start=stamp(),text=draft,selectedProfile=profile;try{
   if(action==='prepare'){consent=false;packageData=null;const p=await api.unifiedPrepare(context());if(start!==stamp())throw Error('Contesto cambiato');packageData=p;preparedStamp=start}
   else if(action==='bind'||action==='generate'){
    clearReview();proposal=null;
    if(action==='generate'&&(!prepared||!consent||!selectedProfile))throw Error('Preparare e approvare l’invio del contesto');
    const p=action==='bind'?await api.unifiedBind(context(),JSON.parse(text)):await api.unifiedGenerate(context(),selectedProfile,consent,packageData!.transfer_hash);
    consent=false;if(start!==stamp()||text!==draft)throw Error('Contesto o bozza cambiati');proposal=p;draft=JSON.stringify(p.draft,null,2);boundDraft=draft;boundStamp=start;
   }else if(action==='review'){
    clearReview();const r=await api.unifiedReview(requestForReview());if(start!==stamp()||text!==draft)throw Error('Revisione obsoleta');review=r;
   }else if(action==='preview'){
    const b=await api.unifiedPreviewMesh(requestForExecution(false));if(start!==stamp()||text!==draft)throw Error('Anteprima obsoleta');mesh=b;
   }else{
    if(!current||!review||!confirmed||review.blockers.length)throw Error('Revisione e approvazione richieste');
    const expected=JSON.parse(JSON.stringify(project)) as Project;const req=requestForExecution(true);confirmed=false;
    if(review.output==='zip'){const b=await api.unifiedExport(req);if(start!==stamp()||text!==draft)throw Error('Contesto cambiato');download(b,`unified-${review.kind}.zip`);result='Kit esportato.'}
    else{const r=await api.unifiedExecute(req);if(r.output==='project'){projectStore.replaceIfCurrent(expected,r.project);result='Modifica applicata al progetto locale. Salvare esplicitamente.';proposal=null;review=null;mesh=null}
     else if(r.output==='asset'){result=`Derivato archiviato: ${r.asset.name} (${r.asset.id}). Originale conservato.`;await refresh()}
     else{download(new Blob([JSON.stringify(r.review,null,2)],{type:'application/json'}),'unified-report.json');result='Rapporto esportato.'}}
   }
  }catch(e){error=String(e);consent=false;confirmed=false}finally{busy=false}
 }
</script>
<UnifiedWorkflowPanel {project}/>
<details class="advanced-single"><summary>Strumenti avanzati: una singola lavorazione AI</summary><section class="unified">
 <h2>Unified AI Designer</h2>
 <p>Un’azione per volta: descrizione, proposta JSON, revisione deterministica e approvazione. I motori CAD/ECAD e Organic esistenti rimangono disponibili. Non esegue Python né chiama Tripo; per immagini/PDF usare gli strumenti dedicati.</p>
 <fieldset disabled={busy}>
  <label for="u-instruction">Descrizione e quote confermate</label><textarea id="u-instruction" rows="4" maxlength="5000" bind:value={instruction} oninput={changed} placeholder="Descrivi la lavorazione e indica le dimensioni, le coordinate e i vincoli verificati…"></textarea>
  <label>Asset organico (facoltativo) <select bind:value={assetId} onchange={changed}><option value="">Nessun asset — CAD/ECAD o fluidica CAD</option>{#each assets as a (a.id)}<option value={a.id}>{a.name} · {a.stage} · {a.mm_per_unit} mm/u</option>{/each}</select></label>
  {#if selected}<p>Scala: {selected.mm_per_unit} mm/unità. Coordinate locali mesh; confermare le quote nel workbench Organic.</p>{/if}
  <button onclick={()=>run('prepare')} disabled={!instruction.trim()}>Prepara contesto e schema JSON</button>
 </fieldset>
 {#if packageData&&prepared}
  <details><summary>Ispeziona il contesto esatto da inviare (testo e metadati)</summary><p>{packageData.note}</p><textarea readonly rows="8" value={packageData.system+'\n\n'+packageData.user}></textarea><button onclick={()=>download(new Blob([JSON.stringify(packageData,null,2)],{type:'application/json'}),'unified-prompt.json')}>Scarica prompt</button></details>
  <fieldset disabled={busy}><label>Profilo AI <select bind:value={profile} onchange={()=>consent=false}><option value="">Seleziona profilo configurato</option>{#each profiles as p (p.id)}<option value={p.id} disabled={!p.ready}>{p.label} · {p.model}{p.ready?'':' (non pronto)'}</option>{/each}</select></label>
  <label><input type="checkbox" bind:checked={consent}/> Approvo l’invio di questo contesto testuale al profilo selezionato. Nessun GLB/PDF/immagine verrà inviato. Possibili costi del provider.</label>
  <button disabled={!profile||!consent} onclick={()=>run('generate')}>Genera proposta AI</button></fieldset>
 {/if}
 <h3>Proposta modificabile (anche senza LLM)</h3>
 <fieldset disabled={busy}><label>Esempio <select bind:value={template}><option value="rename">Rinomina progetto</option><option value="segment">Segmentazione</option><option value="lattice">Gyroid</option><option value="bend">Tubo curvo CAD</option><option value="print">Stampa 3D</option></select></label><button onclick={useExample}>Carica esempio</button>
 <textarea aria-label="Proposta JSON" rows="14" bind:value={draft} oninput={changed} placeholder="Incolla una proposta JSON"></textarea>
 <button disabled={!draft.trim()||!instruction.trim()} onclick={()=>run('bind')}>Convalida e associa al contesto</button>
 </fieldset>
 {#if proposal&&current}<p>Proposta convalidata · {proposal.model}</p><p>{proposal.draft.message}</p>{#each proposal.draft.questions as q}<p>Da chiarire: {q}</p>{/each}{#each proposal.draft.warnings as w}<p>Avvertenza: {w}</p>{/each}
 <button disabled={busy||!proposal.draft.action} onclick={()=>run('review')}>Calcola revisione geometrica/elettrica</button>
 {:else if proposal}<p>Proposta obsoleta: convalidare nuovamente dopo le modifiche.</p>{/if}
 {#if review&&current}
  <h3>Revisione: {review.kind}</h3><p>Output: {review.output}. {review.note}</p>
  {#each review.blockers as b}<p role="alert">Bloccante: {b}</p>{/each}{#each review.warnings as w}<p>Avvertenza: {w}</p>{/each}
  <details open><summary>Rapporto calcolato</summary><pre>{JSON.stringify(review.report,null,2)}</pre></details>
  {#if review.output==='asset'}<button disabled={busy||!!review.blockers.length} onclick={()=>run('preview')}>Visualizza GLB senza archiviare</button>{/if}
  {#if mesh}{#key mesh}<OrganicViewport blob={mesh}/>{/key}{/if}
  <label><input type="checkbox" bind:checked={confirmed} disabled={busy||!!review.blockers.length}/> Ho revisionato i parametri, gli esiti e le limitazioni. Approvo l’azione.</label>
  <button disabled={!canExecute} onclick={()=>run('execute')}>{review.output==='project'?'Applica al progetto':review.output==='asset'?'Archivia derivato':review.output==='zip'?'Scarica kit':'Scarica rapporto'}</button>
 {/if}
 {#if busy}<p>Calcolo in corso…</p>{/if}{#if error}<p role="alert" class="error">{error}</p>{/if}{#if result}<p role="status">{result}</p>{/if}
</section></details>
<style>.unified{max-width:1000px}fieldset{border:1px solid #8886;padding:12px;margin:12px 0}label{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0}textarea{width:100%;font-family:monospace;box-sizing:border-box}pre{max-height:360px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}button{margin:4px}details{margin:10px 0}.error{color:#d66}</style>
