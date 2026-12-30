<script lang="ts">
 import type {PrototypeGeometry,PrototypeRecipe} from '$lib/models/schematic';
 let {geometry,recipe}:{geometry:PrototypeGeometry;recipe?:PrototypeRecipe}=$props();
 let selected=$state(''),side=$state<'top'|'bottom'>('top');
 let board=$derived(geometry.boards.find(b=>b.id===selected)??geometry.boards[0]);
 let w=$derived(board.rect[2]-board.rect[0]),h=$derived(board.rect[3]-board.rect[1]);
 const px=(x:number)=>side==='bottom'?board.rect[0]+board.rect[2]-x:x;
</script>
<h3>Ingombri nominali: {geometry.valid?'nessuna incompatibilità rilevata':'incompatibili'}</h3>
{#each geometry.issues as i}<p class:error={i.severity==='error'}><b>{i.code}</b> — {i.message}</p>{/each}
{#if geometry.unmodeled_instances.length}<p>Corpi non modellati: {geometry.unmodeled_instances.join(', ')}.</p>{/if}
<div class="row"><label>Basetta <select bind:value={selected}><option value="">Prima basetta</option>{#each geometry.boards as b}<option value={b.id}>{b.id} ({b.kind})</option>{/each}</select></label><label>Vista <select bind:value={side}><option value="top">Componenti</option><option value="bottom">Saldature (specchiata)</option></select></label></div>
<svg role="img" aria-label="Posizioni nominali di fori e componenti" viewBox={`${board.rect[0]-1} ${board.rect[1]-1} ${w+2} ${h+2}`}>
 <rect x={board.rect[0]} y={board.rect[1]} width={w} height={h} fill={board.kind==='breadboard'?'#ddd':'#b99b63'} stroke="#777" stroke-width="0.2"/>
 {#each board.y_positions as y,r}{#each board.x_positions as x,c}<circle cx={px(x)} cy={y} r="0.35" fill="#344454"><title>{r}, {c}</title></circle>{/each}{/each}
 {#each geometry.bodies.filter(b=>b.board===board.id&&b.side===side) as b}
 <rect x={Math.min(px(b.rect[0]),px(b.rect[2]))} y={b.rect[1]} width={b.rect[2]-b.rect[0]} height={b.rect[3]-b.rect[1]} fill="#42739c" fill-opacity="0.55" stroke="#294c6b" stroke-width="0.2"/>
 <text x={px((b.rect[0]+b.rect[2])/2)} y={(b.rect[1]+b.rect[3])/2} font-size="1.5" text-anchor="middle" fill="#fff">{b.label}</text>
 {/each}
 {#each geometry.pins.filter(p=>p.board===board.id) as p}<circle cx={px(board.x_positions[p.column])} cy={board.y_positions[p.row]} r="0.65" fill="#e4a42c" stroke="#80581d" stroke-width="0.15"><title>{p.instance_id}:{p.pin} ({p.row},{p.column})</title></circle>{/each}
 {#if recipe && (board.kind==='breadboard'?side==='top':side==='bottom')}
 {#each recipe.boards.find(b=>b.id===board.id)?.cuts??[] as cut}
 <path d={`M${px((board.x_positions[cut[1]]+board.x_positions[cut[1]+1])/2)} ${board.y_positions[cut[0]]-.8}v1.6`} stroke="#b72727" stroke-width=".45"><title>Taglio tra colonne {cut[1]} e {cut[1]+1}</title></path>
 {/each}
 {#each recipe.wires as wire}
 {#if wire.first.board===board.id&&wire.second.board===board.id}
 <line x1={px(board.x_positions[wire.first.column])} y1={board.y_positions[wire.first.row]} x2={px(board.x_positions[wire.second.column])} y2={board.y_positions[wire.second.row]} stroke={wire.kind==='solder_bridge'?'#ddd':'#bf5b32'} stroke-width={wire.kind==='solder_bridge'?'.65':'.35'} stroke-dasharray={wire.kind==='solder_bridge'?'none':'1 .5'}><title>{wire.kind} — collegamento schematico</title></line>
 {:else if wire.first.board===board.id||wire.second.board===board.id}
 {@const local=wire.first.board===board.id?wire.first:wire.second}
 {@const remote=wire.first.board===board.id?wire.second:wire.first}
 <circle cx={px(board.x_positions[local.column])} cy={board.y_positions[local.row]} r=".75" fill="none" stroke="#bf5b32" stroke-width=".4"><title>Verso {remote.board} ({remote.row},{remote.column})</title></circle>
 {/if}
 {/each}
 {/if}
</svg>
<p><small>{geometry.note} I terminali assegnati sono evidenziati su entrambi i lati; i collegamenti dichiarati sono segmenti schematici, non percorsi fisici né istruzioni di saldatura. La vista non è una dima di foratura.</small></p>
<style>svg{width:100%;max-height:420px;display:block;margin:12px 0}.error{color:#d55}label{display:flex;gap:6px;align-items:center}</style>
