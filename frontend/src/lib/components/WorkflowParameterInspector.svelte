<script lang="ts">
 import {simpleField} from '$lib/workflow/guide';
 import type {WorkflowStep} from '$lib/models/unified';
 import {actionSchema,rows,errors,seed,setAt,parseScalar,limitText,labelFor,resolve,type Row,type Path} from '$lib/workflow/inspector';
 let {raw,onDraft,disabled=false,simple=false}:{raw:string;onDraft:(raw:string)=>void;disabled?:boolean;simple?:boolean}=$props();
 let expanded=$state(new Set<string>(['["options"]','["recipe"]','["settings"]','["placement"]']));
 let showOptional=$state(false);
 let problem=$state('');let overrides=$state(new Map<string,number>());
 function parse(s:string):WorkflowStep['action']|null{try{const a=JSON.parse(s);if(!a||typeof a!=='object'||Array.isArray(a)||typeof a.kind!=='string')return null;actionSchema(a.kind);return a}catch{return null}}
 let draft=$derived(parse(raw));
 let view=$derived(draft?rows(draft,expanded,500,overrides):{rows:[],truncated:false});
 let visibleRows=$derived(simple&&!showOptional?view.rows.filter(r=>(r.required||r.value!==undefined)&&(draft?.kind!=='surface_opening'||r.path.length===1||['shape','width_mm','height_mm','border_mm','angle_deg'].includes(String(r.path[1])))):view.rows);
 let issues=$derived(draft?errors(draft):['Ricetta JSON non valida.']);
 const friendly=(k:string)=>simple&&draft?simpleField(draft.kind,k):null;
 const fieldLabel=(k:string)=>friendly(k)?.label??labelFor(k);
 const key=(p:Path)=>JSON.stringify(p);
 function toggle(p:Path){const s=new Set(expanded),k=key(p);s.has(k)?s.delete(k):s.add(k);expanded=s;}
 function open(p:Path){expanded=new Set([...expanded,key(p)]);}
 function update(p:Path,v:unknown,remove=false){if(!draft||disabled)return;try{const next=setAt(draft,p,v,remove);if(remove)overrides=new Map();problem='';onDraft(JSON.stringify(next,null,2));}catch(e){problem=String(e)}}
 function scalar(row:Row,text:string){try{update(row.path,parseScalar(row.schema,text))}catch(e){problem=String(e)}}
 function addField(row:Row){update(row.path,seed(row.variants.length?{anyOf:row.variants,...(row.schema.default!==undefined?{default:row.schema.default}:{})}:row.schema));open(row.path)}
 function addItem(row:Row){if(!Array.isArray(row.value)||!row.schema.items)return;const i=row.value.length;if(i>=(row.schema.maxItems??100))return;update([...row.path,i],seed(row.schema.items));open(row.path);open([...row.path,i]);}
 function chooseVariant(row:Row,text:string){const i=Number(text);if(!text||i<0||i>=row.variants.length||i===row.selected)return;const next=new Map<string,number>();next.set(key(row.path),i);overrides=next;update(row.path,seed(row.variants[i]));open(row.path)}
 function variantLabel(s:Row['schema'],i:number){const r=resolve(s);return String(r.properties?.kind?.const??r.title??r.type??`Variante ${i+1}`)}
 function summary(v:unknown){if(v===undefined)return 'omesso';const s=JSON.stringify(v);return s.length>150?s.slice(0,147)+'…':s;}
