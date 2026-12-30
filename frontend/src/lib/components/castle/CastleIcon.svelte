<script lang="ts" module>
  export type CastleIconName =
    | 'quick'
    | 'brick'
    | 'structure'
    | 'castle'
    | 'dice'
    | 'rotate-left'
    | 'rotate-right'
    | 'gate'
    | 'keep'
    | 'moat'
    | 'tower'
    | 'wall'
    | 'pencil'
    | 'lantern'
    | 'banner'
    | 'tube'
    | 'water'
    | 'cable'
    | 'chip'
    | 'stairs'
    | 'home'
    | 'magic'
    | 'eye'
    | 'eye-off'
    | 'shuffle'
    | 'close-ring';
</script>

<script lang="ts">
  // Castle-specific line icons (generic ones come from TrackIcon).
  let { name, size = 18, title = '' }: { name: CastleIconName; size?: number; title?: string } = $props();
</script>

<svg
  class="castle-icon"
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.7"
  stroke-linecap="round"
  stroke-linejoin="round"
  role={title ? 'img' : undefined}
  aria-hidden={title ? undefined : 'true'}
  aria-label={title || undefined}
>
  {#if name === 'quick'}
    <path d="M4 20V9h3v2h2V9h3v2h2V9h3v11z" />
    <path d="M13 3l-3 5h4l-3 5" stroke-width="1.5" />
  {:else if name === 'brick'}
    <rect x="3" y="6" width="18" height="12" rx="1.5" />
    <path d="M3 12h18M9 6v6M15 12v6" />
  {:else if name === 'structure'}
    <path d="M3 21V8h3v2h2V8h2v13M14 21V5h2v2h2V5h3v16" />
    <path d="M3 21h18M17 12v2" />
  {:else if name === 'castle'}
    <path d="M2 21V10h3v2h2v-2h2v11M15 21V10h2v2h2v-2h3v11M9 21V6h2v2h2V6h2v15" />
    <path d="M2 21h20M11 21v-4a1 1 0 0 1 2 0v4" />
    <path d="M12 6V2.5l3 1-3 1" />
  {:else if name === 'dice'}
    <rect x="4" y="4" width="16" height="16" rx="3.5" />
    <circle cx="8.5" cy="8.5" r="1.1" fill="currentColor" />
    <circle cx="15.5" cy="15.5" r="1.1" fill="currentColor" />
    <circle cx="12" cy="12" r="1.1" fill="currentColor" />
    <circle cx="15.5" cy="8.5" r="1.1" fill="currentColor" />
    <circle cx="8.5" cy="15.5" r="1.1" fill="currentColor" />
  {:else if name === 'rotate-left'}
    <path d="M4 12a8 8 0 1 0 2.5-5.8" />
    <path d="M4 4v4h4" />
  {:else if name === 'rotate-right'}
    <path d="M20 12a8 8 0 1 1-2.5-5.8" />
    <path d="M20 4v4h-4" />
  {:else if name === 'gate'}
    <path d="M4 21V7h16v14" />
    <path d="M8 21v-6a4 4 0 0 1 8 0v6" />
    <path d="M10 13v8M14 13v8M8 17h8" opacity=".6" />
  {:else if name === 'keep'}
    <path d="M6 21V7h2V5h2v2h4V5h2v2h2v14z" />
    <path d="M10 21v-3a2 2 0 0 1 4 0v3M10 11h1M13 11h1" />
  {:else if name === 'moat'}
    <rect x="7" y="7" width="10" height="10" rx="1" />
    <rect x="3" y="3" width="18" height="18" rx="4" opacity=".55" />
    <path d="M5 12c1 -1 2 1 3 0M16 12c1-1 2 1 3 0" />
  {:else if name === 'tower'}
    <path d="M7 21V9h10v12M6 9V5h2v2h2V5h4v2h2V5h2v4" />
    <path d="M11 21v-3a1 1 0 0 1 2 0v3M11 13h2" />
  {:else if name === 'wall'}
    <path d="M2 19V9h3v2h3V9h3v2h3V9h3v2h3V9h2v10z" />
    <path d="M2 15h20M8 15v4M14 11v4M18 15v4" opacity=".6" />
  {:else if name === 'pencil'}
    <path d="M4 20l1-4L16 5l3 3L8 19z" />
    <path d="M14 7l3 3" />
  {:else if name === 'lantern'}
    <path d="M12 2v2M9 6h6l1 3v8l-1 2H9l-1-2V9z" />
    <path d="M12 11c-1 1-1 3 0 4 1-1 1-3 0-4z" fill="currentColor" opacity=".7" />
  {:else if name === 'banner'}
    <path d="M6 3h12M8 3v14l4-3 4 3V3" />
    <path d="M12 7l1 2-1 2-1-2z" fill="currentColor" opacity=".7" />
  {:else if name === 'tube'}
    <path d="M3 9h7a5 5 0 0 1 5 5v7" />
    <path d="M3 15h5a1 1 0 0 1 1 1v5" />
    <path d="M5 9v6M12 17h6" opacity=".55" />
  {:else if name === 'water'}
    <path d="M12 3c3 4 6 7.5 6 11a6 6 0 0 1-12 0c0-3.5 3-7 6-11z" />
    <path d="M9 15a3 3 0 0 0 3 3" opacity=".6" />
  {:else if name === 'cable'}
    <path d="M4 6c6 0 4 12 10 12h6" />
    <path d="M18 15v6M21 15v6M3 4v4" />
  {:else if name === 'chip'}
    <rect x="6" y="6" width="12" height="12" rx="1.5" />
    <path d="M9 3v3M12 3v3M15 3v3M9 18v3M12 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3" />
  {:else if name === 'stairs'}
    <path d="M3 20h4v-4h4v-4h4V8h4V4h2" />
  {:else if name === 'home'}
    <path d="M4 11l8-7 8 7v9H4z" />
    <path d="M10 20v-5h4v5" />
  {:else if name === 'magic'}
    <path d="M4 20L16 8M14 6l1-3 1 3 3 1-3 1-1 3-1-3-3-1zM6 6l.5-1.5L7 6l1.5.5L7 7l-.5 1.5L6 7l-1.5-.5z" />
  {:else if name === 'eye'}
    <path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12z" />
    <circle cx="12" cy="12" r="2.5" />
  {:else if name === 'eye-off'}
    <path d="M2 12s3.5-6 10-6c2 0 3.7.6 5 1.4M22 12s-3.5 6-10 6c-2 0-3.7-.6-5-1.4M4 20L20 4" />
  {:else if name === 'shuffle'}
    <path d="M3 7h4l10 10h4M3 17h4l3-3M14 10l3-3h4M18 4l3 3-3 3M18 14l3 3-3 3" />
  {:else if name === 'close-ring'}
    <path d="M6 18L4 8l8-5 8 5-2 10z" />
    <circle cx="6" cy="18" r="1.6" fill="currentColor" />
  {/if}
</svg>

<style>
  .castle-icon {
    flex-shrink: 0;
    display: inline-block;
    vertical-align: middle;
  }
</style>
