<script lang="ts">
  import { paintDisplay } from './firmwareLayer';
  import type { DeviceDisplay } from '$lib/models/firmware';
  let { display }: { display: DeviceDisplay } = $props();
  let canvas: HTMLCanvasElement | undefined = $state();
  $effect(() => { if (canvas) paintDisplay(canvas, display); });
</script>

<canvas bind:this={canvas} width={display.width} height={display.height} aria-label="Quello che mostra il display"></canvas>

<style>
  canvas{width:100%;max-width:256px;image-rendering:pixelated;border:4px solid #0c1118;border-radius:4px;display:block;margin:6px 0}
</style>
