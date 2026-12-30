<script lang="ts">
 import type {SketchSection,Vec3} from '$lib/models/parametric';
 import DimensionInput from './DimensionInput.svelte';
 import SketchProfile from './SketchProfile.svelte';
 let {section,onChange,fixedPlane=false}:{section:SketchSection;onChange:(s:SketchSection)=>void;fixedPlane?:boolean}=$props();
 function vector(key:'origin'|'normal'|'x_dir',i:number,v:number){const a=[...section.plane[key]] as Vec3;a[i]=v;onChange({...section,plane:{...section.plane,[key]:a}})}
</script>
{#if !fixedPlane}
<p class="muted">Coordinate locali del corpo. Normale e asse U devono essere ortogonali e non nulli.</p>
{#each ['origin','normal','x_dir'] as key}
 <div class="fields">{#each ['X','Y','Z'] as axis,i}<DimensionInput label={`${key==='origin'?'Origine':key==='normal'?'Normale':'Asse U'} ${axis}`} value={section.plane[key as 'origin'|'normal'|'x_dir'][i]} onChange={v=>vector(key as 'origin'|'normal'|'x_dir',i,v)}/>{/each}</div>
{/each}
{/if}
<SketchProfile allowConstraints={true} profile={section.profile} onChange={profile=>onChange({...section,profile})}/>
