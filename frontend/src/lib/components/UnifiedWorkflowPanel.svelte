<script lang="ts">
 import {parseGraph} from '$lib/workflow/graph';
 import {TEMPLATES,template,guide,previewRequest,type TemplateId} from '$lib/workflow/guide';
 import {onMount} from 'svelte';
 import {api,download} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {OrganicAsset} from '$lib/models/organic';
 import type {ProviderProfile} from '$lib/models/design';
 import type {UnifiedContext,WorkflowPlan,WorkflowRequest,WorkflowReview,WorkflowPackage,WorkflowCheckpoint,WorkflowCheckpointSummary,EvidenceReceipt} from '$lib/models/unified';
 import UnifiedEvidencePanel from './UnifiedEvidencePanel.svelte';
 import WorkflowGraphEditor from './WorkflowGraphEditor.svelte';
 import OrganicViewport from './OrganicViewport.svelte';
 let {project,initialAssetId='',initialTemplate}:{project:Project;initialAssetId?:string;initialTemplate?:TemplateId}=$props();
 let advanced=$state(false),pending=$state(false),resetConfirm=$state(false),previewId=$state(''),previewTitle=$state('');
 let instruction=$state(''),assetId=$state(''),assets=$state<OrganicAsset[]>([]),profiles=$state<ProviderProfile[]>([]),profile=$state(''),draft=$state('');
 let approved=$state<string[]>([]),review=$state<WorkflowReview|null>(null),reviewStamp=$state(''),mesh=$state<Blob|null>(null),busy=$state(false),error=$state(''),result=$state('');
 let pkg=$state<WorkflowPackage|null>(null),pkgStamp=$state(''),consent=$state(false),nodeConsent=$state(false),exportConsent=$state(false);
 let evidence=$state<EvidenceReceipt|null>(null),evidenceStamp=$state('');
 let snapshotProject=$state<Project|null>(null),checkpoints=$state<WorkflowCheckpointSummary[]>([]),checkpoint=$state<WorkflowCheckpoint|null>(null),checkpointName=$state('Workflow'),checkpointId=$state(''),checkpointStamp=$state(''),selectedNodes=$state<string[]>([]),publishConsent=$state(false);
 const context=():UnifiedContext=>({project:snapshotProject??project,instruction,asset_id:assetId||null});
 const contextStamp=()=>JSON.stringify(context());
 const stamp=()=>JSON.stringify([context(),draft,approved]);
 const provenanceStamp=()=>JSON.stringify([context(),draft]);
 let currentEvidence=$derived(evidenceStamp===provenanceStamp()?evidence:null);
 let current=$derived(!!review&&reviewStamp===stamp()),prepared=$derived(!!pkg&&pkgStamp===contextStamp());
 let selected=$derived(assets.find(a=>a.id===assetId));
 let questions=$derived(parseGraph(draft).plan?.questions??[]);
 let guidance=$derived(guide(draft,instruction,!!selected,current?review:null,approved.length));
 let previews=$derived(current&&review?[...review.completed,...(review.next?[review.next]:[])].filter(n=>n.review.output==='asset'&&!n.review.blockers.length):[]);
 function resetPlan(){if(busy||pending||!resetConfirm)return;draft='';instruction='';resetConfirm=false;checkpoint=null;checkpointId='';snapshotProject=null;pkg=null;invalidate()}
 function startTemplate(id:TemplateId){if(busy||pending||draft.trim())return;const t=template(id);instruction=t.instruction;draft=JSON.stringify(t.plan,null,2);invalidate()}
 async function showPreview(id:string){if(busy||pending||!current||!review||!id)return;busy=true;error='';mesh=null;previewTitle='';const start=stamp();try{const p=previewRequest(request(),review,id);const b=await api.workflowPreview(p.request,p.hash);if(start!==stamp())throw Error('Il piano è cambiato. Ripeti il controllo.');previewTitle=previews.find(n=>n.id===id)?.title??id;mesh=b;}catch(e){error=String(e)}finally{busy=false}}


 onMount(()=>{if(initialTemplate){startTemplate(initialTemplate);assetId=initialAssetId;}void refresh();void refreshCheckpoints()});
 async function refreshCheckpoints(){try{const pid=project.id;const list=await api.workflowCheckpointList(pid);if(pid===project.id)checkpoints=list}catch(e){error=String(e)}}
 let checkpointCurrent=$derived(!!checkpoint&&checkpointStamp===stamp());
 async function persist(action:'create'|'update'|'load'|'select'|'publish'){if(busy||pending)return;busy=true;error='';result='';const pid=project.id,start=stamp();try{
 if(action==='load'){const saved=await api.workflowCheckpointGet(pid,checkpointId);if(pid!==project.id)throw Error('Progetto cambiato');snapshotProject=saved.request.project;instruction=saved.request.instruction;assetId=saved.request.asset_id??'';draft=JSON.stringify(saved.request.plan,null,2);invalidate();approved=[...saved.request.approved];evidence=saved.evidence;evidenceStamp=provenanceStamp();checkpoint=saved;checkpointName=saved.name;checkpointStamp=stamp();selectedNodes=[];publishConsent=false;pkg=null;if(!saved.request.plan.steps.length){result='Bozza con domande caricata';return}const r=await api.workflowCheckpointResume(pid,saved.id,saved.revision);if(checkpointStamp!==stamp())throw Error('Piano cambiato');review=r;reviewStamp=stamp()}
 else if(action==='create'||action==='update'){const saved=await api.workflowCheckpointSave(pid,checkpointName,request(),action==='update'&&checkpoint?{id:checkpoint.id,revision:checkpoint.revision}:undefined,currentEvidence);if(start!==stamp())throw Error('Piano cambiato durante il salvataggio');checkpoint=saved;checkpointId=saved.id;checkpointStamp=start;selectedNodes=[];publishConsent=false;result='Checkpoint salvato, revisione '+saved.revision;await refreshCheckpoints()}
 else{if(!checkpointCurrent||!checkpoint||!publishConsent||!selectedNodes.length)throw Error('Salvare e confermare la selezione');const args={expected_revision:checkpoint.revision,confirmed:true,selected:[...selectedNodes]};publishConsent=false;if(action==='select'){const b=await api.workflowCheckpointExport(pid,checkpoint.id,args);if(start!==stamp())throw Error('Piano cambiato');download(b,'workflow-selected.zip')}else{const r=await api.workflowCheckpointPublish(pid,checkpoint.id,args);result='Asset '+(r.reused?'già presente':'archiviato')+': '+r.asset.name;await refresh()}}
 }catch(e){error=String(e)}finally{busy=false}}
 function useCurrent(){snapshotProject=null;checkpoint=null;checkpointId='';selectedNodes=[];publishConsent=false;invalidate()}
 async function refresh(){try{const pid=project.id;const a=await api.organicList(pid);if(pid===project.id)assets=a;const p=await api.profiles();if(pid===project.id)profiles=p}catch(e){error=String(e)}}
 function clearApprovals(){approved=[];review=null;mesh=null;previewId='';previewTitle='';nodeConsent=false;exportConsent=false;result='';consent=false;publishConsent=false}
 function invalidate(){evidence=null;evidenceStamp='';clearApprovals()}
 function example(){instruction='Crea un guscio organico con parete 3 mm e voxel 1 mm, analizzalo e prepara la stampa. Verifica prima la scala.';draft=JSON.stringify({message:'Guscio → analisi → stampa',steps:[{id:'shell',title:'Guscio',asset_from:'root',action:{kind:'shell',options:{wall_mm:3,pitch_mm:1}}},{id:'analysis',title:'Analisi',asset_from:'shell',action:{kind:'manufacturing_analysis',options:{voxel_mm:1,minimum_thickness_mm:3}}},{id:'print',title:'Stampa',asset_from:'shell',after:['analysis'],action:{kind:'print_job',options:{bed_mm:[220,220,250],build_axis:'+z'}}}]},null,2);invalidate()}
 async function loadSource(id:string){if(busy)throw Error('Attendi il calcolo in corso');const start=stamp();const b=await api.workflowSourcePreview(request(),id);if(start!==stamp())throw Error('Il piano è cambiato: riapri il modello');return b;}
 const request=():WorkflowRequest=>({...context(),plan:JSON.parse(draft) as WorkflowPlan,approved:[...approved]});
 async function run(action:'prepare'|'generate'|'review'|'preview'|'export'){
  if(busy||pending)return;busy=true;error='';result='';const start=stamp(),cs=contextStamp(),selectedProfile=profile;
  try{
   if(action==='prepare'){consent=false;pkg=null;const r=await api.workflowPrepare(context());if(cs!==contextStamp())throw Error('Contesto cambiato');pkg=r;pkgStamp=cs}
   else if(action==='generate'){if(!prepared||!consent||!selectedProfile)throw Error('Approvare prima il contesto');const p=await api.workflowGenerate(context(),selectedProfile,true,pkg!.transfer_hash);if(start!==stamp())throw Error('Contesto cambiato');draft=JSON.stringify(p,null,2);invalidate()}
   else if(action==='review'){review=null;mesh=null;nodeConsent=false;exportConsent=false;const r=await api.workflowReview(request());if(start!==stamp())throw Error('Piano cambiato');review=r;reviewStamp=start}
   else if(action==='preview'){if(!current||!review?.next)throw Error('Revisione mancante');const b=await api.workflowPreview(request(),review.next.approval_hash);if(start!==stamp())throw Error('Anteprima obsoleta');mesh=b}
   else{if(!current||!review?.complete||!exportConsent)throw Error('Approvare tutti i nodi');exportConsent=false;const b=await api.workflowExport(request(),true);if(start!==stamp())throw Error('Piano cambiato');download(b,'unified-workflow.zip');result='Kit esportato. Nessun asset archiviato o progetto modificato.'}
  }catch(e){error=String(e);consent=false;nodeConsent=false;exportConsent=false}finally{busy=false}
 }
 async function approve(){if(busy||pending||!current||!review?.next||!nodeConsent||review.next.review.blockers.length)return;approved=[...approved,review.next.approval_hash];const next=parseGraph(draft).plan?.steps[approved.length];if(next?.surface_required&&!next.surface_source){review=null;mesh=null;nodeConsent=false;result='Modello approvato. Ora scegli la superficie della griglia.';return}await run('review')}
 async function back(){if(busy||pending||!approved.length)return;approved=approved.slice(0,-1);await run('review')}
