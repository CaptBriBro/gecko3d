<script lang="ts">
 let {formulas=$bindable({})}:{formulas?:Record<string,string>}=$props();
 let name=$state(''),expression=$state(''),error=$state('');
 function add(){error='';const key=name.trim();const value=expression.trim();if(!/^[A-Za-z][A-Za-z0-9_]{0,79}$/.test(key)||!value){error='Inserisci un nome di parametro e una formula.';return}formulas={...formulas,[key]:value};name='';expression=''}
 function remove(key:string){const next={...formulas};delete next[key];formulas=next}
</script>
<details><summary>Quote derivate (facoltative)</summary><p class="muted">Scegli una quota già esposta dalla classe. Usa i nomi delle altre quote, numeri, parentesi e + − × ÷ (scrivi * e /).</p>
 {#each Object.entries(formulas) as [key,value]}<div class="row"><code>{key} = {value}</code><button onclick={()=>{name=key;expression=value}}>Modifica</button><button onclick={()=>remove(key)}>Rimuovi</button></div>{/each}
 <label>Parametro da calcolare<input bind:value={name} placeholder="height"/></label><label>Formula<input bind:value={expression} placeholder="width / 5"/></label><button onclick={add}>Aggiungi / aggiorna formula</button>{#if error}<p role="alert">{error}</p>{/if}
</details>
