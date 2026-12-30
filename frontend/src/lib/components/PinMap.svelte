<script lang="ts">
 import type {Component,Pin} from '$lib/models/project';
 let {component,onChange}:{component:Component;onChange:(p:Pin[])=>void}=$props();
 let selected=$state(0);
 const W=320,H=220;
 let scale=$derived(Math.min(260/Math.max(.1,component.width),180/Math.max(.1,component.length)));
 function place(e:MouseEvent){const r=e.currentTarget instanceof HTMLElement?e.currentTarget.getBoundingClientRect():null;if(!r||!component.pins[selected]||e.detail===0)return;const x=((e.clientX-r.left)/r.width*W-W/2)/scale,y=(H/2-(e.clientY-r.top)/r.height*H)/scale;if(Math.abs(x)>component.width/2||Math.abs(y)>component.length/2)return;onChange(component.pins.map((p,i)=>i===selected?{...p,x:Math.round(x*100)/100,y:Math.round(y*100)/100,pad_evidence:null}:p))}
</script>
{#if component.pins.length}
<label>Pin da posizionare<select bind:value={selected}>{#each component.pins as pin,i}<option value={i}>{pin.number} · {pin.name}</option>{/each}</select></label>
<button class="pin-map" aria-label="Posiziona il pin sul PCB; in alternativa usa le coordinate nella tabella" onclick={place}><svg viewBox="0 0 320 220" role="img" aria-label="Mappa pin del PCB, vista dall'alto"><rect x="0" y="0" width="320" height="220" rx="4" fill="#18222c"/><rect x={W/2-component.width*scale/2} y={H/2-component.length*scale/2} width={component.width*scale} height={component.length*scale} fill="#254c43" stroke="#80ad9c"/><path d="M160 12V208M12 110H308" stroke="#66858c" stroke-dasharray="3 4"/><text x="165" y="19" fill="#c6d5dc" font-size="10">+Y</text><text x="288" y="105" fill="#c6d5dc" font-size="10">+X</text>{#each component.pins as p,i}<circle cx={W/2+p.x*scale} cy={H/2-p.y*scale} r={i===selected?6:4} fill={i===selected?'#f4e3a8':'#c6a665'} stroke="#121e23"/><text x={W/2+p.x*scale+7} y={H/2-p.y*scale-5} fill="#e6edf2" font-size="9">{p.number}</text>{/each}<text x="160" y="214" text-anchor="middle" fill="#9aadb8" font-size="9">FRONT / −Y</text></svg></button>
<p class="muted">Clicca sul PCB per posizionare il pin selezionato. Cambiare le coordinate scollega il footprint precedente, da rigenerare o importare.</p>{/if}
<style>.pin-map{display:block;width:100%;padding:0;border:0;background:transparent;cursor:crosshair}.pin-map svg{display:block;width:100%;height:auto}</style>
