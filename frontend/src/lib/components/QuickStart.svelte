<script lang="ts">
 import {readDraft,type DraftKind,type DraftRecord} from '$lib/workflow/guidedDraft';
 import GuidedDraftPanel from './GuidedDraftPanel.svelte';
 import QuickElectronicsCase from './QuickElectronicsCase.svelte';
 import QuickBox from './QuickBox.svelte';
 import QuickComponent from './QuickComponent.svelte';
 import QuickWire from './QuickWire.svelte';
 import {onMount} from 'svelte';
 import {api,download} from '$lib/services/api';
 import type {Project,CadObject,Mesh,CircuitResult} from '$lib/models/project';
 import type {OrganicAsset} from '$lib/models/organic';
 import {uid} from '$lib/models/project';
 import {dimensionError,makeSolid,cadFingerprint,electricalSummary,importError,isCurrent,type Dimensions,type Shape} from '$lib/workflow/quickstart';
 import Viewport from './Viewport.svelte';
 import OrganicViewport from './OrganicViewport.svelte';
 import UnifiedWorkflowPanel from './UnifiedWorkflowPanel.svelte';
 import type {TemplateId} from '$lib/workflow/guide';
 import {GUIDED_PATHS} from '$lib/workflow/guidedBuild';
 let {project,onNavigate,onGuard=()=>{},onApply,onAddToScene}:{project:Project;onNavigate:(tab:string)=>void;onGuard?:(guard:'none'|'busy'|'workflow')=>void;onApply:(expected:Project,next:Project)=>void;onAddToScene?:(parts:CadObject[])=>void}=$props();
 let task=$state<'home'|'cad'|'box'|'electrical'|'electronics-case'|'organic'|'workflow'>('home');
 let shape=$state<Shape>('box'),dims=$state<Dimensions>({width:40,depth:30,height:10,diameter:30});
 let cad=$state<{object:CadObject;meshes:Mesh[];stamp:string}|null>(null),circuit=$state<CircuitResult|null>(null),circuitStamp=$state('');
 let assets=$state<OrganicAsset[]>([]),assetId=$state(''),file=$state<File|null>(null),scale=$state<number|undefined>(undefined),confirmed=$state(false),blob=$state<Blob|null>(null),blobStamp=$state('');
 let dirty=$state(false),resumeSaved=$state(false),saved=$state<DraftRecord[]>([]),draftNotice=$state('');
 let busy=$state(false),error=$state(''),message=$state(''),templateId=$state<TemplateId>('shell'),workflowAsset=$state(''),leaveConfirmed=$state(false);
 let selected=$derived(assets.find(a=>a.id===assetId));
 let validCad=$derived(!!cad&&cad.stamp===cadFingerprint(shape,dims));
 $effect(()=>{if(cad&&!validCad){cad=null;message="Misure cambiate. Calcola di nuovo."}});
 let currentCircuit=$derived(circuitStamp===JSON.stringify(project)?circuit:null);
 let summary=$derived(currentCircuit?electricalSummary(project,currentCircuit):null);
 let cadError=$derived(dimensionError(shape,dims));
 let fileError=$derived(importError(file,scale,confirmed));
 const assetStamp=()=>JSON.stringify([project.id,selected?.id,selected?.sha256,selected?.mm_per_unit]);
 $effect(()=>{onGuard(busy?'busy':task==='workflow'||dirty?'workflow':'none')});
 const draftNames:Record<DraftKind,string>={cad:'Pezzo con misure',box:'Scatola con coperchio','electronics-case':'Contenitore per il circuito'};
 function listSaved(){const records:DraftRecord[]=[];let failures=0;for(const k of Object.keys(draftNames) as DraftKind[]){try{const r=readDraft(localStorage,project.id,k);if(r)records.push(r)}catch{failures++}}saved=records;draftNotice=failures?'Alcuni salvataggi non sono leggibili o la memoria del browser non è disponibile. Apri l’attività per controllarli.':'';}
 $effect(()=>{if(task==='home')listSaved()});
 $effect(()=>{if(!dirty)return;const handler=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=''};window.addEventListener('beforeunload',handler);return()=>window.removeEventListener('beforeunload',handler)});
 onMount(()=>{void refresh();return()=>onGuard('none')});
 async function refresh(){const pid=project.id;try{const a=await api.organicList(pid);if(pid===project.id)assets=a}catch(e){if(pid===project.id)error=String(e)}}
 function choose(t:typeof task){if(busy)return false;if(dirty&&t!==task&&!window.confirm('Le misure sono cambiate. Uscire senza salvarle?'))return false;if(task==='cad'&&t!=='cad'){shape='box';dims={width:40,depth:30,height:10,diameter:30};cad=null;}dirty=false;resumeSaved=false;error='';message='';leaveConfirmed=false;task=t;return true;}
 function openSaved(k:DraftKind){if(choose(k))resumeSaved=true;}
 function startWorkflow(id:TemplateId,asset=''){if(busy)return;templateId=id;workflowAsset=asset;choose('workflow')}
 async function calculate(){if(busy||cadError)return;busy=true;error='';message='';cad=null;const stamp=cadFingerprint(shape,dims);try{const object=makeSolid(shape,dims,uid()),r=await api.mesh([object]);if(!isCurrent(stamp,cadFingerprint(shape,dims)))throw Error('Le dimensioni sono cambiate. Calcola di nuovo.');if(r.errors.length||r.meshes.length!==1||r.meshes[0].id!==object.id)throw Error(r.errors.join(' · ')||'Nessuna geometria ricevuta.');cad={object,meshes:r.meshes,stamp};}catch(e){error=String(e)}finally{busy=false}}
 async function savePart(format:'stl'|'step'){if(!cad||!validCad||busy)return;busy=true;error='';const snapshot=cad;try{const b=await api.export([snapshot.object],[snapshot.object.id],format);if(!isCurrent(snapshot.stamp,cadFingerprint(shape,dims)))throw Error('Le dimensioni sono cambiate. Calcola di nuovo.');download(b,`${snapshot.object.type==='box'?'blocco':'cilindro'}.${format}`);message='File generato. Il progetto aperto non è stato modificato.'}catch(e){error=String(e)}finally{busy=false}}
 async function checkCircuit(){if(busy||!project.instances.length||!project.nets.length)return;busy=true;error='';circuit=null;const stamp=JSON.stringify(project);try{const r=await api.circuit(project);if(!isCurrent(stamp,JSON.stringify(project)))throw Error('Il progetto è cambiato. Ripeti il controllo.');circuit=r;circuitStamp=stamp}catch(e){error=String(e)}finally{busy=false}}
 function chooseFile(e:Event){file=(e.currentTarget as HTMLInputElement).files?.[0]??null;scale=undefined;confirmed=false;}
 async function importModel(){if(busy||fileError||!file||scale===undefined)return;busy=true;error='';message='';const pid=project.id;try{const a=await api.organicImport(pid,file,file.name.slice(0,160),scale,'local','original','');if(pid!==project.id)throw Error('Il progetto è cambiato. L’importazione appartiene al progetto precedente.');assets=[...assets.filter(x=>x.id!==a.id),a];assetId=a.id;file=null;confirmed=false;message='Modello importato. L’originale è conservato nell’archivio del progetto.';}catch(e){error=String(e)}finally{busy=false}}
 async function previewModel(){if(!selected||busy)return;busy=true;error='';blob=null;const stamp=assetStamp();try{const b=await api.organicDownload(project.id,selected.id);if(stamp!==assetStamp())throw Error('Modello cambiato. Apri di nuovo l’anteprima.');blob=b;blobStamp=stamp;}catch(e){error=String(e)}finally{busy=false}}
