<script lang="ts">
 import type {MixedProfile,MixedConstraint,MixedPointRef,Point} from '$lib/models/parametric';
 import {api} from '$lib/services/api';
 import {copyProfile,loops,entities,pointOf,pointNames,fromClicks,nextId,appendEntity,addHole,remove,addConstraint,svgPath} from '$lib/sketch/mixedDraft';
 import type {Tool} from '$lib/sketch/mixedDraft';
 let {profile,onChange}:{profile:MixedProfile;onChange:(p:MixedProfile)=>void}=$props();
 let draft=$state<MixedProfile>({kind:'mixed',entities:[],constraints:[]}),base=$state(''),loaded=$state(false);
 let notice=$state(''),error=$state(''),busy=$state(false),jsonMode=$state(false),text=$state('');
 let tool=$state<Tool|'select'>('select'),clicks=$state<Point[]>([]),activeLoop=$state(0),snap=$state(.5),extent=$state(25),svg:SVGSVGElement|undefined;
 let selected=$state(''),second=$state(''),pa=$state<MixedPointRef['point']>('start'),pb=$state<MixedPointRef['point']>('start');
 let kind=$state<MixedConstraint['kind']>('length'),value=$state(5);
 let all=$derived(entities(draft)),first=$derived(all.find(e=>e.id===selected)),other=$derived(all.find(e=>e.id===second));
 let external=$derived(loaded&&JSON.stringify(profile)!==base),dirty=$derived(loaded&&JSON.stringify(draft)!==base);
 let gridId=$props.id();
 function reset(){draft=copyProfile(profile);base=JSON.stringify(profile);loaded=true;activeLoop=0;selected='';second='';clicks=[];tool='select';notice='';error='';jsonMode=false;}
 $effect(()=>{if(!loaded)reset()});
 function edit(action:()=>MixedProfile){if(busy||external)return;try{draft=action();error='';notice=''}catch(e){error=String(e)}}
 function choose(id:string){selected=id;const e=all.find(x=>x.id===id);if(e){pa=pointNames(e)[0];activeLoop=loops(draft).findIndex(l=>l.some(x=>x.id===id));}}
 function chooseSecond(id:string){second=id;const e=all.find(x=>x.id===id);if(e)pb=pointNames(e)[0];}
 function pick(e:PointerEvent){if(busy||external||tool==='select'||e.button!==0)return;const m=svg?.getScreenCTM();if(!m||!Number.isFinite(snap)||snap<=0)return;const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.inverse());const point:Point=[Math.round(p.x/snap)*snap,Math.round(-p.y/snap)*snap];clicks=[...clicks,point];if(clicks.length===(tool==='arc'?3:2)){try{const ent=fromClicks(tool,nextId(draft),clicks);draft=appendEntity(draft,activeLoop,ent);choose(ent.id);error='';notice=''}catch(e){error=String(e)}finally{clicks=[]}}}
 function constrain(){edit(()=>{if(!first)throw Error('Selezionare un’entità');const a={entity:selected,point:pa};let c:MixedConstraint;
  if(kind==='fix')c={kind,a,point:pointOf(first,pa)};
  else if(kind==='coincident')c={kind,a,b:{entity:second,point:pb}};
  else if(kind==='tangent')c={kind,a:selected,b:second};
  else if(kind==='length'||kind==='radius')c={kind,a:selected,value};
  else c={kind,a:selected};return addConstraint(draft,c)})}
 function changeValue(i:number,n:number){edit(()=>{const q=copyProfile(draft),c=q.constraints[i];if(c.kind!=='length'&&c.kind!=='radius')throw Error('Quota non modificabile');q.constraints.splice(i,1);const checked=addConstraint(q,{...c,value:n});checked.constraints.splice(i,0,checked.constraints.pop()!);return checked})}
 function openJson(){text=JSON.stringify(draft,null,2);jsonMode=true;notice='';error=''}
 async function loadJson(){if(busy||external)return;busy=true;const before=JSON.stringify(profile);try{const p=JSON.parse(text) as MixedProfile;const r=await api.solveMixedSketch(p);if(before!==JSON.stringify(profile))throw Error('Profilo cambiato durante il calcolo.');draft=copyProfile({...p,entities:r.entities,holes:r.holes});jsonMode=false;selected='';second='';activeLoop=0;clicks=[];error='';notice='JSON validato e risolto nella bozza, non applicato.'}catch(e){error=String(e)}finally{busy=false}}
 async function solve(apply:boolean){if(busy||external||jsonMode)return;if(clicks.length){error='Completa o annulla i punti in attesa.';return}busy=true;error='';notice='';const before=JSON.stringify(profile),candidate=copyProfile(draft);
  try{const r=await api.solveMixedSketch(candidate);if(before!==JSON.stringify(profile))throw Error('Profilo cambiato durante il calcolo: risultato scartato.');
   const solved={...candidate,entities:r.entities,holes:r.holes};draft=copyProfile(solved);
   notice=`${r.degrees_of_freedom} gradi di libertà locali; residuo ${r.max_residual.toExponential(2)}. ${apply?'Profilo trasmesso per applicazione (non verifica l’intera timeline).':'Anteprima risolta, non applicata.'}`;
   if(apply){onChange(solved);base=JSON.stringify(solved);}
  }catch(e){error=String(e)}finally{busy=false}}
