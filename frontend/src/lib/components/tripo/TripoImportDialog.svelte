<script lang="ts">
 import type {TripoPlan} from '$lib/models/tripo';
 let {plan,defaultSize,busy=false,onConfirm,onCancel}:{plan:TripoPlan;defaultSize:number;busy?:boolean;onConfirm:(size:number,name:string)=>void;onCancel:()=>void}=$props();
 let size=$state(0),name=$state('');
 $effect(()=>{size=defaultSize;name=plan.nome??'Modello Tripo'});
 const valid=$derived(size>=0.1&&size<=10000&&name.trim().length>0);
</script>
<div class="import" role="dialog" aria-label="Importa modello">
 <h4>Importa nel progetto</h4>
 <label>Nome <input bind:value={name} maxlength="160"/></label>
 <label>Misura reale del lato più lungo (mm) <input type="number" min="0.1" max="10000" step="0.5" bind:value={size}/></label>
 <p class="small">Il modello generato non ha unità: questa misura fissa la scala, così pareti, vani e fori che scaverai avranno i millimetri giusti. Esempio: un vaso alto 12 cm → 120.</p>
 {#if plan.costo}<p class="warn">Il server richiede un'esportazione che può consumare crediti{plan.saldo!=null?` (saldo: ${plan.saldo})`:''}.</p>{/if}
 <button disabled={busy||!valid} onclick={()=>onConfirm(size,name.trim())}>{plan.costo?'Approva esportazione e importa':'Scarica e importa'}</button>
 <button disabled={busy} onclick={onCancel}>Annulla</button>
</div>
<style>.import{border:2px solid #39c;border-radius:8px;padding:10px 14px;margin:10px 0}label{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:6px 0}input[type=number]{width:110px}.small{font-size:.85em;opacity:.85}.warn{font-weight:600}button{margin:4px 4px 0 0}</style>
