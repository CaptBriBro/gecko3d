<script lang="ts">
  import type { TerrariumPreset } from '$lib/models/terrarium';

  // Ready models; the drawing only shows how the pieces are stacked.
  let { presets, value = '', onPick }: { presets: TerrariumPreset[]; value?: string; onPick: (id: string) => void } = $props();

  function blocks(p: TerrariumPreset) {
    const out: { id: string; x: number; z: number; w: number; h: number; kind: string }[] = [];
    for (const m of p.modules) {
      const b = out.find((o) => o.id === m.on);
      const free = b ? b.w - m.width : 0;
      out.push({ id: m.id, x: (b?.x ?? 0) + (m.align_x === 'left' ? 0 : m.align_x === 'right' ? free : free / 2), z: b ? b.z + b.h : 0, w: m.width, h: m.height, kind: m.kind });
    }
    return { out, w: Math.max(...out.map((b) => b.x + b.w)), h: Math.max(...out.map((b) => b.z + b.h)) };
  }
  const COLOR: Record<string, string> = { drawers: '#b98a55', habitat: '#7fc7a0', electronics: '#6f9fc9', lid: '#8d99a3', legs: '#8a6a45' };
</script>

<div class="tpp" role="radiogroup" aria-label="Modello di partenza">
  {#each presets as p (p.id)}
    {@const b = blocks(p)}
    <button type="button" role="radio" aria-checked={p.id === value} class:active={p.id === value} onclick={() => onPick(p.id)}>
      <svg viewBox="-20 -20 {b.w + 40} {b.h + 40}" aria-hidden="true">
        {#each b.out as r (r.id)}<rect x={r.x} y={b.h - r.z - r.h} width={r.w} height={r.h} fill={COLOR[r.kind]} />{/each}
      </svg>
      <b>{p.label}</b><small>{p.hint}</small>
    </button>
  {/each}
</div>

<style>
  .tpp {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
    gap: 5px;
  }
  button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    text-align: center;
    font-size: 11.5px;
    padding: 7px;
  }
  .active {
    border-color: #7fd18c;
    background: #203526;
  }
  svg {
    width: 100%;
    height: 70px;
  }
  rect {
    stroke: #101611;
    stroke-width: 10;
  }
  small {
    font-size: 9.5px;
    color: var(--muted);
  }
</style>