</script>
<p class="muted">Editor grafico sperimentale · quote in mm · contorni ordinati e chiusi. Disegna le entità nell’ordine di percorrenza; gli archi richiedono inizio, punto intermedio e fine. Il backend risolve e valida; il disegno è una bozza locale.</p>
{#if external}<p class="error">Il profilo sorgente è cambiato. La bozza non verrà applicata: ripristina esplicitamente i dati prima di continuare.</p>{/if}
<fieldset disabled={busy||external}>
 {#if jsonMode}
  <label>Bozza JSON<textarea rows="14" bind:value={text}></textarea></label>
  <div class="row"><button onclick={loadJson}>Valida e carica nella bozza</button><button onclick={()=>{jsonMode=false;error=''}}>Annulla JSON</button></div>
 {:else}
  <div class="row tools">
   {#each ['select','segment','arc','circle'] as t}<button class:primary={tool===t} onclick={()=>{tool=t as typeof tool;clicks=[]}}>{({select:'Seleziona',segment:'Segmento',arc:'Arco 3 punti',circle:'Cerchio'} as Record<string,string>)[t]}</button>{/each}
   <button onclick={()=>clicks=[]}>Annulla punti</button>
  </div>
  <div class="row"><label>Contorno attivo<select value={activeLoop} onchange={e=>{activeLoop=Number(e.currentTarget.value);clicks=[]}}>{#each loops(draft) as _,i}<option value={i}>{i===0?'Esterno':`Foro ${i}`}</option>{/each}</select></label><button onclick={()=>{edit(()=>addHole(draft));activeLoop=loops(draft).length-1;clicks=[]}}>Aggiungi foro</button><button onclick={()=>{edit(()=>remove(draft,activeLoop));activeLoop=0;selected='';second='';clicks=[]}}>Svuota / rimuovi contorno</button></div>
  <svg bind:this={svg} class="board" viewBox={`${-extent} ${-extent*.8} ${extent*2} ${extent*1.6}`} onpointerdown={pick} role="application" aria-label="Piano grafico sketch misto XY">
   <defs><pattern id={gridId} width={snap||.5} height={snap||.5} patternUnits="userSpaceOnUse"><path d={`M${snap||.5} 0H0V${snap||.5}`} fill="none" stroke="#344459" stroke-width={extent/600}/></pattern></defs>
   <rect x={-extent} y={-extent*.8} width={extent*2} height={extent*1.6} fill={`url(#${gridId})`}/><path d={`M${-extent} 0H${extent} M0 ${-extent*.8}V${extent*.8}`} stroke="#8799ad" stroke-width={extent/250}/>
   {#each loops(draft) as loop,i}{#each loop as ent (ent.id)}
    {@const labelPoint=pointOf(ent,ent.kind==='segment'?'start':'center')}
    <path d={svgPath(ent)} fill="none" stroke={selected===ent.id?'#ffd180':i===0?'#69c7b2':'#91bdf2'} stroke-width={extent/100} pointer-events="none"/>
    <path d={svgPath(ent)} fill="none" stroke="transparent" stroke-width={extent/25} role="button" tabindex={0} aria-label={`Seleziona ${ent.id}`} onpointerdown={e=>{if(tool==='select'&&!busy&&!external){e.stopPropagation();choose(ent.id)}}} onkeydown={e=>{if(!busy&&!external&&(e.key==='Enter'||e.key===' ')){e.preventDefault();choose(ent.id)}}}/>
    {#each pointNames(ent) as name}{@const p=pointOf(ent,name)}<circle cx={p[0]} cy={-p[1]} r={extent/125} fill={selected===ent.id?'#ffd180':'#adc7da'} pointer-events="none"/>{/each}
    <text x={labelPoint[0]+extent/60} y={-labelPoint[1]-extent/60} font-size={extent/17} fill="#d7e8e5" pointer-events="none">{ent.id}{#each draft.constraints.filter(c=>(c.kind==='radius'||c.kind==='length')&&c.a===ent.id) as c}{#if 'value' in c} · {c.kind==='radius'?'R':'L'} {c.value} mm{/if}{/each}</text>
   {/each}{/each}
   {#each clicks as p}<circle cx={p[0]} cy={-p[1]} r={extent/80} fill="#ffd180" pointer-events="none"/>{/each}
  </svg>
  <div class="fields"><label>Snap mm<input type="number" min="0.1" max="10" step="0.1" value={snap} onchange={e=>{const n=e.currentTarget.valueAsNumber;if(n>=.1&&n<=10)snap=n}}/></label><label>Scala ±mm<input type="number" min="5" max="500" step="5" value={extent} onchange={e=>{const n=e.currentTarget.valueAsNumber;if(n>=5&&n<=500)extent=n}}/></label></div>
  <p class="muted">{all.length}/24 entità · {(draft.holes??[]).length}/8 fori · {clicks.length} punti in attesa</p>
  <div class="row"><label>Entità A<select value={selected} onchange={e=>choose(e.currentTarget.value)}><option value="">Seleziona</option>{#each all as ent}<option value={ent.id}>{ent.id} · {ent.kind}</option>{/each}</select></label><button disabled={!first} onclick={()=>{edit(()=>remove(draft,loops(draft).findIndex(l=>l.some(e=>e.id===selected)),selected));if(!entities(draft).some(e=>e.id===selected))selected=''}}>Elimina entità</button></div>
  <div class="fields"><label>Vincolo<select bind:value={kind}><option value="length">Lunghezza</option><option value="radius">Raggio</option><option value="horizontal">Orizzontale</option><option value="vertical">Verticale</option><option value="fix">Fissa punto corrente</option><option value="coincident">Coincidenza</option><option value="tangent">Tangenza A → B</option></select></label>
   {#if kind==='radius'||kind==='length'}<label>Quota mm<input type="number" min=".001" step=".1" bind:value={value}/></label>{/if}
   {#if (kind==='fix'||kind==='coincident')&&first}<label>Punto A<select bind:value={pa}>{#each pointNames(first) as n}<option value={n}>{n}</option>{/each}</select></label>{/if}
   {#if kind==='coincident'||kind==='tangent'}<label>Entità B<select value={second} onchange={e=>chooseSecond(e.currentTarget.value)}><option value="">Seleziona</option>{#each all as ent}<option value={ent.id}>{ent.id}</option>{/each}</select></label>{/if}
   {#if kind==='coincident'&&other}<label>Punto B<select bind:value={pb}>{#each pointNames(other) as n}<option value={n}>{n}</option>{/each}</select></label>{/if}
  </div><button disabled={!first} onclick={constrain}>Aggiungi vincolo</button>
  {#each draft.constraints as c,i}<div class="constraint"><span>{c.kind} · {typeof c.a==='string'?c.a:`${c.a.entity}.${c.a.point}`}{#if 'b' in c} → {typeof c.b==='string'?c.b:`${c.b.entity}.${c.b.point}`}{/if}</span>{#if 'value' in c}<label>mm<input type="number" min=".001" step=".1" value={c.value} onchange={e=>changeValue(i,e.currentTarget.valueAsNumber)}/></label>{/if}<button onclick={()=>edit(()=>{const q=copyProfile(draft);q.constraints.splice(i,1);return q})}>Rimuovi</button></div>{/each}
  <div class="row"><button onclick={openJson}>Editor JSON</button><button onclick={()=>solve(false)}>Risolvi anteprima</button><button class="primary" onclick={()=>solve(true)}>Risolvi e applica</button></div>
 {/if}
</fieldset>
<div class="row"><button disabled={busy} onclick={reset}>Ripristina dati sorgente</button><span class="muted">{busy?'Calcolo in corso':dirty?'Bozza modificata':'Nessuna modifica locale'}</span></div>
{#if notice}<p class="muted" role="status">{notice}</p>{/if}{#if error}<p class="error" role="alert">{error}</p>{/if}
<style>fieldset{border:0;padding:0;min-width:0;margin:0}svg{width:100%;min-height:180px;touch-action:manipulation}.tools{flex-wrap:wrap}.constraint{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;margin:.35rem 0}.constraint input{max-width:7rem}label{min-width:0}</style>
