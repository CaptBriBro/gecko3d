<script lang="ts">
 import {api} from '$lib/services/api';
 let {ref,alt}:{ref:string;alt:string}=$props();
 let url=$state('');
 $effect(()=>{let alive=true,u='';api.tripoPreview(ref).then(b=>{if(alive){u=URL.createObjectURL(b);url=u}}).catch(()=>{});return()=>{alive=false;if(u)URL.revokeObjectURL(u)}});
</script>
{#if url}<img src={url} {alt}/>{:else}<div class="ph">anteprima</div>{/if}
<style>img,.ph{width:100%;aspect-ratio:1;object-fit:contain;border-radius:6px;background:#8882}.ph{display:flex;align-items:center;justify-content:center;opacity:.6;font-size:.8em}</style>
