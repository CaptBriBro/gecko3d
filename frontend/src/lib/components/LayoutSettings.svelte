<script lang="ts">
 import {defaultLayout,type LayoutSettings} from '$lib/models/layout';import type {Project} from '$lib/models/project';
 let {value,method,onChange}:{value:LayoutSettings;method:Project['method'];onChange:(value:LayoutSettings)=>void}=$props();
 const fields:{key:keyof LayoutSettings;label:string;min:number;max:number;step:number;methods:Project['method'][]}[]=[
 {key:'board_margin',label:'Margine scheda (mm)',min:1,max:25,step:.5,methods:['pcb','perfboard']},
 {key:'board_thickness',label:'Spessore scheda (mm)',min:.5,max:5,step:.1,methods:['pcb','perfboard']},
 {key:'via_diameter',label:'Diametro via (mm)',min:.5,max:3,step:.05,methods:['pcb']},
 {key:'via_drill',label:'Foro via (mm)',min:.2,max:2,step:.05,methods:['pcb']},
 {key:'min_annular_ring',label:'Corona anulare minima (mm)',min:.05,max:1,step:.05,methods:['pcb']},
 {key:'min_drill_clearance',label:'Distanza minima tra fori (mm)',min:.1,max:3,step:.05,methods:['pcb']},
 {key:'track_width',label:'Larghezza pista (mm)',min:.2,max:3,step:.05,methods:['pcb']},
 {key:'clearance',label:'Distanza rame (mm)',min:.2,max:3,step:.05,methods:['pcb']},
 {key:'pad_diameter',label:'Diametro pad (mm)',min:.5,max:4,step:.1,methods:['pcb']},
 {key:'perf_pitch',label:'Passo fori (mm)',min:1,max:5,step:.01,methods:['perfboard']},
 {key:'perf_tolerance',label:'Tolleranza foro (mm)',min:.05,max:.5,step:.05,methods:['perfboard']},
 {key:'wire_diameter',label:'Diametro filo (mm)',min:.3,max:5,step:.1,methods:['perfboard','jumper']},
 {key:'wire_slack',label:'Margine taglio (0–1)',min:0,max:1,step:.05,methods:['perfboard','jumper']}];
 function edit(f:typeof fields[number],input:HTMLInputElement){const v=input.valueAsNumber;if(Number.isFinite(v)&&v>=f.min&&v<=f.max)onChange({...value,[f.key]:v});else input.value=String(value[f.key]??defaultLayout[f.key])}
</script>
<div class="fields">{#if method==='pcb'}<label>Strati rame<select value={value.pcb_layers??2} onchange={e=>onChange({...value,pcb_layers:Number(e.currentTarget.value) as 1|2})}><option value={1}>1 · Top</option><option value={2}>2 · Top / Bottom</option></select></label>{/if}{#each fields.filter(f=>f.methods.includes(method)) as f}<label>{f.label}<input type="number" min={f.min} max={f.max} step={f.step} value={value[f.key]??defaultLayout[f.key]} onchange={e=>edit(f,e.currentTarget)}/></label>{/each}</div>
