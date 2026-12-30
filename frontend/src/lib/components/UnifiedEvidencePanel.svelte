<script lang="ts">
 import {api,download} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {ProviderProfile} from '$lib/models/design';
 import type {EvidenceSelection,EvidencePackage,WorkflowPlan,EvidenceReceipt} from '$lib/models/unified';
 let {project,instruction,assetId,profiles,onPlan,disabled=false,externalStamp=''}:{project:Project;instruction:string;assetId:string;profiles:ProviderProfile[];onPlan:(p:WorkflowPlan,e:EvidenceReceipt)=>void;disabled?:boolean;externalStamp?:string}=$props();
 let files=$state<File[]>([]),specs=$state<{kind:'image'|'pdf';pages:string;render:boolean}[]>([]),profile=$state(''),pkg=$state<EvidencePackage|null>(null),prepared=$state(''),consent=$state(false),tripoConsent=$state(false),busy=$state(false),error=$state('');
 const context=()=>({project,instruction,asset_id:assetId||null});
 const stamp=()=>JSON.stringify([context(),externalStamp,profile,specs,files.map(f=>[f.name,f.size,f.lastModified])]);
 let current=$derived(!!pkg&&prepared===stamp());
 let imagesOnly=$derived(files.length>0&&specs.every(s=>s.kind==='image'));
 function reset(){pkg=null;consent=false;tripoConsent=false;prepared=''}
 function choose(e:Event){reset();files=Array.from((e.currentTarget as HTMLInputElement).files??[]);specs=files.map(f=>({kind:f.name.toLowerCase().endsWith('.pdf')?'pdf':'image',pages:'1',render:false}));error=files.length>6?'Massimo sei allegati.':''}
 function selections():EvidenceSelection[]{return specs.map(s=>({kind:s.kind,pages:s.kind==='pdf'?s.pages.split(',').map(p=>Number(p.trim())):[],render_pages:s.kind==='pdf'&&s.render}))}
 async function run(action:'prepare'|'generate'|'tripo'){if(busy||disabled)return;busy=true;error='';const start=stamp();try{if(action==='prepare'){reset();const p=await api.evidencePrepare(context(),profile,selections(),files);if(disabled||start!==stamp())throw Error('Contesto cambiato');pkg=p;prepared=start}
 else if(action==='generate'){if(!current||!consent||!pkg)throw Error('Approvazione richiesta');const p=await api.evidenceGenerateReceipt(context(),profile,selections(),files,pkg.transfer_hash,true);consent=false;if(disabled||start!==stamp())throw Error('Contesto cambiato');onPlan(p.plan,p.evidence)}
 else{if(!tripoConsent||!imagesOnly)throw Error('Approvare il kit locale');const b=await api.evidenceTripoKit(project.id,files,true);tripoConsent=false;if(disabled||start!==stamp())throw Error('Contesto cambiato');download(b,'tripo-handoff.zip')}
 }catch(e){error=String(e);consent=false;tripoConsent=false}finally{busy=false}}
</script>
<section><h3>Evidenze multimodali — immagini e PDF</h3><p>Seleziona solo i riferimenti necessari. Per ogni PDF scegli pagine numerate da 1 e, facoltativamente, le immagini delle pagine. Nessun OCR e nessuna quota ricavata automaticamente.</p>
<fieldset disabled={busy||disabled}><label>Allegati locali <input type="file" multiple accept="image/png,image/jpeg,image/webp,application/pdf" onchange={choose}/></label>
{#each specs as s,i}<div><strong>{files[i]?.name}</strong> {#if s.kind==='pdf'}<label>Pagine (es. 1,3) <input bind:value={s.pages} oninput={reset}/></label><label><input type="checkbox" bind:checked={s.render} onchange={reset}/> Includi rendering delle pagine</label>{/if}</div>{/each}
<label>Provider <select bind:value={profile} onchange={reset}><option value="">Seleziona</option>{#each profiles as p (p.id)}<option value={p.id} disabled={!p.ready}>{p.label} · {p.model} {p.vision?'(vision)':''}</option>{/each}</select></label>
<button disabled={!files.length||files.length>6||!profile||!instruction.trim()} onclick={()=>run('prepare')}>Prepara anteprima invio</button>
{#if imagesOnly}<label><input type="checkbox" bind:checked={tripoConsent}/> Approvo il solo kit locale Tripo (nessun invio)</label><button disabled={!tripoConsent||files.length>6} onclick={()=>run('tripo')}>Scarica kit Tripo</button>{/if}</fieldset>
{#if pkg&&current}<p>{pkg.note}</p><p>Destinazione: {pkg.destination.base_url} · {pkg.destination.model}</p><details><summary>Testo esatto e metadati</summary><textarea readonly rows="8" value={pkg.system+'\n\n'+pkg.user}></textarea></details>
{#each pkg.images as im,i}<img src={'data:image/png;base64,'+im} alt={'Evidenza normalizzata '+(i+1)}/>{/each}
<label><input type="checkbox" bind:checked={consent} disabled={busy||disabled}/> Approvo questo testo e queste immagini al provider indicato. Possibili costi.</label><button disabled={!consent||busy||disabled} onclick={()=>run('generate')}>Genera piano modificabile</button>{:else if pkg}<p>Anteprima obsoleta: ricalcolare.</p>{/if}
{#if error}<p role="alert">{error}</p>{/if}<small>Il piano generato passa al workflow di revisione. Il kit Tripo richiede il client locale, autorizzazioni distinte e schema MCP live.</small></section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}fieldset{border:0;padding:0}label{display:flex;gap:8px;align-items:center;margin:8px 0}textarea{width:100%;box-sizing:border-box}img{max-width:180px;max-height:160px;margin:4px}button{margin:4px}</style>
