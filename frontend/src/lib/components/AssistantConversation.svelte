<script lang="ts">
 import type {ChatTurn} from '$lib/models/assistant';
 let {turns,onClear}:{turns:ChatTurn[];onClear:()=>void}=$props();
</script>
<div class="conversation"><div class="row"><b>Conversazione di progetto</b><button onclick={onClear} disabled={!turns.length}>Pulisci sessione</button></div>
 <div class="messages" aria-live="polite">{#each turns as turn}<article class:user={turn.role==='user'}><small>{turn.role==='user'?'TU':'ASSISTENTE'}</small><p>{turn.text}</p></article>{:else}<p class="muted">Chiedi di spostare un componente, collegare pin già noti, cambiare realizzazione o progettare il case. Le proposte non modificano il progetto finché non le approvi.</p>{/each}</div>
</div>
<style>.conversation>.row{justify-content:space-between}.messages{display:flex;flex-direction:column;gap:8px;max-height:350px;overflow:auto;padding:4px 2px}.messages article{border:1px solid #3b5060;background:#1a2530;padding:10px 12px;border-radius:8px;max-width:94%;align-self:flex-start;overflow-wrap:anywhere}.messages article.user{align-self:flex-end;background:#29463f;border-color:#45796b}.messages small{font-weight:700;letter-spacing:1px;font-size:9px}.messages p{margin:5px 0;white-space:pre-wrap;line-height:1.55}</style>
