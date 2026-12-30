<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import { DEFAULT_BED, formatBed, parseBed, type BedDims } from '$lib/models/printBed';
  import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';
  import PrintBedPanel from '../fits/PrintBedPanel.svelte';

  // Only for frames printed in 3D: long posts and rails are divided for the printer.
  let { design }: { design: TerrariumDesign } = $props();
  let printed = $derived(!!design.command && [design.command.frame, ...design.command.modules.map((m) => m.frame)].some((f) => f?.material === 'printed'));
</script>

{#if printed && design.command}
  <PrintBedPanel
    value={{ fit: design.command.split !== false, bed: design.command.bed ? formatBed(design.command.bed as BedDims) : DEFAULT_BED }}
    userDefault={$printBedDefault}
    checkLabel="Dividi i pezzi più grandi della stampante"
    onHint="Montanti e traversi troppo lunghi si stampano a pezzi, uniti con spine."
    onChange={(pb) => design.patch({ split: pb.fit, bed: parseBed(pb.bed) ?? design.command?.bed })}
    onSaveDefault={savePrintBedDefault}
  />
{/if}
