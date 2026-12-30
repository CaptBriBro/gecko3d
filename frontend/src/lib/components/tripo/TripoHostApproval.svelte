<script lang="ts">
 let {host,busy=false,onApprove,onCancel}:{host:string;busy?:boolean;onApprove:()=>void;onCancel:()=>void}=$props();
</script>
<div class="host" role="alertdialog" aria-label="Approva storage">
 <p>Tripo vuole consegnare il file da <b>{host}</b>, un archivio non ancora approvato. Approvalo solo se è uno storage di Tripo o di un cloud noto (es. amazonaws, aliyuncs, cloudfront). La scelta viene ricordata.</p>
 <button disabled={busy} onclick={onApprove}>Approva {host} e riprova</button>
 <button disabled={busy} onclick={onCancel}>Annulla</button>
</div>
<style>.host{border:2px solid #c55;border-radius:8px;padding:10px 14px;margin:10px 0}button{margin:4px 4px 0 0}</style>
