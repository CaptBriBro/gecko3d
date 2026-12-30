<script lang="ts">
  import { onMount } from 'svelte';
  import {
    menuSections,
    searchMenus,
    STUDIO_MENUS,
    type MenuEntry,
    type StudioActionId,
    type StudioToggleId,
    type StudioToolId
  } from '$lib/editor/studioMenu';
  import type { Project } from '$lib/models/project';

  let {
    project,
    status = '',
    busy = false,
    expertMode = false,
    activeTool,
    toggles,
    printCount = 0,
    onRename,
    onTool,
    onAction,
    onToggle,
    onToggleExpert
  }: {
    project: Project | null;
    status?: string;
    busy?: boolean;
    expertMode?: boolean;
    activeTool: StudioToolId;
    toggles: Record<StudioToggleId, boolean>;
    printCount?: number;
    onRename: (name: string) => void;
    onTool: (id: StudioToolId) => void;
    onAction: (id: StudioActionId) => void;
    onToggle: (id: StudioToggleId) => void;
    onToggleExpert: () => void;
  } = $props();

  /** a wide menu near the right edge moves left, to stay in the window */
  function intoView(el: HTMLElement) {
    const over = el.getBoundingClientRect().right - (window.innerWidth - 8);
    if (over > 0) el.style.left = `${-Math.min(over, el.parentElement!.getBoundingClientRect().left - 8)}px`;
  }

  let query = $state('');
  let hits = $derived(searchMenus(query));
  let at = $state(0);
  let searchEl = $state<HTMLInputElement>();
  $effect(() => { query; at = 0; });
  function pick(it: MenuEntry) {
    query = '';
    searchEl?.blur();
    if (it.kind === 'tool') pickTool(it.id);
    else if (it.kind === 'action') { if (!isActionDisabled(it.id)) pickAction(it.id); }
    else pickToggle(it.id);
  }
  function searchKeys(e: KeyboardEvent) {
    if (e.key === 'ArrowDown') at = Math.min(at + 1, hits.length - 1);
    else if (e.key === 'ArrowUp') at = Math.max(at - 1, 0);
    else if (e.key === 'Enter' && hits[at]) pick(hits[at].item);
    else if (e.key === 'Escape') { query = ''; searchEl?.blur(); }
    else return;
    e.preventDefault();
    e.stopPropagation();
  }

  let openMenu = $state<string | null>(null);
  let barEl: HTMLElement | undefined;

  function closeMenu() {
    openMenu = null;
  }

  function handleTrigger(menuId: string) {
    openMenu = openMenu === menuId ? null : menuId;
  }

  function handleHover(menuId: string) {
    if (openMenu && openMenu !== menuId) openMenu = menuId;
  }

  function pickTool(id: StudioToolId) {
    closeMenu();
    onTool(id);
  }

  function pickAction(id: StudioActionId) {
    closeMenu();
    onAction(id);
  }

  function pickToggle(id: StudioToggleId) {
    closeMenu();
    onToggle(id);
  }

  function isActionDisabled(id: StudioActionId): boolean {
    if (!project) return true;
    if (id === 'save' || id === 'generate-enclosure') return busy;
    if (id === 'export-stl' || id === 'export-step') return busy || printCount === 0;
    return false;
  }

  onMount(() => {
    const onPointerDown = (e: PointerEvent) => {
      if (barEl && !barEl.contains(e.target as Node)) { closeMenu(); query = ''; }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        if (project && !busy) onAction('save');
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        closeMenu();
        searchEl?.focus();
        return;
      }
      if (e.key === 'Escape') {
        if (openMenu) {
          closeMenu();
        } else if (toggles['face-mode']) {
          onToggle('face-mode');
        }
      }
    };
    window.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('keydown', onKeyDown);
    };
  });
</script>

