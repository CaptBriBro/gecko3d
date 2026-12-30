<script lang="ts">
 import type {Project,Endpoint,Pin,Net} from '$lib/models/project';
 import {endpointKey} from '$lib/models/schematic';
 let {project,selected='',selectedNet='',onPin,onNet}:{project:Project;selected?:string;selectedNet?:string;onPin:(e:Endpoint)=>void;onNet:(id:string)=>void}=$props();
 const W=920,cardW=310;
 let diagram=$derived.by(()=>{
  const cards:{id:string;label:string;name:string;y:number;height:number;pins:{pin:Pin;endpoint:Endpoint;y:number;net:Net|undefined}[]}[]=[];
  const netFor=new Map(project.nets.flatMap(n=>n.endpoints.map(e=>[endpointKey(e),n] as const)));
  let y=24;
  for(const i of project.instances){const c=project.components.find(x=>x.id===i.component_id);if(!c)continue;const height=64+c.pins.length*27;cards.push({id:i.id,label:i.label,name:c.name,y,height,pins:c.pins.map((pin,k)=>({pin,endpoint:{instance_id:i.id,pin:pin.number},y:y+56+k*27,net:netFor.get(endpointKey({instance_id:i.id,pin:pin.number}))}))});y+=height+20}
  const h=Math.max(300,y,70+project.nets.length*46),nets=project.nets.map((n,k)=>({net:n,y:48+k*46,x:W-212}));
  const anchors=new Map(nets.map(n=>[n.net.id,n]));return {cards,h,nets,anchors};
 });
 function key(e:KeyboardEvent,action:()=>void){if(e.key==='Enter'||e.key===' '){e.preventDefault();action()}}
</script>
<div class="schematic-scroll"><svg class="diagram" viewBox={`0 0 ${W} ${diagram.h}`} width={W} height={diagram.h} aria-label="Schema elettrico logico interattivo">
 <defs><pattern id="schematic-grid" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".75" fill="#52687c" opacity=".55"/></pattern></defs>
 <rect width={W} height={diagram.h} fill="#16212b"/><rect width={W} height={diagram.h} fill="url(#schematic-grid)"/>
 {#each diagram.cards as c (c.id)}{#each c.pins as p (p.pin.number)}{#if p.net}{@const anchor=diagram.anchors.get(p.net.id)}{#if anchor}<path d={`M ${24+cardW} ${p.y} H ${374+project.nets.indexOf(p.net)%12*18} V ${anchor.y} H ${anchor.x}`} fill="none" stroke={p.net.color} stroke-width={selectedNet===p.net.id?3:1.6} opacity={selectedNet&&selectedNet!==p.net.id ? .28 : .9}/>{/if}{/if}{/each}{/each}
 {#each diagram.cards as c (c.id)}<g><rect x="24" y={c.y} width={cardW} height={c.height} rx="7" fill="#253746" stroke="#587286"/><text x="38" y={c.y+19} class="heading">{c.label.slice(0,40)}</text><text x="38" y={c.y+35} class="detail">{c.name.slice(0,46)}</text>
 {#each c.pins as p (p.pin.number)}<g role="button" tabindex="0" aria-label={`${c.label}, ${p.pin.name}, ${p.net?.name??'non collegato'}`} onclick={()=>onPin(p.endpoint)} onkeydown={e=>key(e,()=>onPin(p.endpoint))} class="pin"><title>{p.pin.name} · {p.pin.kind} · {p.pin.voltage??'?' } V</title><rect x="31" y={p.y-11} width={cardW-14} height="24" rx="4" fill={selected===endpointKey(p.endpoint)?'#376e66':'#1b2b39'} stroke={selected===endpointKey(p.endpoint)?'#89ddc8':'transparent'}/><text x="40" y={p.y+4} class="pin-label">{p.pin.number} · {p.pin.name.slice(0,24)}</text><text x={cardW-9} y={p.y+4} text-anchor="end" class="detail">{p.pin.voltage===null?p.pin.kind:p.pin.voltage+' V'}</text><circle cx={24+cardW} cy={p.y} r="6" fill={p.net?.color??'#697b8e'} stroke={selected===endpointKey(p.endpoint)?'#fff':'#c7d7e3'}/></g>{/each}</g>{/each}
 {#each diagram.nets as n (n.net.id)}<g role="button" tabindex="0" aria-label={'Rete '+n.net.name} onclick={()=>onNet(n.net.id)} onkeydown={e=>key(e,()=>onNet(n.net.id))} class="pin"><rect x={n.x} y={n.y-16} width="188" height="32" rx="5" fill={selectedNet===n.net.id?'#365d59':'#253746'} stroke={n.net.color}/><circle cx={n.x} cy={n.y} r="5" fill={n.net.color}/><text x={n.x+12} y={n.y+4} class="heading">{n.net.name.slice(0,21)}</text><text x={n.x+177} y={n.y+4} text-anchor="end" class="detail">{n.net.endpoints.length}</text></g>{/each}
 {#if !diagram.cards.length}<text x="36" y="60" class="heading">Aggiungi componenti nel workbench Elettronica.</text>{/if}
 </svg></div>
<style>.schematic-scroll{max-height:650px;overflow:auto;border:1px solid #405268;border-radius:7px;background:#16212b}.diagram{display:block;min-width:720px;width:100%;height:auto}.heading{fill:#e2edf5;font-size:12px;font-weight:650}.detail{fill:#9eb4c9;font-size:10px}.pin-label{fill:#cfdfec;font-size:11px}.pin{cursor:pointer;outline:none}.pin:focus-visible{outline:2px solid #69c7b2}</style>
