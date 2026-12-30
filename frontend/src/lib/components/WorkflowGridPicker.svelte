<script lang="ts">
 import {api} from '$lib/services/api';
 import type {OrganicAsset,OrganicPick} from '$lib/models/organic';
 import OrganicViewport from './OrganicViewport.svelte';
 let {projectId,asset,onPick,disabled=false}:{projectId:string;asset:OrganicAsset;onPick:(p:OrganicPick)=>void;disabled?:boolean}=$props();
 let blob=$state<Blob|null>(null),loading=$state(false),error=$state(''),stamp=$state('');
 const identity=()=>JSON.stringify([projectId,asset.id,asset.sha256,asset.mm_per_unit]);
 let compatible=$derived(asset.meshes===1&&asset.skins===0&&asset.animations===0);
 async function load(){if(disabled||loading||!compatible)return;if(blob&&stamp===identity()){blob=null;return}loading=true;error='';const start=identity();try{const b=await api.organicDownload(projectId,asset.id);const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await b.arrayBuffer())),n=>n.toString(16).padStart(2,'0')).join('');if(start!==identity())return;if(hash!==asset.sha256)throw Error('Modello cambiato: aggiorna la selezione');blob=b;stamp=start;}catch(e){if(start===identity())error=String(e)}finally{loading=false}}
 function pick(p:OrganicPick){if(disabled||stamp!==identity()||!compatible)return;onPick(p)}
</script>
<section aria-label="Selezione superficie da lavorare">
 <strong>Seleziona superficie della mesh radice</strong>
 <p>La selezione imposta centro locale (mm), normale e direzione X della proiezione. Forma, dimensioni e margini restano nella ricetta. Il backend deve trovare una parete con spazio libero dietro.</p>
 {#if compatible}<button type="button" disabled={disabled||loading} onclick={load}>{loading?'Caricamento…':blob&&stamp===identity()?'Chiudi modello':'Apri modello texturizzato'}</button>{:else}<small>Selezione limitata a una mesh statica, senza skin o animazioni. Isolare la parte nel workbench Organic.</small>{/if}
 {#if blob&&stamp===identity()&&!disabled}{#key stamp}<OrganicViewport {blob} onPick={pick}/>{/key}{/if}
 {#if error}<p role="alert">{error}</p>{/if}
 <small>Non applica la lavorazione né modifica il modello originale.</small>
</section>
<style>section{border:1px solid #71849866;padding:8px;margin:8px 0;border-radius:6px}p,small{font-size:.8rem}section :global(.organic-viewport){height:280px}</style>