{#snippet entry(item: MenuEntry, hint: string)}
  <button
    type="button"
    role={item.kind === 'toggle' ? 'menuitemcheckbox' : 'menuitem'}
    aria-checked={item.kind === 'toggle' ? toggles[item.id] : undefined}
    class="menu-item"
    class:active={item.kind === 'tool' ? activeTool === item.id : item.kind === 'toggle' && toggles[item.id]}
    disabled={item.kind === 'tool' ? !project : item.kind === 'action' && isActionDisabled(item.id)}
    onclick={() => pick(item)}
  >
    <span class="menu-item-check">{item.kind === 'toggle' && toggles[item.id] ? '✓' : item.kind === 'tool' && activeTool === item.id ? '●' : ''}</span>
    <span class="menu-item-text">
      <strong>{item.label}</strong>
      {#if hint}<small>{hint}</small>{/if}
    </span>
    {#if item.shortcut}<kbd>{item.shortcut}</kbd>{/if}
  </button>
{/snippet}

<header class="studio-header" bind:this={barEl}>
  <div class="studio-header-top">
    <div class="brand">
      <div class="mark">F</div>
      <div><b>forma<span>maker</span></b><small>EDITOR 3D · V2.23</small></div>
    </div>

    {#if project}
      <input
        class="project-name"
        aria-label="Nome progetto"
        disabled={busy}
        value={project.name}
        onchange={(e) => onRename(e.currentTarget.value)}
      />
      <div class="header-metrics" aria-label="Riepilogo progetto">
        <span><b>{project.cad_objects.length}</b> solidi</span>
        <span><b>{project.instances.length}</b> comp</span>
        <span><b>{project.nets.length}</b> reti</span>
      </div>
    {/if}

    <div class="header-actions">
      <span class="status">{status}</span>
      <button
        type="button"
        class="expert-toggle"
        class:active={expertMode}
        aria-pressed={expertMode}
        onclick={onToggleExpert}
        title="Mostra o nascondi strumenti avanzati nei menù"
      >
        {expertMode ? 'Esperto: ON' : 'Modalità Esperto'}
      </button>
      <button
        type="button"
        disabled={!project || busy}
        onclick={() => onTool('projects')}
        title="Apri, crea o gestisci backup"
      >
        Progetti
      </button>
      <button
        type="button"
        class="primary"
        disabled={!project || busy}
        onclick={() => onAction('save')}
        title="Salva progetto (Ctrl+S)"
      >
        Salva
      </button>
    </div>
  </div>

  <nav class="menu-bar" aria-label="Menu principale Editor 3D">
    {#each STUDIO_MENUS as menu (menu.id)}
      <div class="menu-group">
        <button
          type="button"
          class="menu-trigger"
          class:open={openMenu === menu.id}
          aria-expanded={openMenu === menu.id}
          aria-haspopup="menu"
          disabled={!project && menu.id !== 'view'}
          onclick={() => handleTrigger(menu.id)}
          onpointerenter={() => handleHover(menu.id)}
        >
          {menu.label}
        </button>

        {#if openMenu === menu.id}
          <div class="menu-dropdown" role="menu" aria-label={menu.label} {@attach intoView}>
            {#each menuSections(menu, expertMode) as section (section.label)}
              <div class="menu-col" role="group" aria-label={section.label || menu.label}>
                {#if section.label}<div class="menu-heading" role="presentation">{section.label}</div>{/if}
                {#each section.items as item (item.id)}{@render entry(item, item.hint ?? '')}{/each}
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {/each}
    <div class="menu-search">
      <input type="search" bind:this={searchEl} bind:value={query} disabled={!project} placeholder="Cerca… (Ctrl+K)" aria-label="Cerca uno strumento" onfocus={closeMenu} onkeydown={searchKeys} />
      {#if query.trim()}
        <div class="menu-dropdown menu-results" role="menu" aria-label="Risultati">
          <div class="menu-col">
            {#each hits as h, i (h.item.kind + h.item.id)}<div class:at={i === at}>{@render entry(h.item, `${h.menu}${h.item.hint ? ` · ${h.item.hint}` : ''}`)}</div>
            {:else}<p class="menu-none">Niente con questo nome. Prova una parola sola, per esempio «albero» o «vaschetta».</p>{/each}
          </div>
        </div>
      {/if}
    </div>
  </nav>
</header>
