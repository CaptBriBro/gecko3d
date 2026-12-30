<script lang="ts">
 import {onMount} from 'svelte';import {api} from '$lib/services/api';import type {Project} from '$lib/models/project';import type {OrganicAsset,OrganicPart,SegmentMethod,SegmentReport,MeshTopology,CutReport,RepairReport} from '$lib/models/organic';import OrganicViewport from '$lib/components/OrganicViewport.svelte';import OrganicRigPanel from '$lib/components/OrganicRigPanel.svelte';
 import OrganicShellPanel from '$lib/components/OrganicShellPanel.svelte';
 import OrganicAdvancedFluidPanel from '$lib/components/OrganicAdvancedFluidPanel.svelte';
 import OrganicFluidPanel from '$lib/components/OrganicFluidPanel.svelte';
 import OrganicPortsPanel from '$lib/components/OrganicPortsPanel.svelte';
 import OrganicSealInsertPanel from '$lib/components/OrganicSealInsertPanel.svelte';
 import OrganicHingeAttachmentPanel from '$lib/components/OrganicHingeAttachmentPanel.svelte';
 import OrganicClosurePanel from '$lib/components/OrganicClosurePanel.svelte';
 import OrganicMountingPanel from '$lib/components/OrganicMountingPanel.svelte';
 import OrganicEnclosurePanel from '$lib/components/OrganicEnclosurePanel.svelte';
 import OrganicCavityPanel from '$lib/components/OrganicCavityPanel.svelte';
 import OrganicManufacturingPanel from '$lib/components/OrganicManufacturingPanel.svelte';
 import OrganicPrintJobPanel from '$lib/components/OrganicPrintJobPanel.svelte';
 import OrganicLatticePanel from '$lib/components/OrganicLatticePanel.svelte';
 import OrganicGridPanel from '$lib/components/OrganicGridPanel.svelte';
 import TripoPanel from '$lib/components/tripo/TripoPanel.svelte';
 import OrganicPlacementActions from '$lib/components/OrganicPlacementActions.svelte';
 let {project,onUpdate}:{project:Project;onUpdate?:(p:Project)=>void}=$props();
 let assets=$state<OrganicAsset[]>([]),file=$state<File|null>(null),name=$state(''),scale=$state(1000),source=$state<'local'|'tripo'>('local'),stage=$state<'original'|'segment'|'rig'|'processed'>('original'),parent=$state(''),busy=$state(false),error=$state('');
 let partNode=$state(-1),availableParts=$state<OrganicPart[]>([]);
 let active=$state(''),preview=$state<Blob|null>(null),previewId=$state(''),report=$state<SegmentReport|null>(null),provider=$state<'local'|'tripo'>('local'),method=$state<SegmentMethod>('connected'),angle=$state(45),regions=$state(4),weight=$state(4);
 let nx=$state(0),ny=$state(0),nz=$state(1),offset=$state(0),side=$state<'positive'|'negative'>('positive');
 let topology=$state<MeshTopology|null>(null),cutReport=$state<CutReport|null>(null),repairReport=$state<RepairReport|null>(null),editAsset=$state('');
 async function editMesh(action:'analyze'|'cut'|'repair'){if(busy||!active)return;busy=true;const pid=project.id,id=active;topology=null;cutReport=null;repairReport=null;editAsset='';try{
 if(action==='analyze'){const t=await api.organicAnalyzeMesh(pid,id);if(project.id===pid&&active===id){topology=t;editAsset=id}}
 else {const r=action==='cut'?await api.organicCut(pid,id,nx,ny,nz,offset,side):await api.organicRepairPlanar(pid,id);if(project.id!==pid||active!==id)return;await refresh();const blob=await api.organicDownload(pid,r.asset.id);if(project.id!==pid||active!==id)return;active=r.asset.id;preview=blob;previewId=r.asset.id;editAsset=r.asset.id;report=null;availableParts=[];partNode=-1;if('side' in r){cutReport=r.report;topology=r.report[r.side]}else{repairReport=r.report;topology=r.report.after}}
 error='';}catch(e){error=String(e)}finally{busy=false}}
 async function view(a:OrganicAsset){if(busy)return;busy=true;const pid=project.id;try{const blob=await api.organicDownload(pid,a.id);if(project.id!==pid)return;active=a.id;preview=blob;previewId=a.id;report=null;availableParts=[];partNode=-1;if(a.source==='local'&&a.stage==='segment'){const parts=await api.organicParts(pid,a.id);if(project.id===pid&&active===a.id)availableParts=parts}error=''}catch(e){error=String(e)}finally{busy=false}}
 async function segment(){if(!active||busy||provider!=='local')return;busy=true;const pid=project.id;try{const r=await api.organicSegment(pid,active,method,angle,regions,weight);if(project.id!==pid)return;await refresh();active=r.asset.id;preview=await api.organicDownload(pid,r.asset.id);previewId=r.asset.id;report=r.report;availableParts=r.report.parts;partNode=-1;error=''}catch(e){error=String(e)}finally{busy=false}}
 async function extractPart(){if(busy||partNode<0||!availableParts.some(p=>p.node===partNode)||previewId!==active)return;busy=true;const pid=project.id;try{const a=await api.organicIsolate(pid,active,partNode);if(project.id!==pid)return;await refresh();error=''}catch(e){error=String(e)}finally{busy=false}}
 function remoteImport(){if(!active)return;source='tripo';stage='segment';parent=active;name='Segmentazione Tripo';const a=assets.find(x=>x.id===active);if(a)scale=a.mm_per_unit}
 async function refresh(){try{assets=await api.organicList(project.id);error=''}catch(e){error=String(e)}}
 onMount(()=>{void refresh()});
 async function importAsset(){if(!file||busy)return;busy=true;try{await api.organicImport(project.id,file,name,scale,source,stage,stage==='original'?'':parent);file=null;name='';await refresh()}catch(e){error=String(e)}finally{busy=false}}
 async function download(a:OrganicAsset){try{const blob=await api.organicDownload(project.id,a.id);const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=a.id+'.glb';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){error=String(e)}}
 async function afterTripo(a:OrganicAsset){await refresh();active=a.id;await view(a)}
 function choose(e:Event){file=(e.currentTarget as HTMLInputElement).files?.[0]??null;if(file)name=file.name.replace(/\.glb$/i,'').slice(0,160)}
