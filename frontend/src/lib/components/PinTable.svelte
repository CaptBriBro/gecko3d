<script lang="ts">
 import {newPin} from '$lib/models/project';import type {Pin,Kind} from '$lib/models/project';
 let {pins,onChange}:{pins:Pin[];onChange:(p:Pin[])=>void}=$props();
 const kinds:Kind[]=['unknown','power_in','power_out','ground','input','output','bidirectional','passive'];
 function edit(i:number,patch:Partial<Pin>){onChange(pins.map((p,j)=>j===i?{...p,...patch}:p))}
 function add(){let n=1;while(pins.some(p=>p.number===String(n)))n++;onChange([...pins,{...newPin(),number:String(n),name:'PIN'+n}])}
</script>
<h3>Pinnatura</h3><button onclick={add} disabled={pins.length>=200}>+ Pin</button>
<div class="table-scroll"><table><thead><tr>{#each ['N°','Nome','Tipo','V','X mm','Y mm',''] as h}<th>{h}</th>{/each}</tr></thead><tbody>{#each pins as p,i}<tr>
<td><input aria-label="Numero pin" value={p.number} onchange={e=>edit(i,{number:e.currentTarget.value,evidence:null,pad_evidence:null})}/></td><td><input aria-label="Nome pin" value={p.name} onchange={e=>edit(i,{name:e.currentTarget.value,evidence:null})}/></td><td><select aria-label="Tipo pin" value={p.kind} onchange={e=>edit(i,{kind:e.currentTarget.value as Kind,evidence:null})}>{#each kinds as k}<option value={k}>{k}</option>{/each}</select></td><td><input aria-label="Tensione" type="number" step=".1" value={p.voltage??''} onchange={e=>edit(i,{voltage:e.currentTarget.value===''?null:e.currentTarget.valueAsNumber,evidence:null})}/></td><td><input aria-label="X" type="number" step=".01" value={p.x} onchange={e=>edit(i,{x:e.currentTarget.valueAsNumber,pad_evidence:null})}/></td><td><input aria-label="Y" type="number" step=".01" value={p.y} onchange={e=>edit(i,{y:e.currentTarget.valueAsNumber,pad_evidence:null})}/></td><td><button aria-label="Rimuovi pin" onclick={()=>onChange(pins.filter((_,j)=>i!==j))}>×</button></td></tr>{/each}</tbody></table></div>
<style>.table-scroll{overflow:auto}table{border-collapse:collapse;min-width:540px;width:100%}td,th{padding:3px;text-align:left}td input{min-width:55px;width:100%}td select{min-width:100px}</style>
