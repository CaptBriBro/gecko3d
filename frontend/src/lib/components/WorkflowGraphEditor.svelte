<script lang="ts">
 import {defaultPosition,movePosition,zoomLevel,edgePath,BOARD_WIDTH,BOARD_HEIGHT,type Point} from '$lib/workflow/layout';
 import WorkflowDerivedPicker from './WorkflowDerivedPicker.svelte';
 import WorkflowGridPicker from './WorkflowGridPicker.svelte';
 import type {OrganicAsset,OrganicPick} from '$lib/models/organic';
 import {applyGridPick} from '$lib/workflow/inspector';
 import WorkflowParameterInspector from './WorkflowParameterInspector.svelte';
 import type {UnifiedKind,SurfaceSource} from '$lib/models/unified';
 import {parseGraph,editGraph,graphEdges,descendants,inputChoices,needsMesh,KINDS,LABELS,connectPort,canConnectPort,outputPorts,type EdgeKind,type Edit} from '$lib/workflow/graph';
 let {raw,onChange,disabled=false,approvedCount=0,nextId=null,hasRootAsset=false,projectId='',rootAsset=null,advanced=false,onPending=()=>{},loadSource=undefined,sourceStampKey=''}:{raw:string;onChange:(raw:string)=>void;disabled?:boolean;approvedCount?:number;nextId?:string|null;hasRootAsset?:boolean;projectId?:string;rootAsset?:OrganicAsset|null;advanced?:boolean;onPending?:(pending:boolean)=>void;loadSource?:(id:string)=>Promise<Blob>;sourceStampKey?:string}=$props();
 let parsed=$derived(parseGraph(raw));let plan=$derived(parsed.plan);let selectedId=$state('');let kind=$state<UnifiedKind>('shell');let editError=$state('');let actionText=$state('');let newTitle=$state('');let newId=$state('');let sourceStamp=$state('');let recipeMode=$state<'form'|'json'>('form');let surface=$state<SurfaceSource|null>(null);
 let chosen=$derived(plan?.steps.find(n=>n.id===selectedId)??plan?.steps[0]);
 let edges=$derived(plan?graphEdges(plan):[]);let affected=$derived(plan&&chosen?descendants(plan,chosen.id):[]);let choices=$derived(plan&&chosen?inputChoices(plan,chosen.id):{project:[],asset:[],after:[]});
 let offsets=$state<Record<string,Point>>({});let zoom=$state(1);let drag:{id:string;start:Point;x:number;y:number;pointer:number}|null=null;
 let pendingPort=$state<{id:string;kind:EdgeKind}|null>(null);
 $effect(()=>{raw;pendingPort=null;});
 const portLabel:Record<EdgeKind,string>={project:'Progetto',asset:'Modello 3D',after:'Ordine'};
 function startPort(id:string,k:EdgeKind){if(disabled||hasDraft)return;pendingPort={id,kind:k};editError='';}
 function finishPort(id:string){if(!pendingPort||!plan||disabled||hasDraft)return;try{const next=connectPort(plan,pendingPort.id,id,pendingPort.kind);pendingPort=null;editError='';onChange(JSON.stringify(next,null,2));}catch(e){editError=String(e)}}
 let positions=$derived(Object.fromEntries(['root',...(plan?.steps??[]).map(n=>n.id)].map((id,i)=>[id,offsets[id]??defaultPosition(i)])));
 function dragStart(e:PointerEvent,id:string){if(disabled||e.button!==0)return;drag={id,start:positions[id],x:e.clientX,y:e.clientY,pointer:e.pointerId};(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);}
 function dragMove(e:PointerEvent){if(!drag||drag.pointer!==e.pointerId)return;offsets={...offsets,[drag.id]:movePosition(drag.start,e.clientX-drag.x,e.clientY-drag.y,zoom)};}
 function dragEnd(e:PointerEvent){if(drag?.pointer===e.pointerId)drag=null;}
 function resetLayout(){offsets={};zoom=1;}
 const name=(id:string)=>id==='root'?'Modello / progetto iniziale':plan?.steps.find(s=>s.id===id)?.title??id;

 const colors={project:'#8bb5e2',asset:'#74c4a4',after:'#e4b85f'};

 let hasDraft=$derived(!!chosen&&sourceStamp===JSON.stringify(chosen)&&(actionText!==JSON.stringify(chosen.action,null,2)||JSON.stringify(surface)!==JSON.stringify(chosen.surface_source??null)));
 $effect(()=>{onPending(hasDraft)});
 function choose(id:string){if(hasDraft&&id!==chosen?.id){editError='Applica o annulla prima la bozza della ricetta.';return}selectedId=id;editError='';}
 $effect(()=>{const s=chosen?JSON.stringify(chosen):'';if(sourceStamp!==s){sourceStamp=s;newTitle=chosen?.title??'';newId=chosen?.id??'';actionText=chosen?JSON.stringify(chosen.action,null,2):'';surface=chosen?.surface_source??null;}});
 function change(e:Edit){if(!plan||disabled)return;if(hasDraft&&!(e.type==='update'&&e.patch.action)){editError='Applica o annulla prima la bozza della ricetta.';return;}try{const next=editGraph(plan,e);if(e.type==='rename')selectedId=e.newId;else if(e.type==='add')selectedId=next.steps.at(-1)!.id;else if(e.type==='remove')selectedId='';editError='';onChange(JSON.stringify(next,null,2));}catch(e){editError=String(e)}}
 function action(){if(!chosen)return;try{change({type:'update',id:chosen.id,patch:{action:JSON.parse(actionText),surface_source:surface}})}catch(e){editError=String(e)}}
 function pickGrid(p:OrganicPick,binding?:SurfaceSource){if(disabled||!chosen||!['surface_grid','surface_opening'].includes(chosen.action.kind))return;const ref=binding??(chosen.asset_from==='root'&&rootAsset?{sha256:rootAsset.sha256,mm_per_unit:rootAsset.mm_per_unit}:null);if(!ref)return;try{const a=JSON.parse(actionText);actionText=JSON.stringify(applyGridPick(a,p,ref.mm_per_unit),null,2);surface=ref;editError=''}catch(e){editError=String(e)}}
 function cancel(){if(chosen){actionText=JSON.stringify(chosen.action,null,2);surface=chosen.surface_source??null;}}
 function start(){if(disabled)return;onChange(JSON.stringify({message:'Workflow manuale',steps:[{id:'step_1',title:LABELS[kind],project_from:'root',asset_from:needsMesh(kind)?'root':null,after:[],action:{kind,...(kind==='organic_enclosure'?{recipe:{},placement:{}}:{options:{}})}}]},null,2));selectedId='step_1';editError=''}
