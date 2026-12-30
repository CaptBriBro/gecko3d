<script lang="ts">
 import type {TripoPlan} from '$lib/models/tripo';
 import {planLines,ignoredText} from '$lib/editor/tripoViews';
 let {plan,title,busy=false,onApprove,onCancel}:{plan:TripoPlan;title:string;busy?:boolean;onApprove:()=>void;onCancel:()=>void}=$props();
</script>
<div class="proposal" role="dialog" aria-label={title}>
 <h4>{title}</h4>
 <ul>{#each planLines(plan) as line}<li>{line}</li>{/each}</ul>
 {#if ignoredText(plan)}<p class="small">{ignoredText(plan)}</p>{/if}
 {#if plan.costo}<p class="warn">Questa operazione consuma crediti Tripo{plan.saldo!=null?` (saldo attuale: ${plan.saldo})`:''} e invia i dati al servizio. Viene eseguita una sola volta.</p>{/if}
 <button disabled={busy} onclick={onApprove}>{plan.costo?'Approva ed esegui una volta':'Conferma'}</button>
 <button disabled={busy} onclick={onCancel}>Annulla</button>
</div>
<style>.proposal{border:2px solid #c90;border-radius:8px;padding:10px 14px;margin:10px 0}h4{margin:0 0 6px}.warn{font-weight:600}.small{font-size:.85em;opacity:.85}button{margin:4px 4px 0 0}</style>
