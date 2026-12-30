<script lang="ts">
 import type {MechanicalCommand,NestPathWall,NestEntrance} from '$lib/models/mechanical';
 import DimensionInput from './DimensionInput.svelte';
 import {splineSamples,splinePoint} from '$lib/sketch/nestSpline';
 type Nest=Extract<MechanicalCommand,{kind:'modular_nest'}>;
 let {settings,showPreview=true,onChange}:{settings:Nest;showPreview?:boolean;onChange:(walls:NestPathWall[])=>void}=$props();
 let walls=$derived(settings.path_walls??[]);
 const cache=new WeakMap<object,ReturnType<typeof splineSamples>>();
 function sample(w:Extract<NestPathWall,{kind:'spline'}>){let a=cache.get(w);if(!a){a=splineSamples(w.points);cache.set(w,a)}return a}
 function span(w:NestPathWall){return w.kind==='line'?Math.hypot(w.end[0]-w.start[0],w.end[1]-w.start[1]):w.kind==='spline'?sample(w).length:Math.abs(w.sweep)*Math.PI/180*w.radius}
 function set(i:number,w:NestPathWall){onChange(walls.map((old,j)=>j===i?w:old))}
 function removeWall(i:number,e?:MouseEvent){e?.preventDefault();e?.stopPropagation();onChange(walls.filter((_,j)=>j!==i))}
 function add(kind:'line'|'arc'|'spline'){
  if(walls.length>=24)return;
  const r=Math.min(settings.width,settings.length)/4;
  const w:NestPathWall=kind==='line'?{kind,start:[-r,0],end:[r,0],thickness:2,entrances:[]}:kind==='arc'?{kind,center:[0,0],radius:r,start_angle:-90,sweep:180,thickness:2,entrances:[]}:{kind,points:[[-r,-r/2],[-r/2,r],[r/2,-r],[r,r/2]],thickness:2,entrances:[]};onChange([...walls,w])
 }
 function changeEntry(i:number,j:number,patch:Partial<NestEntrance>){const w=walls[i];set(i,{...w,entrances:w.entrances.map((e,k)=>k===j?{...e,...patch}:e)})}
 function addEntry(i:number){const w=walls[i],len=span(w);if(w.entrances.length>=8)return;
  let end=0;const gaps:[number,number][]=[];
  for(const e of [...w.entrances].sort((a,b)=>a.position-b.position)){const a=e.position-e.width/2,b=e.position+e.width/2;if(a>end)gaps.push([end,a]);end=Math.max(end,b)}
  if(len>end)gaps.push([end,len]);gaps.sort((a,b)=>(b[1]-b[0])-(a[1]-a[0]));const g=gaps[0];if(!g||g[1]-g[0]<5)return;
  set(i,{...w,entrances:[...w.entrances,{position:(g[0]+g[1])/2,width:Math.min(8,g[1]-g[0]-2),height:Math.min(6,settings.height-settings.floor-settings.rim_thickness-1)}]})}
 let scale=$derived(Math.min(260/settings.width,160/settings.length));
 function point(w:NestPathWall,d:number):[number,number]{let x:number,y:number;if(w.kind==='line'){const u=d/Math.max(span(w),1e-8);x=w.start[0]+u*(w.end[0]-w.start[0]);y=w.start[1]+u*(w.end[1]-w.start[1])}else if(w.kind==='spline'){[x,y]=splinePoint(sample(w),d)}else{const a=(w.start_angle+Math.sign(w.sweep)*d/w.radius*180/Math.PI)*Math.PI/180;x=w.center[0]+w.radius*Math.cos(a);y=w.center[1]+w.radius*Math.sin(a)}return [160+x*scale,100-y*scale]}
 function strokes(w:NestPathWall){const len=span(w);let start=0;const segments:[number,number][]=[];for(const e of [...w.entrances].sort((a,b)=>a.position-b.position)){const a=Math.max(0,Math.min(len,e.position-e.width/2)),b=Math.max(a,Math.min(len,e.position+e.width/2));if(a>start)segments.push([start,a]);start=Math.max(start,b)}if(start<len)segments.push([start,len]);return segments.map(([a,b])=>{const p=point(w,a),q=point(w,b);return w.kind==='line'?`M${p.join(',')}L${q.join(',')}`:w.kind==='spline'?`M${[a,...sample(w).distances.filter(d=>d>a&&d<b),b].map(d=>point(w,d).join(',')).join(' L')}`:`M${p.join(',')} A${w.radius*scale},${w.radius*scale} 0 ${((b-a)/w.radius>Math.PI)?1:0} ${w.sweep<0?1:0} ${q.join(',')}`})}
 let screws=$derived(settings.lid_holes??[-1,1].flatMap(sign=>Array.from({length:settings.screw_count},(_,i):[number,number]=>[settings.screw_count===1?0:-settings.width/2+settings.screw_edge+i*(settings.width-2*settings.screw_edge)/(settings.screw_count-1),sign*(settings.length/2-settings.wall-settings.rim_width/2+.01)])));
