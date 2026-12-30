<script lang="ts">
 import {api} from '$lib/services/api';
 import type {OrganicAsset,ShellOptions,ShellReport} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,asset,onSaved}:{projectId:string;asset:OrganicAsset;onSaved:()=>Promise<void>}=$props();
 let wall=$state(3),pitch=$state(.6),reinforce=$state(false),x=$state(0),y=$state(0),z=$state(0),radius=$state(10),extra=$state(2);
 let section=$state(false),sectionZ=$state(.63);
 let busy=$state(false),error=$state(''),blob=$state<Blob|null>(null),report=$state<ShellReport|null>(null),saved=$state('');
 const valid=$derived(wall>0&&pitch>0&&pitch<=wall/3&&(!reinforce||[x,y,z,radius,extra].every(Number.isFinite)&&radius>0&&extra>0));
 async function run(save:boolean){if(busy||!valid)return;busy=true;error='';report=null;blob=null;saved='';const pid=projectId,id=asset.id;const opt:ShellOptions={wall_mm:wall,pitch_mm:pitch,reinforcements:reinforce?[{center_mm:[x,y,z],radius_mm:radius,extra_mm:extra}]:[]};try{if(save){const r=await api.organicShell(pid,id,opt);if(pid!==projectId||id!==asset.id)return;report=r.report;saved=r.asset.id;blob=await api.organicDownload(pid,r.asset.id);await onSaved()}else{const b=await api.organicShellPreview(pid,id,opt,section?sectionZ:undefined);if(pid===projectId&&id===asset.id)blob=b}}catch(e){error=String(e)}finally{busy=false}}
</script>
<section>
 <h3>Guscio organico locale (sperimentale)</h3>
 <p>Seleziona un solo corpo statico chiuso con scala verificata ({asset.mm_per_unit} mm/unità). La superficie esterna e la texture restano invariate. La cavità sigillata è approssimata; aprila con il taglio planare dopo il salvataggio.</p>
 <label>Parete minima richiesta (mm) <input type="number" min="0.1" max="100" step="0.1" bind:value={wall}/></label>
 <label>Passo voxel (mm) <input type="number" min="0.05" max="10" step="0.05" bind:value={pitch}/></label>
 <label><input type="checkbox" bind:checked={reinforce}/> Rinforzo locale (coordinate locali in mm)</label>
 {#if reinforce}<label>X <input type="number" step="any" bind:value={x}/> Y <input type="number" step="any" bind:value={y}/> Z <input type="number" step="any" bind:value={z}/></label><label>Raggio (mm) <input type="number" min="0.1" bind:value={radius}/> Spessore extra al centro (mm) <input type="number" min="0.1" bind:value={extra}/></label>{/if}
 <label><input type="checkbox" bind:checked={section}/> Anteprima in sezione (lato negativo, solo visualizzazione)</label>{#if section}<label>Quota Z locale del taglio (mm) <input type="number" step="any" bind:value={sectionZ}/></label>{/if}
 <button disabled={busy||!valid||section&&!Number.isFinite(sectionZ)} onclick={()=>run(false)}>Anteprima guscio</button><button disabled={busy||!valid} onclick={()=>run(true)}>Genera e archivia guscio</button>
 {#if busy}<p>Calcolo locale…</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
 {#if report}<p>Volume cavità {report.cavity_volume_mm3.toFixed(1)} mm³ · Volume materiale {report.material_volume_mm3.toFixed(1)} mm³ · Stima conservativa distanza {report.conditional_clearance_lower_mm.toFixed(2)} mm. {report.note}</p><small>Asset {saved}; selezionalo nell’elenco e applica il taglio per mostrare la cavità.</small>{/if}
 {#if blob}{#key blob}<OrganicViewport {blob}/>{/key}{/if}
 <small>Il passo deve essere al massimo un terzo della parete. Nessuna garanzia di spessore esatto, impermeabilità o stampabilità. L'anteprima esterna di un guscio chiuso non mostra la cavità.</small>
</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}label{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}input[type=number]{width:90px}button{margin:4px}</style>
