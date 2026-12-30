<script lang="ts">
 import {api,download} from '$lib/services/api';
 import type {OrganicAsset,ManufacturingAnalysisOptions,ManufacturingAnalysisReport,DrainDirection} from '$lib/models/organic';
 let {projectId,asset}:{projectId:string;asset:OrganicAsset}=$props();
 let voxel=$state(1),thickness=$state(3),axis=$state<DrainDirection>('+z'),angle=$state(45),sectionAxis=$state<'x'|'y'|'z'>('z'),manual=$state(false),offset=$state(0),busy=$state(false),error=$state(''),report=$state<ManufacturingAnalysisReport|null>(null),calculated=$state('');
 const directions:DrainDirection[]=['+x','-x','+y','-y','+z','-z'];
 const colors=['transparent','#87a994','#e3ad48','#548db8','#bd6572'];
 const names=['Vuoto','Materiale non segnalato','Spessore da riesaminare','Supporto da riesaminare','Entrambi'];
 function recipe():ManufacturingAnalysisOptions{return {voxel_mm:voxel,minimum_thickness_mm:thickness,build_axis:axis,overhang_deg:angle,section_axis:sectionAxis,section_mm:manual?offset:null}}
 const stamp=()=>JSON.stringify([projectId,asset.id,recipe()]);
 let current=$derived(calculated===stamp());
 let valid=$derived(Number.isFinite(voxel)&&voxel>=.1&&voxel<=5&&Number.isFinite(thickness)&&thickness>=3*voxel&&thickness<=100&&Number.isFinite(angle)&&angle>=0&&angle<=75&&(!manual||Number.isFinite(offset)));
 // Four compact SVG paths, not thousands of independent DOM nodes. Rows are local first axis;
 // increasing second axis is drawn upward. Each run represents sampled voxel centres.
 function paths(codes:number[][]):string[]{const out=['','','','',''];const ny=codes[0]?.length??0;for(let x=0;x<codes.length;x++){for(let y=0;y<ny;){const c=codes[x][y];let e=y+1;while(e<ny&&codes[x][e]===c)e++;if(c>0&&c<=4)out[c]+=`M${x} ${ny-e}h1v${e-y}h-1Z`;y=e}}return out}
 let map=$derived(report?paths(report.section.codes):[]);
 async function analyze(){if(!valid||busy)return;busy=true;error='';report=null;const start=stamp();try{const r=await api.organicManufacturingAnalysis(projectId,asset.id,recipe());if(start===stamp()){report=r;calculated=start}}catch(e){error=String(e)}finally{busy=false}}
 function save(){if(report&&current)download(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),'manufacturing-analysis.json')}
</script>
<section><h3>Analisi di producibilità — screening voxel</h3><p>Analisi non distruttiva dell'asset selezionato. Segnala zone da riesaminare, non certifica spessori continui o supporti di stampa.</p>
<fieldset disabled={busy}><label>Voxel mm <input type="number" min=".1" max="5" step=".1" bind:value={voxel}/> Soglia spessore mm <input type="number" min=".3" max="100" step=".1" bind:value={thickness}/></label><label>Direzione crescita <select bind:value={axis}>{#each directions as d}<option value={d}>{d}</option>{/each}</select> Sbalzo da verticale (°) <input type="number" min="0" max="75" step="1" bind:value={angle}/></label><label>Sezione <select bind:value={sectionAxis}><option value="x">X</option><option value="y">Y</option><option value="z">Z</option></select> <input type="checkbox" bind:checked={manual}/> Quota manuale</label>{#if manual}<label>Quota locale mm <input type="number" step="any" bind:value={offset}/></label>{/if}</fieldset>
<button disabled={!valid||busy} onclick={analyze}>Analizza asset</button>{#if busy}<p>Analisi locale in corso…</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
{#if report&&current}<p>Voxel materiale: {report.material_voxels} · scostamento volume raster {(100*report.voxelization_error_fraction).toFixed(2)}%.</p><p>Spessore: {(100*report.thickness.flagged_fraction).toFixed(2)}% dei voxel materiale segnalati. Supporto layer precedente: {(100*report.support.flagged_fraction).toFixed(2)}%. Vuoti chiusi: {report.closed_voids.components}.</p>
<p>Sezione {report.section.axis.toUpperCase()} = {report.section.coordinate_mm.toFixed(3)} mm · passo mappa {report.section.step_mm} mm · orizzontale {report.section.axes[0]}, verticale {report.section.axes[1]}.</p>
<svg role="img" aria-label="Mappa della sezione voxel con zone di spessore e supporto da riesaminare" viewBox={`0 0 ${report.section.codes.length} ${report.section.codes[0]?.length??1}`} shape-rendering="crispEdges">{#each map.slice(1) as d,i}<path {d} fill={colors[i+1]}/>{/each}</svg>
<div class="legend">{#each names.slice(1) as name,i}<span><i style:background={colors[i+1]}></i>{name}</span>{/each}</div>
<details><summary>Confronto angolare di sei orientamenti</summary><table><thead><tr><th>Asse</th><th>Altezza mm</th><th>Area verso il basso mm²</th></tr></thead><tbody>{#each report.orientation.orientations as a}<tr><td>{a.build_axis.join(', ')}</td><td>{a.height_mm.toFixed(2)}</td><td>{a.downward_area_mm2.toFixed(2)}</td></tr>{/each}</tbody></table><small>{report.orientation.note}</small></details><p>{report.note}</p><button onclick={save}>Scarica rapporto JSON</button>
{:else if report}<p>Rapporto obsoleto: ricalcolare.</p>{/if}</section>
<style>section{border:1px solid #8886;border-radius:8px;padding:12px;margin:12px 0}fieldset{border:0;padding:0}label{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0}input[type=number]{width:75px}svg{width:100%;max-height:360px;background:#26313b}.legend{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0;font-size:.85em}.legend span{display:flex;align-items:center;gap:5px}.legend i{display:inline-block;width:12px;height:12px;border-radius:2px}</style>
