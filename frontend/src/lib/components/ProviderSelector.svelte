<script lang="ts">
 import type {ProviderProfile} from '$lib/models/design';
 let {profiles=[],value='',vision=false,onSelect,onVision}:{profiles:ProviderProfile[];value:string;vision:boolean;onSelect:(id:string)=>void;onVision:(v:boolean)=>void}=$props();
 let profile=$derived(profiles.find(p=>p.id===value));
</script>
<label>Provider / modello<select value={value} onchange={e=>{onSelect(e.currentTarget.value);onVision(false)}}><option value="">Manuale / LLM esterno</option>{#each profiles as p}<option value={p.id} disabled={!p.ready}>{p.label} · {p.model}{p.ready?'':' (credenziale mancante)'}</option>{/each}</select></label>
{#if !profiles.length}<p class="muted">Nessun provider configurato. Puoi usare la modalità manuale oppure definire i profili sul server (vedi README).</p>{/if}
<label class="check"><input type="checkbox" checked={vision} disabled={!!profile&&!profile.vision} onchange={e=>onVision(e.currentTarget.checked)}/> Includi immagini delle pagine PDF (vision)</label>
{#if profile}<p class="warning">Le pagine selezionate e la richiesta saranno inviate al provider scelto. Nessun invio automatico.</p>{:else}<p class="muted">Esporta il pacchetto del prompt, usa il tuo LLM e incolla il JSON risultante.</p>{/if}
