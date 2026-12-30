<script lang="ts">
 import Panel from '$lib/components/Panel.svelte';
 import {api,download} from '$lib/services/api';
 import type {Project} from '$lib/models/project';
 import type {HybridRecipe,HybridSpatialSettings,HybridSpatialReport} from '$lib/models/schematic';
 let {project,source}:{project:Project;source:string}=$props();
 let settings=$state(JSON.stringify({diameter:1,clearance:.5,bend_radius:3,max_length:500,max_candidates:800,case_clearance:3,wall:2,floor:2,lid:2,max_outer:[300,300,150],supports:[],openings:[],allow_unmodeled:false},null,2));
 let report=$state<HybridSpatialReport|null>(null),snapshot=$state(''),busy=$state(false),error=$state('');
 let view=$state<'xy'|'xz'|'yz'>('xz');
 const colors=['#d97706','#2563eb','#059669','#be185d','#7c3aed','#0891b2'];
 const stamp=()=>JSON.stringify(project)+'\n'+source+'\n'+settings;
 let current=$derived(snapshot===stamp());
 let axes=$derived(view==='xy'?[0,1]:view==='xz'?[0,2]:[1,2]);
 let boxes=$derived(report?[...report.physical.geometry.boards.map(b=>({label:b.id,bounds:b.bounds,fill:'#98acb9'})),...report.physical.geometry.bodies.map(b=>({label:b.label,bounds:b.bounds,fill:'#486581'})),...(report.case?.supports.map(b=>({label:'',bounds:b.bounds,fill:'#a78b63'}))??[])]:[]);
 let drawing=$derived([...boxes.map(b=>b.bounds),...(report?.routes.flatMap(r=>r.bounds?[r.bounds]:[])??[]),...(report?.case?[report.case.inner_bounds]:[])]);
 let limits=$derived(drawing.length?[Math.min(...drawing.map(b=>b[axes[0]]))-3,Math.min(...drawing.map(b=>b[axes[1]]))-3,Math.max(...drawing.map(b=>b[axes[0]+3]))+3,Math.max(...drawing.map(b=>b[axes[1]+3]))+3]:[0,0,10,10]);
 const rect=(b:number[])=>({x:b[axes[0]],y:-b[axes[1]+3],width:b[axes[0]+3]-b[axes[0]],height:b[axes[1]+3]-b[axes[1]]});
 async function run(){if(busy)return;busy=true;error='';const start=stamp();try{const r=await api.hybridSpatial(project,JSON.parse(source) as HybridRecipe,JSON.parse(settings) as HybridSpatialSettings);if(start!==stamp())throw Error('Progetto, ricetta o parametri modificati: ripetere lo studio');report=r;snapshot=start}catch(e){error=String(e)}finally{busy=false}}
 async function saveCombined(){if(busy||!report?.case||report.case.provisional||!current)return;busy=true;error='';const start=stamp();try{const result=await api.hybridSpatialApply(project,JSON.parse(source),JSON.parse(settings),report.snapshot);if(start!==stamp())throw Error('Studio obsoleto');save(result.project,'project-with-hybrid-case.json')}catch(e){error=String(e)}finally{busy=false}}
 function save(data:unknown,name:string){download(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),name)}
</script>
<Panel title="Studio spaziale ibrido e case" subtitle="Raccordi circolari · ingombri nominali · CAD parametrico">
 <p>Usa la ricetta corrente dopo aver verificato o approvato il cablaggio. Il calcolo non modifica né lo schema né la ricetta. Rotazioni planari e quote Z dichiarate; nessuna verifica fisica dei connettori.</p>
 <details><summary>Parametri studio (JSON, mm)</summary><textarea rows="15" bind:value={settings} spellcheck="false"></textarea><p>Appoggi: coordinate XY locali della basetta; pilota solo con foro meccanico confermato. Aperture: lato, offset dal centro, z dal fondo interno. L'opzione allow_unmodeled produce un case provvisorio con ingombri mancanti.</p></details>
 <button disabled={busy} onclick={run}>Calcola percorsi spaziali e case</button>
 {#if error}<p class="error" role="alert">{error}</p>{/if}
 {#if report&&current}
 <h3>Esito: {report.status}</h3>
 <p>{report.routes.filter(r=>r.status==='routed').length}/{report.routes.length} percorsi trovati · {report.routes.reduce((sum,r)=>sum+(r.length_mm??0),0).toFixed(1)} mm nominali · {report.candidate_checks??0} candidati provati</p>
 {#each report.diagnostics as d}<p><b>{d.code}</b>: {d.message}</p>{/each}
 <label>Proiezione<select bind:value={view}><option value="xy">XY (alto)</option><option value="xz">XZ (frontale)</option><option value="yz">YZ (laterale)</option></select></label>
 <svg role="img" aria-label="Proiezione dei percorsi calcolati e degli ingombri" viewBox={`${limits[0]} ${-limits[3]} ${limits[2]-limits[0]} ${limits[3]-limits[1]}`}>
  {#if report.case}<rect {...rect(report.case.inner_bounds)} fill="none" stroke="#7895a9" stroke-width=".45" stroke-dasharray="1 1"/>{/if}
  {#each boxes as b}<rect {...rect(b.bounds)} fill={b.fill} fill-opacity=".65" stroke="#546b7a" stroke-width=".18"/><text x={(b.bounds[axes[0]]+b.bounds[axes[0]+3])/2} y={-(b.bounds[axes[1]]+b.bounds[axes[1]+3])/2} text-anchor="middle" font-size="1.7" fill="currentColor">{b.label}</text>{/each}
  {#each report.routes as r,i}{#if r.centerline}<polyline points={r.centerline.map(p=>`${p[axes[0]]},${-p[axes[1]]}`).join(' ')} fill="none" stroke={colors[i%colors.length]} stroke-width=".7" stroke-linecap="round" stroke-linejoin="round"/>{/if}{/each}
 </svg>
 {#each report.routes as r}<p>#{r.index+1}: {r.first.board} → {r.second.board} · {r.kind} · {r.status==='routed'?`${r.length_mm?.toFixed(2)} mm, ${r.bends} curve`:'non trovato'}</p>{/each}
 {#if report.case}<p><b>Dimensioni esterne:</b> {report.case.outer_dimensions.map(v=>v.toFixed(2)).join(' × ')} mm · {report.case.supports.length} appoggi</p>{#if report.case.provisional}<p class="error">Case provvisorio: alcuni corpi non sono modellati.</p>{/if}<p>{report.case.note}</p><button onclick={()=>save(report!.case!.cad_project,'hybrid-case-project.json')}>Salva progetto CAD indipendente</button> <button disabled={busy||report.case.provisional} onclick={saveCombined}>Approva e salva copia del progetto con case</button><small>Nessuna sostituzione del progetto corrente; verificare interferenze con altri CAD.</small>{/if}
 <button onclick={()=>save({project,recipe:JSON.parse(source),settings:JSON.parse(settings),report},'hybrid-spatial-study.json')}>Salva studio JSON</button>
 <small>{report.note}</small>
 {:else if report}<p>Studio obsoleto: ripetere il calcolo prima di esportare.</p>{/if}
</Panel>
<style>textarea{width:100%;font-family:monospace;box-sizing:border-box}svg{width:100%;max-height:420px;display:block;margin:10px 0}.error{color:#d55}p{overflow-wrap:anywhere}</style>