</script>
{#if showPreview}
<p>Origine al centro del box. Ogni ingresso è misurato dall’inizio della parete lungo la linea, l’arco o la spline approssimata, in mm. Gli archi usano angoli in gradi: positivi antiorari.</p>
<svg viewBox="0 0 320 200" width="100%" role="img" aria-label="Pianta delle pareti, ingressi e fissaggi">
 <rect x={160-settings.width*scale/2} y={100-settings.length*scale/2} width={settings.width*scale} height={settings.length*scale} rx={(settings.corner_radius??0)*scale} fill="none" stroke="currentColor" stroke-width={settings.wall*scale}/>
 {#each walls as w,i}
  {#each strokes(w) as d}<path {d} fill="none" stroke="#548db8" stroke-width={w.thickness*scale}/>{/each}
  {#each w.entrances as e}<circle cx={point(w,e.position)[0]} cy={point(w,e.position)[1]} r="3" fill="#d6a044"/>{/each}
  <text x={point(w,0)[0]} y={point(w,0)[1]-5} font-size="10" fill="currentColor">P{i+1}</text>
 {/each}
 {#each screws as [x,y]}<circle cx={160+x*scale} cy={100-y*scale} r={(settings.screw_style==='boss'?(settings.screw_boss_diameter??8)/2:settings.screw_diameter/2+.8)*scale} fill="#d5b378" stroke="#805c20"/><circle cx={160+x*scale} cy={100-y*scale} r={settings.screw_diameter*scale/2} fill="white" stroke="#805c20"/>{/each}
</svg>
<p>Vista schematica in pianta: oro = ingressi e sedi viti, blu = paratie. Usa l’anteprima CAD per verificare innesti e interferenze.</p>
<div class="actions"><button type="button" onclick={()=>add('line')} disabled={walls.length>=24}>+ Parete dritta</button><button type="button" onclick={()=>add('arc')} disabled={walls.length>=24}>+ Parete curva</button><button type="button" onclick={()=>add('spline')} disabled={walls.length>=24}>+ Parete organica Bézier</button></div>
{/if}
{#if !walls.length}
 <p class="empty-walls">Nessuna parete interna. Usa i pulsanti sopra per aggiungerne.</p>
{/if}
{#each walls as w,i}
 <details>
  <summary class="wall-summary">
   <span class="wall-title">Parete {i+1} · {w.kind==='arc'?'curva':w.kind==='spline'?'organica':'dritta'} · {span(w).toFixed(1)} mm · {w.entrances.length} porte</span>
   <button type="button" class="wall-del-btn" title="Elimina parete {i+1}" aria-label="Elimina parete {i+1}" onclick={(e)=>removeWall(i,e)}>Elimina</button>
  </summary>
 <div class="fields">
 {#if w.kind==='line'}
 {#each [0,1] as k}<DimensionInput label={k===0?'X inizio':'Y inizio'} min={-125} max={125} step={.5} value={w.start[k]} onChange={v=>{const start=[...w.start] as [number,number];start[k]=v;set(i,{...w,start})}}/><DimensionInput label={k===0?'X fine':'Y fine'} min={-125} max={125} step={.5} value={w.end[k]} onChange={v=>{const end=[...w.end] as [number,number];end[k]=v;set(i,{...w,end})}}/>{/each}
 {:else if w.kind==='spline'}
 {#each w.points as p,j}{#each [0,1] as k}<DimensionInput label={`P${j} ${k===0?'X':'Y'}`} min={-125} max={125} step={.5} value={p[k]} onChange={v=>{const points=w.points.map(q=>[...q]) as typeof w.points;points[j][k]=v;set(i,{...w,points})}}/>{/each}{/each}
 {:else}
 {#each [0,1] as k}<DimensionInput label={k===0?'Centro X':'Centro Y'} min={-125} max={125} step={.5} value={w.center[k]} onChange={v=>{const center=[...w.center] as [number,number];center[k]=v;set(i,{...w,center})}}/>{/each}
 <DimensionInput label="Raggio centrolinea (mm)" min={2} max={250} step={.5} value={w.radius} onChange={v=>set(i,{...w,radius:v})}/>
 <DimensionInput label="Angolo iniziale (°)" min={-360} max={360} step={1} value={w.start_angle} onChange={v=>set(i,{...w,start_angle:v})}/>
 <DimensionInput label="Ampiezza arco (°)" min={-270} max={270} step={1} value={w.sweep} onChange={v=>set(i,{...w,sweep:v})}/>
 {/if}
 <DimensionInput label="Spessore parete" min={1} max={8} step={.5} value={w.thickness} onChange={v=>set(i,{...w,thickness:v})}/>
 </div>
 {#each w.entrances as e,j}<fieldset><legend>Ingresso {j+1}</legend><div class="fields"><DimensionInput label="Centro dall’inizio (mm)" min={0} max={Math.max(1,span(w))} step={.5} value={e.position} onChange={v=>changeEntry(i,j,{position:v})}/><DimensionInput label="Larghezza lungo parete (mm)" min={3} max={40} step={.5} value={e.width} onChange={v=>changeEntry(i,j,{width:v})}/><DimensionInput label="Altezza (mm)" min={2} max={30} step={.5} value={e.height} onChange={v=>changeEntry(i,j,{height:v})}/></div><button type="button" onclick={()=>set(i,{...w,entrances:w.entrances.filter((_,k)=>k!==j)})}>Elimina ingresso</button></fieldset>{/each}
 <div class="actions"><button type="button" onclick={()=>addEntry(i)} disabled={w.entrances.length>=8}>+ Ingresso</button><button type="button" class="wall-del-btn" onclick={(e)=>removeWall(i,e)}>Elimina parete</button></div>
 </details>
{/each}
<style>.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:.5rem}.actions{display:flex;flex-wrap:wrap;gap:.5rem;margin:.5rem 0}details,fieldset{border:1px solid #8090a055;padding:.45rem .6rem;margin:.35rem 0;border-radius:.4rem}.wall-summary{display:flex;align-items:center;justify-content:space-between;gap:8px;cursor:pointer;list-style:none;font-size:11.5px}.wall-summary::-webkit-details-marker{display:none}.wall-title{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.wall-del-btn{padding:2px 7px;font-size:10.5px;border-radius:4px;border:1px solid #a9444c;background:#3a1d22;color:#ffb4ba;cursor:pointer;white-space:nowrap}.wall-del-btn:hover{background:#52242c}.empty-walls{font-size:11px;opacity:.7;margin:.35rem 0}p{font-size:.85rem;opacity:.85}button{cursor:pointer}</style>