</script>
<section class="quick-start">
 {#if task!=='home'&&task!=='workflow'}<nav aria-label="Percorso di lavoro" class="row"><button disabled={busy} onclick={()=>choose('home')}>← Inizia qui</button><span> / {task==='cad'?'Pezzo con misure':task==='box'?'Scatola con coperchio':task==='electronics-case'?'Contenitore per il circuito':task==='electrical'?'Elettronica':'Modello 3D'}</span></nav>{/if}
 {#if task==='home'}
 <h2>Che cosa vuoi fare?</h2><p>Inizia con una delle attività qui sotto. Non servono codice, configurazione AI o conoscenze CAD per provare gli esempi.</p>
 {#if saved.length}<h3>Riprendi da dove eri rimasto</h3><div class="row">{#each saved as r (r.data.kind)}<button onclick={()=>openSaved(r.data.kind)}>Riprendi: {draftNames[r.data.kind]}</button>{/each}</div><p class="muted">Le misure sono salvate in questo browser. Ricalcola il risultato prima di scaricarlo.</p>{/if}{#if draftNotice}<p role="status">{draftNotice}</p>{/if}
 <div class="choices">
  <button onclick={()=>choose('cad')}><span class="category">OGGETTI</span><strong>Crea un pezzo con le tue misure</strong><small>Blocco o cilindro. Controlla l'anteprima e scarica il modello.</small></button>
  <button onclick={()=>choose('box')}><span class="category">CONTENITORI</span><strong>Crea una scatola con coperchio</strong><small>Scegli il tipo di apertura e personalizza le dimensioni.</small></button>
  <button onclick={()=>choose('electrical')}><span class="category">ELETTRONICA</span><strong>Aggiungi e collega componenti</strong><small>Scegli dalla libreria, disponi i componenti e controlla i collegamenti.</small></button>
  <button onclick={()=>choose('electronics-case')}><span class="category">ELETTRONICA + CAD</span><strong>Crea un contenitore per il circuito</strong><small>Usa le dimensioni dei componenti già inseriti e aggiungi gli accessi per cavi e pulsanti.</small></button>
 <button onclick={()=>choose('organic')}><span class="category">MODELLI 3D</span><strong>Importa e modifica un modello</strong><small>Apri un GLB, controlla la scala, crea un guscio o prepara un'analisi.</small></button>
 <button onclick={()=>{if(choose('home'))onNavigate('tripo-generate')}}><span class="category">MODELLI 3D · AI</span><strong>Genera un modello da foto con Tripo3D</strong><small>Una foto (o fronte, lati e retro) diventa un modello 3D da importare e stampare. Usa i crediti Tripo.</small></button>
 <button onclick={()=>{if(choose('home'))onNavigate('guide-track')}}><span class="category">{GUIDED_PATHS.track.category}</span><strong>{GUIDED_PATHS.track.title}</strong><small>{GUIDED_PATHS.track.description}</small></button>
 <button onclick={()=>{if(choose('home'))onNavigate('guide-terrarium')}}><span class="category">{GUIDED_PATHS.terrarium.category}</span><strong>{GUIDED_PATHS.terrarium.title}</strong><small>{GUIDED_PATHS.terrarium.description}</small></button>
 <button onclick={()=>{if(choose('home'))onNavigate('guide-castle')}}><span class="category">{GUIDED_PATHS.castle.category}</span><strong>{GUIDED_PATHS.castle.title}</strong><small>{GUIDED_PATHS.castle.description}</small></button>
 <button onclick={()=>{if(choose('home'))onNavigate('guide-brick')}}><span class="category">{GUIDED_PATHS.brick.category}</span><strong>{GUIDED_PATHS.brick.title}</strong><small>{GUIDED_PATHS.brick.description}</small></button>
  <button onclick={()=>startWorkflow('tube')}><span class="category">ESEMPIO</span><strong>Crea un tubo curvo</strong><small>Parti da un esempio con diametro e spessore modificabili.</small></button>
 </div><p class="muted">Le dimensioni iniziali degli esempi sono dimostrative. Puoi usare gli strumenti completi dalla barra laterale.</p>
 {:else if task==='cad'}
 <h2>Crea un pezzo</h2><p>1. Scegli la forma e le misure in millimetri. 2. Calcola. 3. Scarica il risultato.</p>
 <GuidedDraftPanel projectId={project.id} revision={project.revision} data={{kind:"cad",shape,dims}} autoRestore={resumeSaved} disabled={busy} onDirty={v=>dirty=v} onRestore={d=>{if(d.kind!=="cad")return;shape=d.shape;dims=d.dims;cad=null;error="";message=""}}/>
 <fieldset disabled={busy}><legend>Forma e dimensioni</legend><label>Forma <select bind:value={shape}><option value="box">Blocco rettangolare</option><option value="cylinder">Cilindro</option></select></label>
 <div class="fields">{#if shape==='box'}<label>Larghezza (mm)<input type="number" min=".1" max="1000" step=".1" bind:value={dims.width}/></label><label>Profondità (mm)<input type="number" min=".1" max="1000" step=".1" bind:value={dims.depth}/></label>{:else}<label>Diametro (mm)<input type="number" min=".1" max="1000" step=".1" bind:value={dims.diameter}/></label>{/if}<label>Altezza (mm)<input type="number" min=".1" max="1000" step=".1" bind:value={dims.height}/></label></div>
 <p class="muted">Il pezzo è pieno. Per un contenitore con pareti e coperchio torna alla scelta e apri il percorso dedicato.</p>{#if cadError}<p role="status">{cadError}</p>{/if}<button class="primary" disabled={!!cadError} onclick={calculate}>Calcola il modello</button></fieldset>
 {#if cad&&validCad}<h3>Risultato 3D</h3><div class="cad-view">{#key cad.stamp}<Viewport meshes={cad.meshes}/>{/key}</div><p>Il motore geometrico ha generato il pezzo. Ruota la vista per controllarlo. Non è una verifica di stampabilità.</p><div class="row">{#if onAddToScene}<button disabled={busy} class="primary" onclick={()=>onAddToScene([cad!.object])}>Aggiungi alla scena 3D</button>{/if}<button disabled={busy} class={onAddToScene?'':'primary'} onclick={()=>savePart('stl')}>Scarica STL per stampa</button><button disabled={busy} onclick={()=>savePart('step')}>Scarica STEP per CAD</button></div>{:else if cad}<p role="status">Le misure sono cambiate: ricalcola prima di scaricare.</p>{/if}
 <button disabled={busy} onclick={()=>onNavigate('cad')}>Apri CAD completo (contenitori, fori, giunti)</button>
 {:else if task==='box'}
 <QuickBox {project} onBusy={v=>busy=v} onDirty={v=>dirty=v} autoRestore={resumeSaved} {onAddToScene}/>
 <button disabled={busy} onclick={()=>onNavigate('cad')}>Apri strumenti CAD completi</button>
 {:else if task==='electrical'}
 <h2>Costruisci e controlla il circuito</h2><p>Questo controllo legge il progetto aperto senza cambiare cavi o componenti.</p><div class="row"><strong>{project.instances.length} componenti inseriti · {project.nets.length} collegamenti</strong></div>
 {#if !project.instances.length||!project.nets.length}<p>Inizia aggiungendo un componente qui sotto, poi collega i contatti.</p>{/if}
 <button class="primary" disabled={busy||!project.instances.length||!project.nets.length} onclick={checkCircuit}>Controlla i collegamenti</button>
 {#if summary&&currentCircuit}<h3>Esito del controllo</h3><p>{summary.errors.length} problemi rilevati · {summary.warnings.length} avvertenze</p>{#if summary.errors.length}<p class="error">Non alimentare il circuito prima di correggere i problemi indicati.</p>{/if}{#each summary.errors as w}<p class="error">{w.message}</p>{/each}{#each summary.warnings as w}<p class="warning">{w.message}</p>{/each}{#if summary.unverified.length}<p class="warning">Specifiche da verificare sui documenti originali: {summary.unverified.join(', ')}.</p>{/if}{#if !summary.errors.length}<p>Nessun errore rilevato dai controlli implementati. Non significa che il circuito sia sicuro o funzionante.</p>{/if}<details><summary>Dettagli e limiti</summary><p>{currentCircuit.note}</p></details>{:else if circuit}<p>Il progetto è cambiato. Ripeti il controllo.</p>{/if}
 <details open><summary>Aggiungi componenti</summary><QuickComponent {project} {onApply} externalBusy={busy} onBusy={v=>busy=v}/></details>
 <details><summary>Aggiungi o estendi un collegamento</summary><QuickWire {project} {onApply} externalBusy={busy} onBusy={v=>busy=v}/></details>
 <div class="row"><button disabled={busy} onclick={()=>onNavigate('electronics')}>Modifica componenti e collegamenti</button><button disabled={busy} onclick={()=>onNavigate('smart')}>Disponi i componenti passo dopo passo</button></div>
 <button disabled={busy||!project.instances.length} onclick={()=>choose('electronics-case')}>Crea il contenitore per questi componenti</button>
 {:else if task==='electronics-case'}
 <QuickElectronicsCase {project} onBusy={v=>busy=v} onDirty={v=>dirty=v} autoRestore={resumeSaved} {onAddToScene}/><button disabled={busy} onclick={()=>choose('electrical')}>Torna ai componenti e collegamenti</button><button disabled={busy} onclick={()=>onNavigate('smart')}>Apri progettista completo</button>
 {:else if task==='organic'}
 <h2>Apri un modello 3D</h2><p>Scegli un modello già presente oppure importa un GLB. L'importazione è locale, non usa Tripo o un provider AI.</p>
 <fieldset disabled={busy}><legend>Modelli già importati</legend><label>Modello<select bind:value={assetId}><option value="">Scegli un modello</option>{#each assets as a (a.id)}<option value={a.id}>{a.name} · {a.mm_per_unit} mm/unità</option>{/each}</select></label></fieldset>
 <details><summary>Importa un nuovo file GLB</summary><fieldset disabled={busy}><label>File GLB (max 64 MiB)<input type="file" accept=".glb,model/gltf-binary" onchange={chooseFile}/></label><label>Scala: millimetri per unità del file<input type="number" min="0.000001" max="1000000" step="any" bind:value={scale} oninput={()=>confirmed=false}/></label><p class="muted">Se il file usa metri, inserisci 1000; se usa millimetri, inserisci 1. Se non conosci l'unità, verifica una misura nota nel programma di origine prima di continuare.</p><label class="check"><input type="checkbox" bind:checked={confirmed}/> Ho verificato la scala e voglio archiviare questo file nel progetto.</label>{#if fileError}<small>{fileError}</small>{/if}<button class="primary" disabled={!!fileError} onclick={importModel}>Importa originale</button></fieldset></details>
 {#if selected}<p>Modello selezionato: <strong>{selected.name}</strong> · {selected.mm_per_unit} mm/unità. La scala rimane quella archiviata.</p><button disabled={busy} onclick={previewModel}>Mostra il modello 3D</button>{#if blob&&blobStamp===assetStamp()}{#key blob}<OrganicViewport {blob}/>{/key}{/if}<h3>Che cosa vuoi ottenere?</h3><div class="row"><button class="primary" disabled={busy} onclick={()=>startWorkflow('shell',selected!.id)}>Svuota e prepara per la stampa</button><button disabled={busy} onclick={()=>startWorkflow('grid',selected!.id)}>Svuota e trafora una parete</button><button disabled={busy} onclick={()=>startWorkflow('opening',selected!.id)}>Crea un foro o una finestra (modello già cavo)</button><button disabled={busy} onclick={()=>startWorkflow('analysis',selected!.id)}>Controlla per la stampa</button></div><p class="muted">Le lavorazioni richiedono un modello compatibile; il motore verifica la geometria. L'originale non viene sovrascritto.</p>{/if}
 <button disabled={busy} onclick={()=>onNavigate('organic')}>Apri strumenti 3D completi</button>
 {:else}
 <details><summary>Torna alla scelta delle attività</summary><p>Salva prima il piano nel pannello dei salvataggi. Tornare alla scelta chiude il piano aperto, ma conserva i checkpoint già salvati.</p><label class="check"><input type="checkbox" bind:checked={leaveConfirmed}/> Confermo di chiudere il piano aperto.</label><button disabled={!leaveConfirmed} onclick={()=>choose('home')}>Torna alla scelta</button></details>
 <UnifiedWorkflowPanel {project} initialAssetId={workflowAsset} initialTemplate={templateId}/>
 {/if}
 {#if busy}<p role="status">Operazione in corso…</p>{/if}{#if error}<p class="error" role="alert">{error} Controlla i dati e riprova.</p>{/if}{#if message}<p role="status">{message}</p>{/if}
</section>
<style>
 .quick-start{max-width:980px;margin:0 auto;font-size:15px;line-height:1.55}.quick-start h2{font-size:23px;margin:14px 0}.quick-start h3{font-size:17px;letter-spacing:0}.quick-start small,.quick-start .muted{font-size:13px}.quick-start label{font-size:14px}.choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:18px 0}.choices button{padding:20px;text-align:left;display:flex;flex-direction:column;gap:8px;min-height:145px;background:#25343f;border-color:#536978}.choices button:hover{background:#304654}.choices strong{font-size:19px;line-height:1.3}.category{font-size:11px;letter-spacing:1.4px;color:#8cc9b9;font-weight:700}.quick-start fieldset{border:1px solid #536978;border-radius:8px;padding:12px;margin:12px 0}.quick-start details{margin:16px 0}.quick-start summary{cursor:pointer;font-weight:600}.quick-start button{min-height:42px}.quick-start :focus-visible{outline:2px solid #a7e6d5;outline-offset:3px}
</style>
