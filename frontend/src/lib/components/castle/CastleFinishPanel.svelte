<script lang="ts">
  import { ARCH_TRIM_META, COPING_META, ROOF_COVER_META, type CastleStructureCommand } from '$lib/models/castle';
  import type { StructureGlyphKind } from '$lib/editor/castlePlan';
  import CastleChoice from './CastleChoice.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Finishes of one structure (command.options): ring of the arches, broken top, roof cover, coping, arch width.
  let {
    command,
    kind,
    tower,
    onChange
  }: {
    command: CastleStructureCommand;
    kind: StructureGlyphKind;
    tower: boolean;
    onChange: (patch: Partial<CastleStructureCommand>) => void;
  } = $props();

  let o = $derived(command.options);
  const pick = <T extends string>(meta: Record<T, unknown>, v: unknown, d: T): T => (typeof v === 'string' && v in meta ? (v as T) : d);
  const set = (k: string, v: string | number) => onChange({ options: { ...command.options, [k]: v } });

  let roofed = $derived(tower && command.roof !== 'none' && command.roof !== 'flat');
  let breakable = $derived(['wall', 'corner', 'low_wall', 'arch_wall'].includes(kind) || ((kind === 'tower_round' || kind === 'tower_square') && !roofed));
  let ruin = $derived(typeof o.ruin === 'number' ? o.ruin : 0);
</script>

{#if kind === 'arch_wall'}
  <CastleSlider label="Larghezza dell’arco" value={typeof o.door_width === 'number' ? o.door_width : 0} min={0} max={Math.round(command.length * 0.75)} step={2} display={o.door_width ? `${o.door_width} mm` : 'automatica'} onChange={(v) => set('door_width', v)} />
  <CastleChoice label="Forma dell’arco" value={o.arch === 'pointed' ? 'pointed' : 'round'} options={{ round: { label: 'Tondo', hint: 'Arco a tutto sesto' }, pointed: { label: 'A punta', hint: 'Arco acuto, gotico' } }} onChange={(v: string) => set('arch', v)} />
{/if}
{#if kind !== 'low_wall' && kind !== 'wall' && kind !== 'corner'}
  <CastleChoice label="Contorno degli archi" value={pick(ARCH_TRIM_META, o.arch_trim, 'none')} options={ARCH_TRIM_META} onChange={(v: string) => set('arch_trim', v)} />
{/if}
{#if roofed}
  <CastleChoice label="Copertura del tetto" value={pick(ROOF_COVER_META, o.roof_cover, 'tiles')} options={ROOF_COVER_META} onChange={(v: string) => set('roof_cover', v)} />
{/if}
{#if kind === 'low_wall' && ruin <= 0}
  <CastleChoice label="Cima del muretto" value={pick(COPING_META, o.coping, 'stones')} options={COPING_META} onChange={(v: string) => set('coping', v)} />
{/if}
{#if breakable}
  <CastleSlider label="Cima rovinata" value={ruin} min={0} max={1} step={0.05} display={ruin ? `${Math.round(ruin * 100)}%` : 'intera'} hint="Rompe la cima come in un rudere; gli incastri con i pezzi vicini restano interi" onChange={(v) => set('ruin', v)} />
{/if}