</script>
<div class="parameter-editor" aria-label="Ispettore parametrico workflow">
 <p>Controlla le dimensioni, poi premi <b>Salva modifiche</b>. I valori non impostati usano le impostazioni predefinite, se disponibili.</p>{#if simple}<label><input type="checkbox" bind:checked={showOptional}/> Mostra anche le impostazioni tecniche e facoltative</label>{/if}
 {#if !draft}<p role="alert">Ricetta non leggibile. Passa alla modalità JSON per correggerla.</p>
 {:else}
  {#each visibleRows as row (key(row.path))}
   <div class="parameter-row" style:--depth={Math.min(row.depth,6)}>
    <div class="heading"><strong>{fieldLabel(row.key)}</strong>{#if row.required}<small>obbligatorio</small>{/if}{#if row.unknown}<small>campo non dichiarato</small>{/if}{#if row.canRemove&&row.schema.const===undefined}<button type="button" disabled={disabled} onclick={()=>update(row.path,null,true)} aria-label={'Rimuovi '+row.key}>Rimuovi</button>{/if}</div>
    {#if row.kind==='missing'}
     <div class="line"><span class="hint">{row.schema.default!==undefined?'Predefinito: '+summary(row.schema.default):row.required?'Da compilare':'Non specificato'}</span><button type="button" disabled={disabled} onclick={()=>addField(row)}>Imposta</button></div>
    {:else}
     {#if row.variants.length}
      <label>Tipo <select disabled={disabled} value={row.selected<0?'':String(row.selected)} onchange={e=>chooseVariant(row,e.currentTarget.value)}><option value="" disabled>Seleziona tipo</option>{#each row.variants as variant,i}<option value={String(i)}>{variantLabel(variant,i)}</option>{/each}</select></label>
      <small>Cambiare tipo sostituisce il valore di questa proprietà.</small>
     {/if}
     {#if row.kind==='group'}
      <div class="line"><button type="button" disabled={disabled} aria-expanded={expanded.has(key(row.path))} onclick={()=>toggle(row.path)}>{expanded.has(key(row.path))?'− Chiudi':'+ Apri'} {Array.isArray(row.value)?`(${row.value.length})`:''}</button>{#if Array.isArray(row.value)&&row.schema.items&&!row.schema.prefixItems}<button type="button" disabled={disabled||row.value.length>=(row.schema.maxItems??100)} onclick={()=>addItem(row)}>Aggiungi elemento</button>{/if}</div>
     {:else if row.kind==='number'||row.kind==='string'}
      <input aria-label={fieldLabel(row.key)} disabled={disabled} type={row.kind==='number'?'number':'text'} step={row.schema.type==='integer'?'1':'any'} min={row.schema.minimum} max={row.schema.maximum} maxlength={row.schema.maxLength} value={row.value===null?'':String(row.value)} onchange={e=>scalar(row,e.currentTarget.value)}/>
     {:else if row.kind==='boolean'}
      <select aria-label={fieldLabel(row.key)} disabled={disabled} value={row.value===true?'yes':row.value===false?'no':''} onchange={e=>update(row.path,e.currentTarget.value==='yes')}><option value="" disabled>Seleziona</option><option value="yes">Sì</option><option value="no">No</option></select>
     {:else if row.kind==='enum'}
      <select aria-label={fieldLabel(row.key)} disabled={disabled} value={String(row.schema.enum!.findIndex(v=>v===row.value))} onchange={e=>update(row.path,row.schema.enum![Number(e.currentTarget.value)])}><option value="-1" disabled>Seleziona</option>{#each row.schema.enum! as value,i}<option value={String(i)}>{simple&&row.key==='shape'&&draft.kind==='surface_opening'?(value==='rectangle'?'Rettangolare':'Tonda / ovale'):String(value)}</option>{/each}</select>
     {:else if row.kind==='const'||row.kind==='null'}<span class="hint">{summary(row.value)}</span>
     {:else if row.kind==='union'}<small>Seleziona una variante per compilare oppure conserva il valore in modalità JSON.</small>
     {:else}<span class="hint">{summary(row.value)}</span><small>Struttura libera o tipo non corrispondente: modifica in modalità JSON.</small>{/if}
    {/if}
    {#if friendly(row.key)}<small>{friendly(row.key)?.help}</small>{/if}
    {#if limitText(row.schema)}<small>{limitText(row.schema)}</small>{/if}
   </div>
  {/each}
  {#if view.truncated}<p role="status">Limite della visualizzazione raggiunto. I dati non visualizzati sono conservati nel JSON.</p>{/if}
  {#if issues.length}<details open><summary>{issues.length} segnalazioni di schema nella bozza</summary><ul>{#each issues.slice(0,30) as issue}<li>{issue}</li>{/each}</ul></details>{:else}<p class="ok" role="status">Nessuna segnalazione nei controlli preliminari di schema.</p>{/if}
 {/if}
 {#if problem}<p role="alert">{problem}</p>{/if}
 <small>La verifica geometrica avviene quando premi Calcola e controlla. Salvare i parametri non equivale ad approvare il risultato.</small>
</div>
<style>
 .parameter-editor{max-height:640px;overflow:auto;padding:8px;border:1px solid #71849866;border-radius:6px}.parameter-editor p{font-size:.85rem;margin:5px 0 10px}.parameter-row{margin:5px 0 5px calc(var(--depth)*9px);border-left:2px solid #71849855;padding:5px 7px;min-width:0}.heading,.line{display:flex;align-items:center;gap:7px;flex-wrap:wrap}.heading strong{overflow-wrap:anywhere;font-size:.88rem}.heading button{margin-left:auto}.parameter-row input,.parameter-row select{box-sizing:border-box;width:100%;margin:4px 0}.parameter-row small,.parameter-editor>small{display:block;color:inherit;opacity:.78;font-size:.75rem;overflow-wrap:anywhere}.hint{font-size:.8rem;overflow-wrap:anywhere}.line button{margin-left:auto}.parameter-editor button{font-size:.78rem}.parameter-editor [role=alert]{color:#e07777}.ok{color:#74c4a4}.parameter-editor ul{padding-left:18px;font-size:.8rem;overflow-wrap:anywhere}
</style>
