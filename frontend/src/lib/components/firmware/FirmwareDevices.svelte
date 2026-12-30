<script lang="ts">
  import DeviceCard from './DeviceCard.svelte';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { linkSuggestions, patchDevice, poseOnObject, projectDevices } from '$lib/editor/firmwarePlan';
  import { removeElectronicInstance } from '$lib/editor/studioMenu';
  import type { FirmwareCheck } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, check, onUpdate, onAdd }: {
    project: Project;
    check: FirmwareCheck | null;
    onUpdate: (p: Project) => void;
    onAdd: () => void;
  } = $props();

  let devices = $derived(projectDevices(run.library, project));
  let links = $derived(linkSuggestions(project, devices));
  function linkAll() {
    let p = project;
    for (const l of links) {
      const o = p.cad_objects.find((x) => x.id === l.objectId);
      if (o) p = patchDevice(p, l.deviceId, { pose: poseOnObject(o) });
    }
    onUpdate(p);
  }
</script>

{#if links.length}
  <div class="suggest">
    <span>Nella scena ci sono pezzi adatti: {links.map((l) => `«${l.objectName}» per ${l.deviceLabel}`).join(', ')}.</span>
    <button type="button" class="primary" onclick={linkAll}>Collega</button>
  </div>
{/if}
<div class="list">
  {#each devices as d (d.id)}
    <DeviceCard device={d} {project} {onUpdate} problems={check?.devices.find((x) => x.instance_id === d.id)?.problems ?? []}
      onRemove={(id) => onUpdate(removeElectronicInstance(project, id))} />
  {/each}
  <button type="button" class="add" onclick={onAdd}>+ Aggiungi LED, sensori e motori</button>
</div>

<style>
  .list{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;align-items:start}
  .add{border-style:dashed;min-height:62px}
  .suggest{display:flex;gap:10px;align-items:center;background:#29463f;border:1px solid #45796b;border-radius:7px;padding:8px 10px;margin-bottom:10px;font-size:12px}
  .suggest span{flex:1}
</style>
