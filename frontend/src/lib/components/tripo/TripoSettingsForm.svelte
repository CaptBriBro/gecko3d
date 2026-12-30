<script lang="ts">
 import type {TripoSettings} from '$lib/models/tripo';
 let {settings,disabled=false,onChange}:{settings:TripoSettings;disabled?:boolean;onChange:(s:TripoSettings)=>void}=$props();
 let expert=$state(false);
 function set<K extends keyof TripoSettings>(k:K,v:TripoSettings[K]){onChange({...settings,[k]:v})}
 const num=(e:Event)=>{const v=(e.currentTarget as HTMLInputElement).valueAsNumber;return Number.isFinite(v)?v:null};
</script>
<fieldset {disabled}>
 <legend>Impostazioni (ricordate automaticamente)</legend>
 <label><input type="checkbox" checked={settings.texture} onchange={(e)=>set('texture',(e.currentTarget as HTMLInputElement).checked)}/> Colori e texture</label>
 <label><input type="checkbox" checked={settings.pbr} onchange={(e)=>set('pbr',(e.currentTarget as HTMLInputElement).checked)}/> Materiali realistici (PBR, attiva anche le texture)</label>
 <label>Qualità texture <select value={settings.qualita_texture} onchange={(e)=>set('qualita_texture',(e.currentTarget as HTMLSelectElement).value as TripoSettings['qualita_texture'])}><option value="fast">Veloce</option><option value="standard">Standard</option><option value="detailed">Dettagliata</option><option value="extreme">Massima</option></select></label>
 <label>Dimensione reale proposta all'import (lato più lungo, mm) <input type="number" min="0.1" max="10000" step="0.5" value={settings.lato_reale_mm_predefinito} onchange={(e)=>{const v=num(e);if(v&&v>=0.1)set('lato_reale_mm_predefinito',v)}}/></label>
 <button type="button" class="link" onclick={()=>expert=!expert}>{expert?'Nascondi opzioni avanzate':'Opzioni avanzate'}</button>
 {#if expert}
  <label>Versione modello <input placeholder="automatica" value={settings.versione_modello??''} maxlength="64" onchange={(e)=>set('versione_modello',(e.currentTarget as HTMLInputElement).value.trim()||null)}/></label>
  <label>Qualità geometria <select value={settings.qualita_geometria} onchange={(e)=>set('qualita_geometria',(e.currentTarget as HTMLSelectElement).value as TripoSettings['qualita_geometria'])}><option value="standard">Standard</option><option value="detailed">Dettagliata</option></select></label>
  <label>Limite facce <input type="number" min="500" max="5000000" step="500" placeholder="automatico" value={settings.limite_facce??''} onchange={(e)=>set('limite_facce',num(e))}/></label>
  <label>Orientamento <select value={settings.orientamento} onchange={(e)=>set('orientamento',(e.currentTarget as HTMLSelectElement).value as TripoSettings['orientamento'])}><option value="default">Predefinito</option><option value="align_image">Allinea alla foto</option></select></label>
  <label><input type="checkbox" checked={settings.quad} onchange={(e)=>set('quad',(e.currentTarget as HTMLInputElement).checked)}/> Quad (produce FBX: non importabile qui come GLB)</label>
  {#if settings.host_storage_ammessi.length}<p class="small">Storage approvati: {settings.host_storage_ammessi.join(', ')}</p>{/if}
 {/if}
</fieldset>
<style>fieldset{border:1px solid #8886;border-radius:8px;padding:8px 12px;margin:10px 0}label{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:7px 0}input[type=number]{width:110px}.link{background:none;border:none;text-decoration:underline;cursor:pointer;padding:0;color:inherit}.small{font-size:.85em;opacity:.8}</style>