</script>
<section class="dag" aria-label="Editor visuale workflow">
 <header><div><h3>{advanced?"Editor delle dipendenze":"Le tue lavorazioni"}</h3><p>Seleziona una lavorazione per modificare le dimensioni. Cambiare il piano richiede una nuova verifica.</p></div><span class="count">{plan?.steps.length??0}/8 nodi</span></header>
 {#if !plan}
  {#if raw.trim()}<p role="alert">{parsed.errors.join(' ')}</p><small>Correggi il piano JSON sottostante. Nessuna modifica automatica.</small>{:else}<label>Prima lavorazione <select bind:value={kind} disabled={disabled}>{#each KINDS as k}<option value={k}>{LABELS[k]}</option>{/each}</select></label><button disabled={disabled} onclick={start}>Crea workflow manuale</button>{/if}
 {:else if !plan.steps.length}<p>Il piano contiene domande: risolvile nel JSON prima di aggiungere lavorazioni.</p>
 {:else}
  {#if advanced}<div class="legend"><span style:color={colors.project}>● Progetto</span><span style:color={colors.asset}>● Mesh</span><span style:color={colors.after}>● Ordine</span></div>{/if}
  <div class="editor" class:guided={!advanced}>
   {#if advanced}<div>
    <div class="actions"><button onclick={()=>zoom=zoomLevel(zoom-.1)} aria-label="Riduci zoom">−</button><span>{Math.round(zoom*100)}%</span><button onclick={()=>zoom=zoomLevel(zoom+.1)} aria-label="Aumenta zoom">+</button><button onclick={resetLayout}>Ripristina disposizione</button></div>
    <p><small>Trascina la maniglia dei nodi; scorri il riquadro per navigare. Lo spostamento non cambia la ricetta.</small></p>
    <details><summary>Collega due lavorazioni</summary><p>Scegli un’uscita, poi la lavorazione che deve riceverla. Solo i collegamenti compatibili sono disponibili.</p>
      {#each ['root',...plan.steps.map(n=>n.id)] as id}<div class="actions"><strong>{name(id)}</strong>{#each outputPorts(plan,id) as k}<button type="button" disabled={disabled||hasDraft} aria-pressed={pendingPort?.id===id&&pendingPort?.kind===k} onclick={()=>startPort(id,k)}>{portLabel[k]}</button>{/each}</div>{/each}
      {#if pendingPort}<p role="status">Collega {name(pendingPort.id)} — {portLabel[pendingPort.kind]} a:</p><div class="actions">{#each plan.steps as n}{#if canConnectPort(plan,pendingPort.id,n.id,pendingPort.kind)}<button type="button" disabled={disabled||hasDraft} onclick={()=>finishPort(n.id)}>{n.title}</button>{/if}{/each}<button onclick={()=>pendingPort=null}>Annulla collegamento</button></div>{/if}
    </details>
    <div class="scroll-board"><div style:width={`${BOARD_WIDTH*zoom}px`} style:height={`${BOARD_HEIGHT*zoom}px`}>
    <div class="canvas" style:width={`${BOARD_WIDTH}px`} style:height={`${BOARD_HEIGHT}px`} style:transform={`scale(${zoom})`}>
      <svg aria-hidden="true" viewBox={`0 0 ${BOARD_WIDTH} ${BOARD_HEIGHT}`}><defs><marker id="dag-arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#aebfd0"/></marker></defs>
      {#each edges as edge}<path d={edgePath(positions[edge.from],positions[edge.to],edge.kind==='project'?-24:edge.kind==='asset'?0:24)} stroke={colors[edge.kind]} stroke-width="2" stroke-dasharray={edge.kind==='after'?'4 3':undefined} fill="none" marker-end="url(#dag-arrow)" opacity={chosen?.id===edge.to||chosen?.id===edge.from?1:.6}/>{/each}</svg>
      <div class="node root" style:left={`${positions.root.x}px`} style:top={`${positions.root.y}px`}><strong>Progetto iniziale</strong><small>{hasRootAsset?'Modello 3D selezionato':'Nessun modello 3D'}</small></div>
      <div class="ports" style:left={`${positions.root.x}px`} style:top={`${positions.root.y+64}px`}>{#each outputPorts(plan,'root') as k}<button disabled={disabled||hasDraft} aria-pressed={pendingPort?.id==='root'&&pendingPort?.kind===k} onclick={()=>startPort('root',k)}>{portLabel[k]} ↗</button>{/each}</div>
      {#each plan.steps as n,i (n.id)}
       <div class="node" class:active={chosen?.id===n.id} style:left={`${positions[n.id].x}px`} style:top={`${positions[n.id].y}px`}>
       <button class="node-select" disabled={disabled} aria-pressed={chosen?.id===n.id} onclick={()=>choose(n.id)}><strong>{i+1}. {n.title}</strong><small>{LABELS[n.action.kind]} · {i<approvedCount?'Approvato':nextId===n.id?'Da controllare':'In attesa'}</small></button>
       <button class="handle" type="button" aria-label={'Sposta '+n.title} title="Trascina per spostare; usa le frecce da tastiera" disabled={disabled} onpointerdown={e=>dragStart(e,n.id)} onpointermove={dragMove} onpointerup={dragEnd} onpointercancel={dragEnd} onlostpointercapture={dragEnd} onkeydown={e=>{const d:Record<string,[number,number]>={ArrowLeft:[-20,0],ArrowRight:[20,0],ArrowUp:[0,-20],ArrowDown:[0,20]};if(d[e.key]){e.preventDefault();offsets={...offsets,[n.id]:movePosition(positions[n.id],...d[e.key],1)}}}}>⠿</button></div>
       <div class="ports" style:left={`${positions[n.id].x}px`} style:top={`${positions[n.id].y+64}px`}>{#each outputPorts(plan,n.id) as k}<button disabled={disabled||hasDraft} aria-pressed={pendingPort?.id===n.id&&pendingPort?.kind===k} onclick={()=>startPort(n.id,k)}>{portLabel[k]} ↗</button>{/each}{#if pendingPort&&canConnectPort(plan,pendingPort.id,n.id,pendingPort.kind)}<button class="port-target" disabled={disabled||hasDraft} onclick={()=>finishPort(n.id)}>Collega qui</button>{/if}</div>
      {/each}
    </div></div></div>
   </div>{:else}<div class="guided-list" aria-label="Elenco lavorazioni">{#each plan.steps as n,i (n.id)}<button class:active={chosen?.id===n.id} disabled={disabled} aria-pressed={chosen?.id===n.id} onclick={()=>choose(n.id)}><strong>{i+1}. {n.title}</strong><small>{i<approvedCount?'✓ Controllato e approvato':nextId===n.id?'Da controllare':'In attesa'}</small></button>{/each}</div>{/if}
   {#if chosen}<div class="inspector">{#if hasDraft}<p role="status">Modifiche non salvate. Salvale o annullale prima di continuare.</p>{/if}
    <h4>{chosen.title}</h4>{#if advanced}
    <label>Titolo <input maxlength="200" bind:value={newTitle} disabled={disabled}/></label><button disabled={disabled||newTitle===chosen.title} onclick={()=>change({type:'update',id:chosen!.id,patch:{title:newTitle}})}>Aggiorna titolo</button>
    <label>ID <input maxlength="32" bind:value={newId} disabled={disabled}/></label><button disabled={disabled||newId===chosen.id} onclick={()=>change({type:'rename',id:chosen!.id,newId})}>Rinomina e aggiorna collegamenti</button>
    <label>Ingresso progetto <select disabled={disabled} value={chosen.project_from??'root'} onchange={e=>change({type:'update',id:chosen!.id,patch:{project_from:e.currentTarget.value}})}>{#each choices.project as x}<option value={x}>{name(x)}</option>{/each}</select></label>
    {#if needsMesh(chosen.action.kind)}<label>Ingresso mesh <select disabled={disabled} value={chosen.asset_from??'root'} onchange={e=>change({type:'update',id:chosen!.id,patch:{asset_from:e.currentTarget.value}})}>{#each choices.asset as x}<option value={x}>{name(x)}</option>{/each}</select></label>{#if chosen.asset_from==='root'&&!hasRootAsset}<p role="status">Seleziona un asset radice nel pannello superiore.</p>{/if}{/if}
    <fieldset disabled={disabled}><legend>Dipendenze di ordine (after)</legend>{#each choices.after as x}<label><input type="checkbox" checked={chosen.after?.includes(x)??false} onchange={e=>change({type:'update',id:chosen!.id,patch:{after:e.currentTarget.checked?[...(chosen!.after??[]),x]:(chosen!.after??[]).filter(y=>y!==x)}})}/>{name(x)}</label>{:else}<small>Nessun nodo precedente.</small>{/each}</fieldset>
    {/if}<h4>Dimensioni e impostazioni</h4>
    {#if advanced}<div class="actions" aria-label="Modalità modifica ricetta"><button aria-pressed={recipeMode==='form'} disabled={disabled} onclick={()=>recipeMode='form'}>Parametri</button><button aria-pressed={recipeMode==='json'} disabled={disabled} onclick={()=>recipeMode='json'}>JSON avanzato</button></div>{/if}
    {#if !advanced||recipeMode==='form'}{#key chosen.id}<WorkflowParameterInspector raw={actionText} onDraft={v=>actionText=v} {disabled} simple={!advanced}/>{/key}{:else}<label>Ricetta JSON<textarea rows="10" bind:value={actionText} disabled={disabled}></textarea></label>{/if}
    {#if ['surface_grid','surface_opening'].includes(chosen.action.kind)&&chosen.asset_from==='root'&&rootAsset&&projectId}
      {#key `${projectId}:${rootAsset.id}:${rootAsset.sha256}:${rootAsset.mm_per_unit}:${chosen.id}`}<WorkflowGridPicker {projectId} asset={rootAsset} onPick={p=>pickGrid(p)} {disabled}/>{/key}
    {:else if ['surface_grid','surface_opening'].includes(chosen.action.kind)&&rootAsset&&loadSource&&chosen.asset_from&&chosen.asset_from!=='root'}
      {#key `${sourceStampKey}:${chosen.id}`}<WorkflowDerivedPicker load={()=>loadSource!(chosen!.id)} scale={rootAsset.mm_per_unit} onPick={pickGrid} {disabled}/>{/key}
    {:else if ['surface_grid','surface_opening'].includes(chosen.action.kind)}<small>Seleziona il modello di partenza e approva le lavorazioni precedenti.</small>{/if}
    {#if surface}<p role="status">Superficie associata al modello scelto. Se la geometria cambia, dovrai selezionarla di nuovo.</p>{#if advanced&&!chosen.surface_required}<button disabled={disabled} onclick={()=>surface=null}>Usa coordinate manuali (rimuove il riferimento)</button>{/if}{/if}
    <button disabled={disabled||!hasDraft} onclick={action}>Salva modifiche</button><button disabled={disabled||!hasDraft} onclick={cancel}>Annulla modifiche</button>
    {#if advanced}<div class="actions"><button disabled={disabled} onclick={()=>change({type:'move',id:chosen!.id,delta:-1})}>↑ Sposta prima</button><button disabled={disabled} onclick={()=>change({type:'move',id:chosen!.id,delta:1})}>↓ Sposta dopo</button><button disabled={disabled||affected.length>0||plan!.steps.length===1} onclick={()=>change({type:'remove',id:chosen!.id})}>Rimuovi nodo</button></div>
    <small>Discendenti: {affected.join(', ')||'nessuno'}. Il backend revoca comunque l'intero prefisso approvato.</small>{/if}
   </div>{/if}
  </div>
  {#if advanced}<label>Aggiungi lavorazione <select bind:value={kind} disabled={disabled}>{#each KINDS as k}<option value={k}>{LABELS[k]}</option>{/each}</select></label><button disabled={disabled||plan.steps.length>=8} onclick={()=>change({type:'add',kind})}>Aggiungi nodo</button><small>Le nuove ricette sono bozze: completare i parametri necessari prima della revisione.</small>{/if}
 {/if}
 {#if editError}<p role="alert">{editError}</p>{/if}
</section>
<style>
 .ports{position:absolute;width:220px;display:flex;flex-wrap:wrap;gap:2px;z-index:2}.dag .ports button{font-size:.68rem;padding:3px 4px;margin:0;background:#354b5f;color:#fff;border:1px solid #718498;border-radius:4px}.dag .ports button[aria-pressed=true],.dag .ports button.port-target{border:2px solid #e4b85f}.scroll-board{max-height:520px;overflow:auto;border:1px solid #71849866;border-radius:8px}.canvas{transform-origin:top left}.canvas .node{left:auto;width:220px;height:64px;display:flex;flex-direction:row;align-items:center;padding:5px}.canvas .node.root{display:flex;flex-direction:column;align-items:start;justify-content:center}.node-select{min-width:0;flex:1;background:transparent;color:inherit;border:0;text-align:left;overflow:hidden}.node-select strong,.node-select small{display:block;overflow:hidden;text-overflow:ellipsis}.handle{touch-action:none;cursor:grab;color:inherit;background:#455666;border:0;border-radius:4px;padding:8px}.guided-list{display:grid;gap:8px}.guided-list button{text-align:left;padding:10px;border:1px solid #71849866;border-radius:8px}.guided-list button.active{border:2px solid #548db8}.guided-list small{display:block;margin-top:3px}.editor.guided{grid-template-columns:minmax(150px,1fr) minmax(200px,2fr)}.dag{border:1px solid #71849866;border-radius:10px;padding:14px;margin:12px 0}.dag header{display:flex;justify-content:space-between;align-items:start;gap:12px}.dag h3,.dag h4{margin:0 0 7px}.dag p{margin:6px 0}.count{white-space:nowrap;font-size:.8rem}.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:.8rem;margin:10px 0}.editor{display:grid;grid-template-columns:minmax(260px,1fr) minmax(240px,1fr);gap:14px;align-items:start}.canvas{position:relative;background:#172431;border:1px solid #455666;border-radius:8px;overflow:hidden}.canvas svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.node{position:absolute;left:35.5%;width:61%;box-sizing:border-box;height:53px;padding:6px 8px;display:flex;flex-direction:column;justify-content:center;text-align:left;background:#2b3d4d;color:#eef3f8;border:1px solid #63778a;border-radius:7px;overflow:hidden;margin:0}.node strong,.node small{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}.node.active{border:2px solid #e4b85f}.node.root{background:#263e39}.inspector{min-width:0}.inspector label,.dag>label{display:block;margin:7px 0}.inspector input:not([type=checkbox]),.inspector select,.inspector textarea{width:100%;box-sizing:border-box}.inspector textarea{font-family:monospace}.inspector fieldset{margin:10px 0;border:1px solid #71849866}.actions{display:flex;flex-wrap:wrap}.dag button:not(.node){margin:3px}.dag [role=alert]{color:#e07777}@media(max-width:700px){.editor,.editor.guided{grid-template-columns:1fr}}
</style>
