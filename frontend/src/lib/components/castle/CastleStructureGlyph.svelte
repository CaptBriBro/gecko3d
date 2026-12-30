<script lang="ts">
  import { decorKind, structureGlyphKind } from '$lib/editor/castlePlan';

  // Front-view drawing of a castle structure / decor item, in the warm fairy-tale palette.
  let { id, group = '', size = 56 }: { id: string; group?: string; size?: number } = $props();

  let decor = $derived(decorKind(id, group));
  let kind = $derived(structureGlyphKind(id, group));
  const stone = '#dcc08c';
  const stoneDark = '#a98a58';
  const line = '#5b4327';
  const red = '#a8322d';
  const gold = '#e6b04f';
  const glow = '#ffcf73';
  const wood = '#9a6a3c';
  const water = '#5fb3c9';
</script>

<svg width={size} height={size * 0.75} viewBox="0 0 64 48" aria-hidden="true">
  {#if decor === 'roof'}
    <rect x="22" y="30" width="20" height="14" fill={stone} stroke={line} />
    <path d="M17 31L32 8l15 23z" fill={red} stroke="#5e1714" />
    <path d="M21 25h22M24 20h16M27 15h10" stroke="#7a201c" opacity=".7" />
    <path d="M32 8V2" stroke={gold} stroke-width="1.5" />
    <path d="M32 2h9l-3 2.5 3 2.5h-9" fill={red} stroke="#5e1714" stroke-width=".8" />
  {:else if decor === 'door'}
    <rect x="10" y="6" width="44" height="40" fill={stone} stroke={line} />
    <path d="M20 46V24a12 12 0 0 1 24 0v22z" fill={wood} stroke={line} />
    <path d="M32 13v33M20 32h24" stroke="#5c3a1c" />
    <circle cx="29" cy="34" r="1.2" fill={gold} /><circle cx="35" cy="34" r="1.2" fill={gold} />
  {:else if decor === 'light'}
    <circle cx="32" cy="27" r="16" fill={glow} opacity=".22" />
    <path d="M32 4v5M26 12h12l2 5v14l-2 4H26l-2-4V17z" fill="#3a2a18" stroke={gold} stroke-width="1.4" />
    <path d="M27 17h10v13H27z" fill={glow} opacity=".85" />
    <path d="M32 19c-2 3-2 6 0 8 2-2 2-5 0-8z" fill="#fff3c4" />
  {:else if decor === 'heraldry'}
    <path d="M14 4h36" stroke={gold} stroke-width="2" />
    <path d="M18 4v34l14 8 14-8V4z" fill={red} stroke="#5e1714" />
    <path d="M22 6v30l10 6 10-6V6" fill="none" stroke={gold} stroke-width="1" />
    <path d="M27 18c2-4 8-4 9 0 2 0 3 3 1 4l1 7-3-3-2 3-2-3-3 2 1-5c-2-1-2-4-2-5z" fill={gold} />
  {:else if decor === 'wood'}
    <rect x="4" y="22" width="56" height="5" fill={wood} stroke={line} />
    <path d="M8 22V10M20 22V10M32 22V10M44 22V10M56 22V10M6 12h52" stroke={wood} stroke-width="2.2" />
    <path d="M10 27l-2 17M54 27l2 17" stroke={wood} stroke-width="2.2" />
  {:else if decor === 'garden'}
    <path d="M6 30c4-10 10-12 14-8 2-8 10-10 14-2 4-5 12-3 12 4 6-1 10 3 10 6z" fill="#5d8a3a" stroke="#2f4a1d" />
    <path d="M8 44V30h48v14z" fill={stoneDark} stroke={line} />
    <path d="M24 30c0 6 4 6 4 14M36 30c0 5-3 8-3 14" stroke={water} stroke-width="2.4" />
    <circle cx="16" cy="24" r="2" fill="#c96ac9" /><circle cx="46" cy="22" r="2" fill="#e8a33a" />
  {:else if decor === 'habitat'}
    <path d="M6 30h18a10 10 0 0 0 10-10V8" fill="none" stroke="#cfe3ef" stroke-width="10" stroke-opacity=".35" />
    <path d="M6 30h18a10 10 0 0 0 10-10V8" fill="none" stroke="#e8f4fb" stroke-width="1.2" />
    <path d="M10 25v10M18 25v10M29 13h10M29 21h9" stroke={gold} stroke-width="2.4" />
    <circle cx="48" cy="34" r="10" fill="none" stroke={wood} stroke-width="2.4" />
    <path d="M48 24v20M38 34h20M41 27l14 14M55 27L41 41" stroke={wood} />
  {:else if kind === 'wall' || kind === 'corner' || kind === 'generic'}
    <path d="M4 44V16h6v-6h6v6h6v-6h6v6h8v-6h6v6h6v-6h6v6h6v28z" fill={stone} stroke={line} />
    <path d="M4 24h56M4 32h56M4 40h56M14 16v8M30 24v8M46 16v8M22 32v8M40 32v8" stroke={stoneDark} opacity=".8" />
  {:else if kind === 'low_wall'}
    <path d="M3 44V26h58v18z" fill={stoneDark} stroke={line} />
    <path d="M4 32h17v5H4zM23 32h20v5H23zM45 32h15v5H45zM4 39h11v4H4zM17 39h19v4H17zM38 39h22v4H38zM4 27h22v4H4zM28 27h14v4H28zM44 27h16v4H44z" fill={stone} />
    <path d="M4 26c0-8 11-8 11 0zM16 26c0-9 13-9 13 0zM30 26c0-7 10-7 10 0zM41 26c0-9 11-9 11 0zM53 26c0-7 8-7 8 0z" fill={stone} stroke={line} stroke-width=".8" />
  {:else if kind === 'arch_wall'}
    <path d="M4 44V8h56v36H46V28a14 14 0 0 0-28 0v16z" fill={stone} stroke={line} />
    <path d="M16.5 44V28a15.5 15.5 0 0 1 31 0v16" fill="none" stroke="#b0603f" stroke-width="4" stroke-dasharray="3 1" />
  {:else if kind === 'rock'}
    <path d="M4 44l5-11 3-9 6-3 2-8 26-1 3 9 6 4 2 10 4 9z" fill={stoneDark} stroke={line} />
    <path d="M12 24l12 3 8-4 10 4 12-2M9 33l14 2 10-3 12 4 12-3M24 27l-1 8M42 27l3 9M33 13l-1 10" stroke={line} fill="none" opacity=".7" />
  {:else if kind === 'tower_round'}
    <path d="M17 44V20h30v24z" fill={stone} stroke={line} />
    <path d="M14 20L32 3l18 17z" fill={red} stroke="#5e1714" />
    <path d="M17 28h30M17 36h30" stroke={stoneDark} />
    <path d="M30 26a2 2 0 0 1 4 0v6h-4z" fill={glow} stroke={line} stroke-width=".6" />
  {:else if kind === 'tower_square'}
    <path d="M18 44V14h4v-4h5v4h4v-4h5v4h4v-4h5v4h1v30z" fill={stone} stroke={line} />
    <path d="M18 22h28M18 30h28M18 38h28" stroke={stoneDark} />
    <rect x="30" y="24" width="4" height="8" rx="2" fill={glow} />
  {:else if kind === 'keep'}
    <path d="M10 44V14h5v-4h5v4h5v-4h5v4h4v-4h5v4h5v-4h5v4h5v30z" fill={stone} stroke={line} />
    <path d="M26 44V34a6 6 0 0 1 12 0v10z" fill={wood} stroke={line} />
    <rect x="16" y="20" width="4" height="7" rx="2" fill={glow} /><rect x="44" y="20" width="4" height="7" rx="2" fill={glow} />
    <path d="M27 18h10v8l-5 3-5-3z" fill={red} stroke={gold} stroke-width=".8" />
  {:else if kind === 'gate'}
    <path d="M4 44V12h5V8h5v4h4V8h5v4h18V8h5v4h4V8h5v4h5v32z" fill={stone} stroke={line} />
    <path d="M20 44V28a12 12 0 0 1 24 0v16z" fill="#2b1d12" stroke={line} />
    <path d="M24 22v22M28 18v26M32 17v27M36 18v26M40 22v22M20 30h24M20 37h24" stroke="#7a6a58" stroke-width=".9" />
  {:else if kind === 'drawbridge'}
    <path d="M8 44V8h48v36z" fill={stone} stroke={line} />
    <path d="M20 44V22a12 12 0 0 1 24 0v22z" fill="#2b1d12" />
    <path d="M14 44l18-6 18 6" fill="none" stroke={wood} stroke-width="3" />
    <path d="M20 22L12 40M44 22l8 18" stroke="#6b6b6b" stroke-dasharray="2 1.5" />
  {:else if kind === 'bridge'}
    <path d="M2 22h60v6H2z" fill={stone} stroke={line} />
    <path d="M8 28v16h6V36a8 8 0 0 1 16 0v8h4V36a8 8 0 0 1 16 0v8h6V28z" fill={stoneDark} stroke={line} />
    <path d="M2 44h60" stroke={water} stroke-width="3" />
  {:else if kind === 'moat' || kind === 'moat_corner'}
    <path d="M4 18h56v22H4z" fill={stoneDark} stroke={line} />
    <path d="M8 22h48v14H8z" fill={water} />
    <path d="M12 28c3-3 6 3 9 0s6 3 9 0 6 3 9 0 6 3 9 0" stroke="#d8f3fb" fill="none" />
    <path d="M44 25l6 4-6 4" stroke="#fff" fill="none" stroke-width="1.3" />
  {:else if kind === 'stairs'}
    <path d="M6 44V38h10v-8h10v-8h10v-8h10V6h12v38z" fill={stone} stroke={line} />
  {:else if kind === 'house'}
    <path d="M14 44V24h36v20z" fill={stone} stroke={line} />
    <path d="M10 25L32 8l22 17z" fill={red} stroke="#5e1714" />
    <path d="M28 44v-9h8v9z" fill={wood} />
  {/if}
</svg>
