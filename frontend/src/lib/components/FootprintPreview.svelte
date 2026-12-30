<script lang="ts">
 import type {Footprint} from '$lib/models/assets';
 let {footprint}:{footprint:Footprint}=$props();
 let margin=$derived(Math.max(2,Math.max(footprint.width,footprint.length)*.12));
 let font=$derived(Math.max(.45,Math.min(1.5,Math.max(footprint.width,footprint.length)/25)));
</script>
<svg class="board" viewBox={`${-footprint.width/2-margin} ${-footprint.length/2-margin} ${footprint.width+2*margin} ${footprint.length+2*margin}`} role="img" aria-label="Footprint importato, coordinate XY">
 <rect x={-footprint.width/2} y={-footprint.length/2} width={footprint.width} height={footprint.length} fill="#254b40" stroke="#84b3a5" stroke-width=".12" stroke-dasharray=".5 .3"/>
 <path d={`M${-footprint.width/2-margin} 0H${footprint.width/2+margin} M0 ${-footprint.length/2-margin}V${footprint.length/2+margin}`} stroke="#748f8c" stroke-width=".08"/>
 {#each footprint.pads as pad}
  <g transform={`translate(${pad.x} ${-pad.y}) rotate(${-pad.rotation})`}>
   {#if pad.shape==='circle'}<ellipse rx={pad.width/2} ry={pad.length/2} fill={pad.kind==='np_thru_hole'?'#789297':'#c6a45e'}/>{:else}<rect x={-pad.width/2} y={-pad.length/2} width={pad.width} height={pad.length} rx={['oval','roundrect'].includes(pad.shape)?Math.min(pad.width,pad.length)/4:0} fill={pad.kind==='np_thru_hole'?'#789297':'#c6a45e'}/>{/if}
   {#if pad.drill.length}<ellipse rx={pad.drill[0]/2} ry={(pad.drill[1]??pad.drill[0])/2} fill="#17232b"/>{/if}
  </g>
  <text x={pad.x} y={-pad.y-pad.length/2-font*.3} text-anchor="middle" font-size={font} fill="#f2e7ca">{pad.number||'NPTH'}</text>
 {/each}
</svg>
<p class="muted">{footprint.width.toFixed(2)} × {footprint.length.toFixed(2)} mm · {footprint.pads.length} pad · vista dall’alto, Y verso l’alto. Contorno rettangolare d’ingombro, non artwork produttivo.</p>
