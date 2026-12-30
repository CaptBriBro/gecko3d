<script lang="ts" module>
  export type TrackIconName =
    | 'coaster'
    | 'train'
    | 'waterslide'
    | 'car'
    | 'aquatic'
    | 'piece'
    | 'layout'
    | 'support'
    | 'vehicle'
    | 'simulate'
    | 'plus'
    | 'insert'
    | 'up'
    | 'down'
    | 'trash'
    | 'duplicate'
    | 'fit'
    | 'expand'
    | 'collapse'
    | 'closed'
    | 'open'
    | 'search';
</script>

<script lang="ts">
  let { name, size = 18, title = '' }: { name: TrackIconName; size?: number; title?: string } = $props();
</script>

<svg
  class="track-icon"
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
  {#if name === 'coaster'}
    <path d="M2 19c3 0 4-12 8-12 3.5 0 3 8 6 8 2.5 0 3-5 6-5" />
    <path d="M4 21v-3M10 21V9M16 21v-5M21 21v-9" opacity=".55" />
  {:else if name === 'train'}
    <rect x="5" y="4" width="14" height="11" rx="3" />
    <path d="M5 10h14M9 15l-2 3M15 15l2 3M3 21h18M6 18h12" />
    <circle cx="9" cy="12.5" r=".6" fill="currentColor" />
    <circle cx="15" cy="12.5" r=".6" fill="currentColor" />
  {:else if name === 'waterslide'}
    <path d="M3 4c6 0 3 7 9 7s3 7 9 7" />
    <path d="M3 8c4 0 2 7 8 7s3 5 6 5" opacity=".55" />
    <path d="M17 21c1.5 0 2-1 3-1s1.5 1 2 1" />
  {:else if name === 'aquatic'}
    <path d="M4 9l3-4h10l3 4" />
    <path d="M4 9v8h16V9" />
    <path d="M5 13c2 0 2 1.4 4 1.4s2-1.4 4-1.4 2 1.4 4 1.4 1.5-.7 2-1" opacity=".6" />
    <path d="M6 17v3M18 17v3" />
  {:else if name === 'car'}
    <path d="M4 15l1.6-4.2A2 2 0 0 1 7.5 9.5h9a2 2 0 0 1 1.9 1.3L20 15v3H4z" />
    <circle cx="7.5" cy="18" r="1.6" />
    <circle cx="16.5" cy="18" r="1.6" />
    <path d="M7 12.5h10" opacity=".55" />
  {:else if name === 'piece'}
    <path d="M4 16a8 8 0 0 1 8-8h8" />
    <path d="M8 16a4 4 0 0 1 4-4h8" />
    <path d="M4 16h4M20 8v4" />
  {:else if name === 'layout'}
    <rect x="3" y="6" width="18" height="12" rx="6" />
    <rect x="7" y="9.5" width="10" height="5" rx="2.5" opacity=".55" />
  {:else if name === 'support'}
    <path d="M7 4h10M9 4v16M15 4v16M6 20h12M9 9h6M9 14h6" />
    <path d="M9 9l6 5M15 9l-6 5" opacity=".5" />
  {:else if name === 'vehicle'}
    <rect x="2" y="9" width="8" height="7" rx="2" />
    <rect x="12" y="10" width="7" height="6" rx="1.5" />
    <path d="M10 13h2M19 13h2" />
    <circle cx="5" cy="18" r="1.3" />
    <circle cx="15.5" cy="18" r="1.3" />
  {:else if name === 'simulate'}
    <path d="M3 17c3-7 6-10 9-6s6 1 9-5" />
    <rect x="7" y="9" width="6" height="4" rx="1.2" transform="rotate(-30 10 11)" />
    <path d="M14 20l2-2 2 2" opacity=".55" />
  {:else if name === 'plus'}
    <path d="M12 5v14M5 12h14" />
  {:else if name === 'insert'}
    <path d="M4 12h6M14 12h6M12 6v12" />
    <path d="M9 9l3-3 3 3" />
  {:else if name === 'up'}
    <path d="M12 19V5M6 11l6-6 6 6" />
  {:else if name === 'down'}
    <path d="M12 5v14M6 13l6 6 6-6" />
  {:else if name === 'trash'}
    <path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />
  {:else if name === 'duplicate'}
    <rect x="8" y="8" width="12" height="12" rx="2" />
    <path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
  {:else if name === 'fit'}
    <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
  {:else if name === 'expand'}
    <path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7" />
  {:else if name === 'collapse'}
    <path d="M20 10h-6V4M4 14h6v6M14 10l7-7M10 14l-7 7" />
  {:else if name === 'closed'}
    <circle cx="12" cy="12" r="8" />
    <path d="M8.5 12.5l2.5 2.5 4.5-5" />
  {:else if name === 'open'}
    <path d="M20 12a8 8 0 1 1-3-6.2" />
    <path d="M20 4v4h-4" />
  {:else if name === 'search'}
    <circle cx="11" cy="11" r="6" />
    <path d="M20 20l-4.5-4.5" />
  {/if}
</svg>

<style>
  .track-icon {
    flex-shrink: 0;
    display: inline-block;
    vertical-align: middle;
  }
</style>
