<script lang="ts">
  // Small isometric-ish drawing of a brick shape (catalogue id heuristics, or its plan outline).
  let {
    shape,
    outline = null,
    size = 56,
    color = '#d8b77f'
  }: {
    shape: string;
    outline?: [number, number][] | null;
    size?: number;
    color?: string;
  } = $props();

  type Kind = 'block' | 'half' | 'corner' | 'curved' | 'wedge' | 'merlon' | 'slit' | 'arch' | 'cap' | 'step' | 'column' | 'slab' | 'rubble' | 'small' | 'custom';

  function kindOf(id: string): Kind {
    const s = id.toLowerCase();
    if (s === 'custom') return 'custom';
    if (/merl|crenel|battle/.test(s)) return 'merlon';
    if (/slit|arrow|feritoi/.test(s)) return 'slit';
    if (/arch|window|vouss|arco/.test(s)) return 'arch';
    if (/wedge|key|cuneo|chiave/.test(s)) return 'wedge';
    if (/cap|coping|cornic|sill|top|corbel|string_course|lintel/.test(s)) return 'cap';
    if (/column|drum|pillar|colon/.test(s)) return 'column';
    if (/curv|round|arc|radial|tower/.test(s)) return 'curved';
    if (/corner|angol|quoin|bullnose|l_|_l\b/.test(s)) return 'corner';
    if (/step|stair|scal/.test(s)) return 'step';
    if (/column|pillar|colon/.test(s)) return 'column';
    if (/slab|floor|tile|paving|lastr|flag|plinth/.test(s)) return 'slab';
    if (/rubble|rough|field|pietram|sasso|cobble|ciottol/.test(s)) return 'rubble';
    if (/half|mezz|quarter/.test(s)) return 'half';
    if (/brick|matton|small/.test(s)) return 'small';
    return 'block';
  }

  let kind = $derived(kindOf(shape));
  const dark = '#5b4327';
  const shade = '#a9864f';

  // custom outline: top view fitted into the box, extruded downward by a few px
  let outlinePath = $derived.by(() => {
    if (!outline || outline.length < 3) return '';
    const xs = outline.map((p) => p[0]);
    const ys = outline.map((p) => p[1]);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const k = Math.min(44 / Math.max(maxX - minX, 1e-6), 24 / Math.max(maxY - minY, 1e-6));
    return outline.map((p, i) => `${i ? 'L' : 'M'}${(8 + (p[0] - minX) * k).toFixed(1)} ${(6 + (maxY - p[1]) * k * 0.8).toFixed(1)}`).join(' ') + 'Z';
  });
</script>

<svg width={size} height={size * 0.7} viewBox="0 0 60 42" aria-hidden="true">
  {#if outlinePath}
    <path d={outlinePath} transform="translate(0 10)" fill={shade} stroke={dark} stroke-width="1" />
    <path d={outlinePath} fill={color} stroke={dark} stroke-width="1" />
  {:else if kind === 'block' || kind === 'half' || kind === 'small'}
    {@const w = kind === 'half' ? 22 : kind === 'small' ? 30 : 40}
    {@const x = (60 - w - 8) / 2}
    <path d="M{x} 14 l8 -7 h{w} l-8 7z" fill="#e8cc97" stroke={dark} />
    <path d="M{x + w} 14 l8 -7 v{kind === 'small' ? 11 : 16} l-8 7z" fill={shade} stroke={dark} />
    <rect x={x} y="14" width={w} height={kind === 'small' ? 11 : 16} rx="1.5" fill={color} stroke={dark} />
    {#if kind === 'small'}<path d="M{x} 19.5h{w}" stroke={dark} opacity=".4" />{/if}
  {:else if kind === 'corner'}
    <path d="M8 12 l8 -6 h34 l-8 6z" fill="#e8cc97" stroke={dark} />
    <path d="M8 12h34v10H22v14H8z" fill={color} stroke={dark} />
    <path d="M42 12l8-6v10l-8 6z" fill={shade} stroke={dark} />
  {:else if kind === 'curved'}
    <path d="M6 14 Q30 2 54 14 L54 30 Q30 18 6 30z" fill={color} stroke={dark} />
    <path d="M6 14 Q30 2 54 14 L50 10 Q30 0 10 10z" fill="#e8cc97" stroke={dark} />
  {:else if kind === 'wedge'}
    <path d="M14 8h32l-6 26H20z" fill={color} stroke={dark} />
    <path d="M14 8l4-4h32l-4 4z" fill="#e8cc97" stroke={dark} />
  {:else if kind === 'merlon'}
    <path d="M8 34V14h10v8h10v-8h10v8h10v-8h4v20z" fill={color} stroke={dark} />
  {:else if kind === 'slit'}
    <rect x="12" y="6" width="36" height="30" rx="1.5" fill={color} stroke={dark} />
    <path d="M30 10v22M26 21h8" stroke="#2a1d10" stroke-width="2.6" stroke-linecap="round" />
  {:else if kind === 'arch'}
    <path d="M8 36V8h44v28H40V24a10 10 0 0 0-20 0v12z" fill={color} stroke={dark} />
  {:else if kind === 'cap'}
    <path d="M6 16h48l-4 8H10z" fill="#e8cc97" stroke={dark} />
    <rect x="10" y="24" width="40" height="10" fill={color} stroke={dark} />
  {:else if kind === 'step'}
    <path d="M8 34V24h14v-8h14V8h16v26z" fill={color} stroke={dark} />
  {:else if kind === 'column'}
    <ellipse cx="30" cy="9" rx="11" ry="4" fill="#e8cc97" stroke={dark} />
    <path d="M19 9v24a11 4 0 0 0 22 0V9" fill={color} stroke={dark} />
  {:else if kind === 'slab'}
    <path d="M6 24l12-10h36l-12 10z" fill="#e8cc97" stroke={dark} />
    <path d="M6 24h36v6H6zM42 24l12-10v6l-12 10z" fill={shade} stroke={dark} />
  {:else if kind === 'rubble'}
    <path d="M8 30l3-14 10-6 14 2 12-3 6 10-3 12-14 3-16-1z" fill={color} stroke={dark} />
    <path d="M21 10l3 9 11-7M24 19l-3 12M35 12l4 10 11 0" stroke={dark} opacity=".45" fill="none" />
  {:else}
    <rect x="8" y="10" width="44" height="22" rx="2" fill={color} stroke={dark} stroke-dasharray="3 2" />
    <path d="M24 26l4-8 4 6 3-4 5 6" stroke={dark} fill="none" />
  {/if}
</svg>
