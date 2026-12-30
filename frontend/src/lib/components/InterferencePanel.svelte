<script lang="ts">
 import type {InterferenceReport} from '$lib/models/interference';
 let {report,onSelect}:{report:InterferenceReport|null|undefined;onSelect?:(id:string)=>void}=$props();
</script>
{#if report}
 <section aria-label="Controllo interferenze" class="interference">
  <h3>Interferenze CAD</h3>
  {#if report.issues.length}<p class="warning">{report.issues.length} coppie con interferenze, giochi insufficienti o verifiche incomplete. Correggi o verifica prima di stampare.</p>{:else if report.complete}<p>Nessuna compenetrazione rilevata nei solidi visibili. {report.minimum_clearance_mm?`Gioco richiesto: ${report.minimum_clearance_mm} mm.`:""}</p>{/if}
  {#if !report.complete}<p class="warning">Controllo incompleto. {report.skipped.join(', ')}</p>{/if}
  {#each report.issues as issue}<div class="issue"><p>{issue.message}</p>{#if onSelect}<div class="row"><button onclick={()=>onSelect?.(issue.first)}>{issue.first_name}</button><button onclick={()=>onSelect?.(issue.second)}>{issue.second_name}</button></div>{/if}</div>{/each}
  <small>{report.tested_pairs} coppie verificate esattamente · {report.minimum_clearance_mm?`Gioco minimo richiesto: ${report.minimum_clearance_mm} mm.`:"Nessun gioco minimo richiesto."} Non è una verifica continua del movimento.</small>
 </section>
{/if}
<style>.interference{border:1px solid #8794a54d;padding:10px;border-radius:6px;margin:8px 0}.issue{border-top:1px solid #8794a54d;padding:4px 0}h3{margin:0}p{margin:6px 0}small{opacity:.7}</style>
