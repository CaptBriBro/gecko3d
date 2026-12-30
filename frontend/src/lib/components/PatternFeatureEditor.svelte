<script lang="ts">
 import type {Feature,FeaturePattern,Vec3} from '$lib/models/parametric';
 import {featureLabels} from '$lib/models/parametric';
 import DimensionInput from './DimensionInput.svelte';
 let {feature,sources,onChange}:{feature:Feature & FeaturePattern;sources:Feature[];onChange:(f:Feature)=>void}=$props();
 function vector(key:'vector'|'origin',i:number,value:number){const v=[...feature[key]] as Vec3;v[i]=value;onChange({...feature,[key]:v})}
</script>
<p class="muted">Replica il materiale aggiunto o rimosso dalla lavorazione sorgente. Il numero comprende l'originale. Le copie devono avere effetto completo.</p>
<label>Sorgente<select value={feature.source_id} onchange={e=>onChange({...feature,source_id:e.currentTarget.value})}>
 {#if !sources.some(s=>s.id===feature.source_id)}<option value={feature.source_id}>Sorgente non attiva</option>{/if}
 {#each sources as s (s.id)}<option value={s.id}>{s.label??featureLabels[s.kind]} · {s.id.slice(0,8)}</option>{/each}
</select></label>
<label>Tipo<select value={feature.mode} onchange={e=>{const mode=e.currentTarget.value as FeaturePattern['mode'];onChange({...feature,mode,count:mode==='mirror'?2:feature.count})}}><option value="linear">Lineare</option><option value="circular">Circolare</option><option value="mirror">Specchio</option></select></label>
{#each ['X','Y','Z'] as axis,i}<DimensionInput label={`${feature.mode==='linear'?'Passo':feature.mode==='circular'?'Asse':'Normale'} ${axis}`} value={feature.vector[i]} onChange={v=>vector('vector',i,v)}/>{/each}
{#if feature.mode!=='linear'}{#each ['X','Y','Z'] as axis,i}<DimensionInput label={`Origine ${axis}`} value={feature.origin[i]} onChange={v=>vector('origin',i,v)}/>{/each}{/if}
{#if feature.mode!=='mirror'}<DimensionInput label="Numero totale" min={2} max={32} step={1} value={feature.count} onChange={v=>onChange({...feature,count:Math.round(v)})}/>{/if}
{#if feature.mode==='circular'}<DimensionInput label="Passo angolare °" min={.001} max={359.999} value={feature.angle_step} onChange={v=>onChange({...feature,angle_step:v})}/>{/if}