</script>
<section class="workflow">
 <header class="guide-header"><div><h2>Progetta passo dopo passo</h2><p>Inizia da un esempio, cambia le dimensioni e controlla il risultato. Gli strumenti tecnici sono facoltativi.</p></div><label class="mode"><input type="checkbox" bind:checked={advanced}/> Modalità avanzata</label></header>
 <ol class="guide-steps" aria-label="Avanzamento progettazione">{#each ['Scegli cosa fare','Imposta le dimensioni','Controlla il risultato','Scarica'] as step,i}<li class:current={guidance.stage===i+1} class:done={guidance.stage>i+1} aria-current={guidance.stage===i+1?'step':undefined}><span>{guidance.stage>i+1?'✓':i+1}</span>{step}</li>{/each}</ol>
 <p class="next-tip" role="status">{pending?'Salva o annulla le modifiche alle dimensioni prima di continuare.':guidance.text}</p>
 {#if guidance.total>0}<p>{guidance.approved} di {guidance.total} lavorazioni approvate <progress value={guidance.approved} max={guidance.total}></progress></p>{/if}
 <details><summary>Apri o salva un progetto di lavoro</summary><fieldset disabled={busy||pending}><legend>Salvataggi locali</legend>
 <label>Workflow salvato <select bind:value={checkpointId}><option value="">Seleziona</option>{#each checkpoints as c (c.id)}<option value={c.id}>{c.name} · r{c.revision} · {c.approved_count}/{c.total}</option>{/each}</select></label>
 <button disabled={!checkpointId} onclick={()=>persist('load')}>Carica e riprendi</button>
 {#if snapshotProject}<p>Stai lavorando sullo snapshot salvato, non sul progetto corrente.</p><button onclick={useCurrent}>Torna al progetto corrente (revoca approvazioni)</button>{/if}
 {#if currentEvidence}<p>Manifest evidenze: {currentEvidence.records.length} riferimenti (solo hash e pagine; nessun allegato persistito).</p>{/if}
 <label>Nome <input maxlength="120" bind:value={checkpointName}/></label>
 <button disabled={!draft.trim()||!instruction.trim()||!checkpointName.trim()} onclick={()=>persist('create')}>Salva nuovo checkpoint</button>
 <button disabled={!checkpoint||!draft.trim()||!instruction.trim()||!checkpointName.trim()} onclick={()=>persist('update')}>Aggiorna checkpoint {checkpoint?.name??''}</button>
 {#if checkpointCurrent&&checkpoint}<p>Revisione salvata {checkpoint.revision} · {checkpoint.approved_count}/{checkpoint.total} approvati.</p>
 {#each checkpoint.request.plan.steps.slice(0,checkpoint.approved_count) as n (n.id)}<label><input type="checkbox" bind:group={selectedNodes} value={n.id} onchange={()=>publishConsent=false}/>{n.title}</label>{/each}
 <label><input type="checkbox" bind:checked={publishConsent}/> Confermo il ricalcolo e l'esportazione/pubblicazione dei nodi selezionati.</label>
 <button disabled={!publishConsent||!selectedNodes.length} onclick={()=>persist('select')}>Esporta selezione</button>
 <button disabled={!publishConsent||selectedNodes.length!==1} onclick={()=>persist('publish')}>Pubblica singola mesh diretta</button>
 <small>La pubblicazione richiede un derivato diretto della radice e lo stesso stato del progetto salvato. Gli altri nodi sono esportabili separatamente.</small>{/if}
 </fieldset></details>
 {#if advanced}<p>Fino a otto nodi in ordine topologico. Ogni nodo usa riferimenti espliciti a un progetto o una mesh precedente. Le revisioni ricalcolano la catena in memoria. Il kit finale contiene le geometrie e gli snapshot, senza modificare il progetto corrente.</p>{/if}
 <fieldset disabled={busy||pending}>
  {#if !draft.trim()}<h3>Da dove vuoi iniziare?</h3><div class="templates">{#each TEMPLATES as t}<button type="button" onclick={()=>startTemplate(t.id)}><strong>{t.title}</strong><small>{t.description}</small><small>{t.requiresMesh?'Richiede un modello 3D':'Non richiede un modello 3D'} · Esempio locale, senza costi AI</small></button>{/each}</div>{/if}
  {#if questions.length}<div class="next-tip"><strong>Servono alcune informazioni</strong><ul>{#each questions as q}<li>{q}</li>{/each}</ul><p>Aggiungi le risposte nella descrizione e prepara una nuova proposta.</p></div>{/if}
  <label>Che cosa vuoi ottenere?<textarea placeholder="Per esempio: crea un tubo curvo con diametro interno 6 mm" rows="4" maxlength="5000" bind:value={instruction} oninput={invalidate}></textarea></label>
  <label>Modello 3D di partenza <select bind:value={assetId} onchange={invalidate}><option value="">Nessun modello</option>{#each assets as a (a.id)}<option value={a.id}>{a.name} · {a.mm_per_unit} mm/u</option>{/each}</select></label>
  {#if selected}<p>Scala: {selected.mm_per_unit} mm/unità; coordinate locali.</p>{/if}
  <button onclick={()=>run('prepare')} disabled={!instruction.trim()}>Prepara proposta con AI</button>{#if advanced}<button onclick={example}>Carica esempio manuale</button>{/if}<small>La preparazione è locale; l'invio all'AI richiede un consenso separato.</small>
 </fieldset>
 {#if pkg&&prepared}<details><summary>Testo esatto da inviare</summary><p>{pkg.note}</p><textarea readonly rows="8" value={pkg.system+'\n\n'+pkg.user}></textarea></details>
 <fieldset disabled={busy||pending}><label>Servizio AI <select bind:value={profile} onchange={()=>consent=false}><option value="">Seleziona</option>{#each profiles as p (p.id)}<option value={p.id} disabled={!p.ready}>{p.label} · {p.model}</option>{/each}</select></label><label><input type="checkbox" bind:checked={consent}/> Approvo l'invio del testo e dei metadati al provider selezionato. Possibili costi.</label><button disabled={!consent||!profile} onclick={()=>run('generate')}>Genera piano AI</button></fieldset>{/if}
 <details><summary>Aggiungi immagini o documenti (facoltativo)</summary><UnifiedEvidencePanel disabled={busy||pending} externalStamp={stamp()} project={snapshotProject??project} {instruction} {assetId} {profiles} onPlan={(p,e)=>{draft=JSON.stringify(p,null,2);invalidate();evidence=e;evidenceStamp=provenanceStamp()}}/></details>
 {#if draft.trim()||advanced}<WorkflowGraphEditor {advanced} {loadSource} sourceStampKey={stamp()} onPending={v=>pending=v} raw={draft} disabled={busy} approvedCount={current?approved.length:0} nextId={current?review?.next?.id??null:null} hasRootAsset={!!selected} projectId={project.id} rootAsset={selected??null} onChange={(value)=>{draft=value;pending=false;invalidate()}}/>{/if}
 <fieldset disabled={busy||pending}>{#if advanced}<details><summary>Piano JSON avanzato</summary><label>Modifica piano<textarea rows="16" bind:value={draft} oninput={invalidate}></textarea></label></details>{/if}
 <button class="primary" disabled={!guidance.canReview} onclick={()=>{void run('review')}}>Calcola e controlla</button>{#if advanced}<button disabled={!approved.length} onclick={clearApprovals}>Revoca tutte le approvazioni</button>{/if}</fieldset>

 {#if busy}<p>Ricalcolo locale della catena…</p>{/if}{#if error}<p role="alert">Non è stato possibile completare questa operazione: {error}. Controlla il modello e le dimensioni, poi riprova. Se il problema persiste, usa gli strumenti avanzati.</p>{/if}
 {#if current&&review}<p>{review.approved_count}/{review.total} nodi approvati.</p>
  {#if review.next}<h3>{review.next.title}</h3><p>{review.next.review.note}</p>
   {#each review.next.review.blockers as b}<p role="alert">Bloccante: {b}</p>{/each}{#each review.next.review.warnings as w}<p>Avvertenza: {w}</p>{/each}
   <details><summary>Dettagli del controllo tecnico</summary><textarea readonly rows="12" value={JSON.stringify(review.next.review.report,null,2)}></textarea></details>
   {#if review.next.review.output==='asset'}<button disabled={busy||pending||!!review.next.review.blockers.length} onclick={()=>showPreview(review!.next!.id)}>Mostra il risultato in 3D</button>{/if}
   <label><input type="checkbox" bind:checked={nodeConsent} disabled={busy||pending||!!review.next.review.blockers.length}/> Ho esaminato la ricetta e il rapporto di questo nodo.</label><button disabled={busy||pending||!nodeConsent||!!review.next.review.blockers.length} onclick={approve}>Approva e passa al prossimo</button>
  {:else if review.complete}<p>Tutti i nodi approvati. Lo ZIP contiene artefatti e snapshot indipendenti, non un progetto applicato automaticamente.</p><label><input type="checkbox" bind:checked={exportConsent} disabled={busy||pending}/> Approvo il ricalcolo finale e l'esportazione.</label><button disabled={busy||pending||!exportConsent} onclick={()=>run('export')}>Scarica il kit completo</button>{/if}
  {#if previews.length}<details><summary>Rivedi un risultato 3D precedente</summary><label>Lavorazione <select bind:value={previewId} disabled={busy||pending}><option value="">Scegli</option>{#each previews as n}<option value={n.id}>{n.title}</option>{/each}</select></label><button disabled={busy||pending||!previewId} onclick={()=>showPreview(previewId)}>Apri anteprima</button></details>{/if}
  {#if mesh}<h4>Anteprima: {previewTitle}</h4>{#key mesh}<OrganicViewport blob={mesh}/>{/key}<button onclick={()=>{mesh=null;previewTitle=''}}>Chiudi anteprima</button>{/if}
  <button disabled={busy||pending||!approved.length} onclick={back}>Torna alla lavorazione precedente</button>
  <details><summary>Manifest delle revisioni</summary><textarea readonly rows="10" value={JSON.stringify(review,null,2)}></textarea></details>
 {:else if approved.length}<p>Revisione non corrente. Ricalcola o azzera le approvazioni.</p>{/if}
 {#if result}<p role="status">{result}</p>{/if}
 {#if draft.trim()}<details><summary>Inizia un altro lavoro</summary><p>Il piano aperto e le sue approvazioni verranno rimossi dalla sessione. I salvataggi già archiviati rimangono disponibili.</p><label><input type="checkbox" bind:checked={resetConfirm} disabled={busy||pending}/> Confermo di voler chiudere il piano aperto.</label><button disabled={busy||pending||!resetConfirm} onclick={resetPlan}>Nuovo lavoro</button></details>{/if}
</section>
<style>.guide-header{display:flex;justify-content:space-between;align-items:start;gap:12px;flex-wrap:wrap}.guide-header h2{margin:0}.guide-header p{margin:6px 0}.mode{white-space:nowrap}.guide-steps{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;list-style:none;padding:0}.guide-steps li{border:1px solid #71849866;padding:8px;border-radius:8px;display:flex;align-items:center;gap:6px;font-size:.85rem}.guide-steps span{font-weight:bold}.guide-steps .current{border:2px solid #548db8;font-weight:600}.guide-steps .done{border-color:#6c8c69}.next-tip{border-left:3px solid #548db8;padding:8px 12px}.templates{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px}.templates button{padding:12px;text-align:left;border:1px solid #71849866;border-radius:8px}.templates small{display:block;margin-top:6px}.primary{padding:10px 16px;font-weight:600}.workflow progress{max-width:100%;margin-left:8px}.workflow details{margin:10px 0}.workflow summary{cursor:pointer;font-weight:600}@media(max-width:600px){.guide-steps{grid-template-columns:1fr 1fr}}.workflow{border:1px solid #8886;border-radius:8px;padding:12px;margin:16px 0}fieldset{border:0;padding:0;margin:10px 0}label{display:block;margin:8px 0}textarea{display:block;width:100%;box-sizing:border-box;font-family:monospace}button{margin:4px}li{margin:5px 0}small{opacity:.8}</style>
