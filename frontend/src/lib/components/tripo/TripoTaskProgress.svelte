<script lang="ts">
 import {api} from '$lib/services/api';
 import type {TripoTask} from '$lib/models/tripo';
 import {taskLabel,isFinished} from '$lib/editor/tripoViews';
 let {taskId,onDone}:{taskId:string;onDone?:(t:TripoTask)=>void}=$props();
 let task=$state<TripoTask|null>(null),error=$state('');
 $effect(()=>{const id=taskId;let alive=true,timer:ReturnType<typeof setTimeout>|undefined;
  async function tick(){try{const t=await api.tripoTask(id);if(!alive)return;task=t;error='';if(isFinished(t)){onDone?.(t);return}}catch(e){if(!alive)return;error=String(e)}timer=setTimeout(tick,4000)}
  void tick();return()=>{alive=false;if(timer)clearTimeout(timer)}});
</script>
<div class="progress">
 <span>{task?taskLabel(task):'Controllo stato…'}</span>
 {#if task?.avanzamento!=null&&task.in_attesa}<progress max="100" value={task.avanzamento}></progress>{/if}
 {#if error}<small role="alert">{error} (nuovo tentativo tra pochi secondi)</small>{/if}
</div>
<style>.progress{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:6px 0}progress{flex:1;min-width:120px}</style>
