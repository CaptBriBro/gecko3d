<script lang="ts">
 import type {TripoStatus} from '$lib/models/tripo';
 let {status,busy=false,onConnect,onLogout}:{status:TripoStatus|null;busy?:boolean;onConnect:()=>void;onLogout:()=>void}=$props();
 const label=$derived(!status?'Verifica in corso…':status.stato==='collegato'?'Account Tripo collegato':status.stato==='attesa_browser'?'In attesa del login nel browser':status.stato==='errore'?'Collegamento non riuscito':'Account Tripo non collegato');
</script>
<div class="card" class:ok={status?.stato==='collegato'}>
 <strong>{label}</strong>
 {#if status?.stato==='attesa_browser'}
  <p>Si è aperta la pagina di login di Tripo. Se non la vedi, <a href={status.url_login} target="_blank" rel="noreferrer noopener">aprila da qui</a>, accedi e torna su questa scheda.</p>
 {:else if status?.stato==='errore'}
  <p>Errore: {status.errore}. Controlla la connessione e riprova; se il login è scaduto esci e collegati di nuovo.</p>
 {:else if status?.stato!=='collegato'}
  <p>Collega una volta il tuo account Tripo: il login viene ricordato su questo computer finché non esci.</p>
 {/if}
 <div>
  {#if status?.stato!=='collegato'}<button disabled={busy} onclick={onConnect}>{status?.login_ricordato?'Ricollega account':'Collega account Tripo'}</button>{/if}
  {#if status?.stato==='collegato'||status?.login_ricordato}<button disabled={busy} onclick={onLogout}>Esci e dimentica il login</button>{/if}
 </div>
</div>
<style>.card{border:1px solid #8886;border-radius:8px;padding:10px 12px;margin:8px 0}.card.ok{border-color:#3a7}p{margin:6px 0}button{margin:4px 4px 0 0}</style>
