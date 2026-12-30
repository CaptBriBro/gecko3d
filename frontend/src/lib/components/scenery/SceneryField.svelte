<script lang="ts">
  import type { SceneryCommand } from '$lib/models/scenery';
  import { readPath, showValue, type SceneryField } from '$lib/editor/sceneryFields';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // One control described by data: a slider, a choice or a tick.
  let { field, command, onWrite }: { field: SceneryField; command: SceneryCommand; onWrite: (path: string, value: unknown) => void } = $props();
  let value = $derived(readPath(command, field.path));
</script>

{#if field.type === 'slider'}
  <CastleSlider label={field.label} min={field.min} max={field.max} step={field.step} hint={field.hint ?? ''} value={Number(value)} display={showValue(field, Number(value))} onChange={(v) => onWrite(field.path, v)} />
{:else if field.type === 'pick'}
  <label class="pick">{field.label}
    <select value={String(value)} onchange={(e) => onWrite(field.path, typeof value === 'number' ? Number(e.currentTarget.value) : e.currentTarget.value)}>
      {#each field.options as o (o.id)}<option value={o.id}>{o.label}</option>{/each}
    </select>
    {#if field.hint}<small>{field.hint}</small>{/if}
  </label>
{:else}
  <label class="check"><input type="checkbox" checked={!!value} onchange={(e) => onWrite(field.path, e.currentTarget.checked)} /> <span>{field.label}{#if field.hint}<small>{field.hint}</small>{/if}</span></label>
{/if}

<style>
  .pick { display: flex; flex-direction: column; gap: 3px; margin: 5px 0; font-size: 11px; }
  .check { display: flex; flex-direction: row; align-items: flex-start; gap: 6px; margin: 6px 0; font-size: 11.5px; }
  small { display: block; font-size: 10px; color: var(--muted); }
</style>