</script>
<section class="organic">
 <h2>Modelli 3D organici</h2>
 <TripoPanel {project} onImported={afterTripo}/>
 <h3>Importa un GLB dal computer</h3>
 <label>File GLB <input type="file" accept=".glb,model/gltf-binary" onchange={choose}/></label>
 <label>Nome <input bind:value={name} maxlength="160"/></label>
 <label>Millimetri per unità del modello <input type="number" min="0.000001" max="1000000" step="any" bind:value={scale}/></label>
 <small>Scala da verificare su una misura nota; i file glTF usano convenzionalmente metri. L'originale non viene riscalato.</small>
 <label>Origine <select bind:value={source}><option value="tripo">Tripo (dichiarata)</option><option value="local">File locale</option></select></label>
 <label>Stadio <select bind:value={stage}><option value="original">Originale</option><option value="segment">Segmentazione</option><option value="rig">Rig</option><option value="processed">Derivato</option></select></label>
 {#if stage!=='original'}<label>Genitore <select bind:value={parent}><option value="">Seleziona</option>{#each assets as a}<option value={a.id}>{a.name} · {a.stage}</option>{/each}</select></label>{/if}
 <button disabled={busy||!file||!name.trim()||!(scale>0)||stage!=='original'&&!parent} onclick={importAsset}>Importa e conserva</button>
 {#if error}<p role="alert" class="error">{error}</p>{/if}
 <h3>Segmentazione e anteprima</h3>
 <label>Modello <select bind:value={active}><option value="">Seleziona</option>{#each assets as a}<option value={a.id}>{a.name} · {a.stage}</option>{/each}</select></label>
 <button disabled={busy||!active} onclick={()=>{const a=assets.find(x=>x.id===active);if(a)void view(a)}}>Visualizza modello</button>
 <label>Motore <select bind:value={provider}><option value="local">Locale (offline, geometrico)</option><option value="tripo">Tripo MCP (remoto, crediti)</option></select></label>
 {#if provider==='local'}
 <label>Metodo <select bind:value={method}><option value="connected">Componenti connessi</option><option value="crease">Discontinuità angolari</option><option value="geodesic">Regioni geodetiche</option></select></label>
 {#if method==='crease'}<label>Angolo massimo tra facce (°) <input type="number" min="1" max="180" bind:value={angle}/></label>{/if}
 {#if method==='geodesic'}<label>Regioni desiderate per primitiva <input type="number" min="1" max="24" bind:value={regions}/></label><label>Peso curvatura <input type="number" min="0" max="30" step="0.5" bind:value={weight}/></label>{/if}
 <button disabled={busy||!active} onclick={segment}>Segmenta e archivia derivato</button>
 <small>GLB statico standard non compresso, fino a 200.000 triangoli e 256 parti. UV e materiali conservati; tagli aperti, non semantici.</small>
 {:else}
 <p>Segmentazione remota Tripo: dal terminale <code>python -m tripo3d.cli</code> (comandi <code>schema</code> e <code>call</code>, con approvazione). Il risultato si importa qui come derivato del modello scelto.</p>
 <button disabled={!active||busy} onclick={()=>{const a=assets.find(x=>x.id===active);if(a)void download(a)}}>Scarica modello da inviare a Tripo</button>
 <button disabled={!active||busy} onclick={remoteImport}>Prepara importazione risultato Tripo</button>
 {/if}
 {#if preview&&previewId===active}{#key preview}<OrganicViewport blob={preview}/>{/key}{/if}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':place:'+selectedAsset.id)}<OrganicPlacementActions {project} asset={selectedAsset} {onUpdate}/>{/each}
 {#if report&&previewId===active}<p>{report.parts.length} parti · {report.faces} triangoli · {report.images} immagini · {report.materials} materiali. Bordi originali aperti: {report.boundary_edges}; non-manifold: {report.nonmanifold_edges}.</p><p>{report.note}</p>{/if}
 {#if availableParts.length&&previewId===active}<label>Parte da salvare come GLB indipendente <select bind:value={partNode}><option value={-1}>Seleziona</option>{#each availableParts as p}<option value={p.node}>{p.name} · {p.faces} triangoli</option>{/each}</select></label><button disabled={busy||partNode<0} onclick={extractPart}>Archivia singola parte</button>{/if}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':'+selectedAsset.id)}<OrganicRigPanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':shell:'+selectedAsset.id)}<OrganicShellPanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':manufacturing:'+selectedAsset.id)}<OrganicManufacturingPanel projectId={project.id} asset={selectedAsset}/><OrganicPrintJobPanel projectId={project.id} asset={selectedAsset}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':lattice:'+selectedAsset.id)}<OrganicLatticePanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':grid:'+selectedAsset.id)}<OrganicGridPanel projectId={project.id} asset={selectedAsset} sourceBlob={previewId===active?preview:null} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':fluid:'+selectedAsset.id)}<OrganicFluidPanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/><OrganicAdvancedFluidPanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':mounting:'+selectedAsset.id)}<OrganicMountingPanel {project} asset={selectedAsset} onSaved={refresh}/><OrganicClosurePanel {project} asset={selectedAsset} onSaved={refresh}/><OrganicHingeAttachmentPanel {project} asset={selectedAsset}/><OrganicSealInsertPanel {project} asset={selectedAsset}/><OrganicPortsPanel {project} asset={selectedAsset}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':enclosure:'+selectedAsset.id)}<OrganicEnclosurePanel {project} asset={selectedAsset} onSaved={refresh}/>{/each}
 {#each assets.filter(a=>a.id===active) as selectedAsset (project.id+':cavity:'+selectedAsset.id)}<OrganicCavityPanel projectId={project.id} asset={selectedAsset} onSaved={refresh}/>{/each}
 <h3>Taglio planare e riparazione locale</h3>
 <p>Isolare una sola mesh statica. Il piano n·p = offset usa coordinate locali del nodo (normale normalizzata), non millimetri di scena. Il taglio richiede una superficie chiusa e orientata; la chiusura dei bordi richiede contorni complanari. Originale conservato.</p>
 <button disabled={busy||!active} onclick={()=>editMesh('analyze')}>Analizza topologia</button>
 <label>Normale X <input type="number" step="any" bind:value={nx}/> Y <input type="number" step="any" bind:value={ny}/> Z <input type="number" step="any" bind:value={nz}/></label>
 <label>Offset locale <input type="number" step="any" bind:value={offset}/></label>
 <label>Parte da archiviare <select bind:value={side}><option value="positive">Lato positivo</option><option value="negative">Lato negativo</option></select></label>
 <button disabled={busy||!active||!(Math.hypot(nx,ny,nz)>0)||!Number.isFinite(offset)} onclick={()=>editMesh('cut')}>Taglia, chiudi e archivia il lato</button>
 <button disabled={busy||!active} onclick={()=>editMesh('repair')}>Chiudi bordi planari</button>
 {#if topology&&editAsset===active}<p>{topology.faces} triangoli · {topology.boundary_edges} bordi aperti · {topology.nonmanifold_edges} spigoli non-manifold · {topology.inconsistent_edges} incoerenti · {topology.degenerate_faces} degeneri · {topology.duplicate_faces} duplicati. Chiusura sugli spigoli: {topology.closed_edge_manifold?'sì':'no'}. Volume orientato (unità locali³): {topology.signed_volume_local3.toPrecision(6)}.</p>{/if}
 {#if cutReport&&editAsset===active}<p>Facce di chiusura: {cutReport.positive.cap_faces} / {cutReport.negative.cap_faces}; errore bilancio volume: {cutReport.volume_error_local3.toExponential(3)}. Selezionare nuovamente il genitore per salvare l'altro lato.</p>{/if}
 {#if repairReport&&editAsset===active}<p>{repairReport.contours} contorni chiusi, {repairReport.cap_faces} nuove facce.</p>{/if}
 <small>Texture esterna interpolata sul taglio; materiale neutro sulle nuove facce. Non verifica autointersezioni, spessori o stampabilità. Non ripara bordi non planari.</small>
 <h3>Asset del progetto ({assets.length})</h3><button onclick={refresh}>Aggiorna elenco</button>
 {#each assets as a (a.id)}<article><strong>{a.name}</strong> · {a.stage} · {a.source}<p>{a.meshes} mesh · {a.primitives} primitive · {a.skins} skin · {a.animations} animazioni · {a.mm_per_unit} mm/unità</p><p>Genitore: {assets.find(x=>x.id===a.parent_id)?.name??'—'}</p><small class="digest">SHA-256 {a.sha256}</small><button disabled={busy} onclick={()=>view(a)}>Visualizza texture e parti</button><button onclick={()=>download(a)}>Scarica GLB</button></article>{/each}
 <p>Archivio locale separato dal JSON del progetto. Copiare anche la directory organic nei backup. Il controllo è strutturale, non certifica mesh chiusa, spessori, giunti o stampabilità. Anteprima e segmentazione geometrica disponibili; taglio e chiusura planare sperimentali; riparazione volumetrica nelle fasi successive.</p>
</section>
<style>.organic{max-width:900px}.organic label{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:9px 0}.organic article{border:1px solid #8886;border-radius:8px;padding:12px;margin:10px 0}.organic article button{display:block;margin-top:8px}.digest{overflow-wrap:anywhere}.error{color:#d55}</style>
