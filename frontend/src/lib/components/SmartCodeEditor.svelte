<script lang="ts">
  import { tick } from 'svelte';
  import {
    applyCompletion,
    getCallSignatureHint,
    getCompletions,
    highlightPython,
    type CompletionItem,
    type SceneObjectRef
  } from '$lib/editor/pythonAutocomplete';

  let {
    value = '',
    objects = [],
    readonly = false,
    ariaLabel = 'Editor Python',
    onChange,
    onRun
  }: {
    value: string;
    objects?: SceneObjectRef[];
    readonly?: boolean;
    ariaLabel?: string;
    onChange?: (next: string) => void;
    onRun?: () => void;
  } = $props();

  let textareaEl: HTMLTextAreaElement | undefined = $state();
  let preEl: HTMLPreElement | undefined = $state();
  let cursor = $state(0);
  let menuOpen = $state(false);
  let selectedIdx = $state(0);
  let menuPos = $state({ top: 24, left: 12, maxHeight: 220 });
  let acState = $state<{ items: CompletionItem[]; replaceStart: number; replaceEnd: number }>({
    items: [],
    replaceStart: 0,
    replaceEnd: 0
  });

  const quickSnippets: { label: string; code: string }[] = [
    { label: '+ Blocco', code: 'cad.box(20, 20, 5, location=(0, 0, 2.5), name="Blocco")\n' },
    {
      label: '+ Parametrico',
      code: 'cad.parametric({"kind": "rectangle", "x": 0, "y": 0, "width": 30, "length": 20}, height=5, features=[], name="Corpo", location=(0, 0, 0))\n'
    },
    { label: '+ Foro', code: '{"kind": "hole", "x": 0, "y": 0, "diameter": 3.2, "through": True, "depth": 2},' },
    { label: '+ Tasca', code: '{"kind": "pocket", "x": 0, "y": 0, "width": 8, "length": 6, "depth": 1, "through": False},' },
    { label: '+ Aggiungi XYZ', code: '{"kind": "box_add", "x": 0, "y": 0, "z": 0, "width": 4, "length": 4, "height": 2},' },
    { label: '+ Raccordo', code: '{"kind": "fillet", "radius": 1, "edges": "vertical"},' },
    { label: '+ Sottrai', code: 'cad.subtract(target, cutter)\n' }
  ];

  let highlighted = $derived(highlightPython(value + (readonly ? '' : '\n')));
  let sigHint = $derived(!readonly ? getCallSignatureHint(value, cursor) : null);

  function syncScroll() {
    if (!textareaEl || !preEl) return;
    preEl.scrollTop = textareaEl.scrollTop;
    preEl.scrollLeft = textareaEl.scrollLeft;
  }

  function computeMenuPos(pos: number, itemsCount: number) {
    if (!textareaEl) return;
    const rect = textareaEl.getBoundingClientRect();
    const before = value.slice(0, pos);
    const lines = before.split('\n');
    const lineIdx = lines.length - 1;
    const colIdx = lines[lineIdx].length;
    const lineHeight = 18;
    const charWidth = 7.2;
    const caretTop = rect.top + lineIdx * lineHeight + 10 - textareaEl.scrollTop;
    const caretBottom = caretTop + lineHeight;
    const caretLeft = rect.left + colIdx * charWidth + 12 - textareaEl.scrollLeft;
    const spaceBelow = window.innerHeight - caretBottom - 10;
    const spaceAbove = caretTop - 10;
    const desiredH = Math.min(220, Math.max(90, itemsCount * 28 + 10));

    let top: number;
    let maxHeight: number;
    if (spaceBelow >= desiredH || spaceBelow >= spaceAbove) {
      maxHeight = Math.min(220, Math.max(96, spaceBelow));
      top = Math.min(caretBottom + 2, window.innerHeight - 100);
    } else {
      maxHeight = Math.min(220, Math.max(96, spaceAbove - 4));
      top = Math.max(8, caretTop - Math.min(desiredH, maxHeight) - 4);
    }
    const left = Math.max(8, Math.min(caretLeft, window.innerWidth - 360));
    menuPos = { top, left, maxHeight };
  }

  function refreshSuggestions(text: string, pos: number, forceOpen = false) {
    cursor = pos;
    if (readonly) {
      menuOpen = false;
      return;
    }
    const before = text.slice(0, pos);
    const triggered =
      forceOpen ||
      /\.[a-zA-Z0-9_]*$/.test(before) ||
      /"kind"\s*:\s*"[a-zA-Z_]*$/.test(before) ||
      /[a-zA-Z_][a-zA-Z0-9_]{1,}$/.test(before);
    if (!triggered) {
      menuOpen = false;
      return;
    }
    const res = getCompletions(text, pos, objects);
    acState = res;
    selectedIdx = 0;
    menuOpen = res.items.length > 0;
    if (menuOpen) computeMenuPos(pos, res.items.length);
  }

  async function acceptItem(item: CompletionItem) {
    const res = applyCompletion(value, cursor, item, acState.replaceStart, acState.replaceEnd);
    onChange?.(res.code);
    menuOpen = false;
    cursor = res.cursor;
    await tick();
    if (textareaEl) {
      textareaEl.focus();
      textareaEl.setSelectionRange(res.cursor, res.cursor);
      syncScroll();
    }
  }

  async function insertSnippet(snippet: string) {
    const start = textareaEl ? textareaEl.selectionStart : value.length;
    const end = textareaEl ? textareaEl.selectionEnd : value.length;
    const next = value.slice(0, start) + snippet + value.slice(end);
    const nextCursor = start + snippet.length;
    onChange?.(next);
    cursor = nextCursor;
    menuOpen = false;
    await tick();
    if (textareaEl) {
      textareaEl.focus();
      textareaEl.setSelectionRange(nextCursor, nextCursor);
      syncScroll();
    }
  }

  function handleInput(e: Event) {
    const el = e.currentTarget as HTMLTextAreaElement;
    onChange?.(el.value);
    refreshSuggestions(el.value, el.selectionStart ?? el.value.length, false);
    syncScroll();
  }

  function handleKeydown(e: KeyboardEvent) {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault();
      menuOpen = false;
      onRun?.();
      return;
    }
    if (e.ctrlKey && (e.key === ' ' || e.code === 'Space')) {
      e.preventDefault();
      const pos = textareaEl?.selectionStart ?? value.length;
      refreshSuggestions(value, pos, true);
      return;
    }
    if (menuOpen && acState.items.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        selectedIdx = (selectedIdx + 1) % acState.items.length;
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        selectedIdx = (selectedIdx - 1 + acState.items.length) % acState.items.length;
        return;
      }
      if (e.key === 'Tab' || e.key === 'Enter') {
        e.preventDefault();
        void acceptItem(acState.items[selectedIdx]);
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        menuOpen = false;
        return;
      }
    }
    if (e.key === 'Tab' && textareaEl) {
      e.preventDefault();
      const start = textareaEl.selectionStart;
      const end = textareaEl.selectionEnd;
      const next = value.slice(0, start) + '    ' + value.slice(end);
      onChange?.(next);
      cursor = start + 4;
      void tick().then(() => {
        if (textareaEl) {
          textareaEl.setSelectionRange(start + 4, start + 4);
          syncScroll();
        }
      });
      return;
    }
    if (e.key === 'Enter' && textareaEl) {
      e.preventDefault();
      const start = textareaEl.selectionStart;
      const end = textareaEl.selectionEnd;
      const lineStart = value.lastIndexOf('\n', start - 1) + 1;
      const line = value.slice(lineStart, start);
      const indent = line.match(/^[ \t]*/)?.[0] ?? '';
      const extra = line.trimEnd().endsWith(':') ? '    ' : '';
      const insertion = '\n' + indent + extra;
      const next = value.slice(0, start) + insertion + value.slice(end);
      const nextPos = start + insertion.length;
      onChange?.(next);
      cursor = nextPos;
      void tick().then(() => {
        if (textareaEl) {
          textareaEl.setSelectionRange(nextPos, nextPos);
          syncScroll();
        }
      });
    }
  }

  function handleCaretMove(e: Event) {
    const el = e.currentTarget as HTMLTextAreaElement;
    cursor = el.selectionStart ?? 0;
  }
</script>

<div class="smart-editor" class:readonly>
  {#if !readonly}
    <div class="code-snippets">
      {#each quickSnippets as s (s.label)}
        <button type="button" class="mini" onclick={() => void insertSnippet(s.code)}>
          {s.label}
        </button>
      {/each}
      <span class="code-hint">Ctrl+Spazio suggerimenti · Tab/Invio accetta · Cmd+Invio esegui</span>
    </div>
  {/if}

  {#if sigHint}
    <div class="code-sig-bar" role="status">
      <span class="sig-name">{sigHint.name}(</span>{#each sigHint.params as p, i}<span class:sig-active={i === sigHint.activeParam}>{p}</span>{#if i < sigHint.params.length - 1}, {/if}{/each}<span class="sig-name">)</span>
      <span class="sig-doc">{sigHint.doc}</span>
    </div>
  {/if}

  <div class="code-stage">
    {#if readonly}
      <pre class="code-highlight readonly">{@html highlighted}</pre>
    {:else}
      <pre class="code-highlight" bind:this={preEl} aria-hidden="true">{@html highlighted}</pre>
      <textarea
        bind:this={textareaEl}
        class="code-input"
        aria-label={ariaLabel}
        spellcheck="false"
        autocapitalize="off"
        autocomplete="off"
        value={value}
        oninput={handleInput}
        onkeydown={handleKeydown}
        onscroll={syncScroll}
        onclick={handleCaretMove}
        onkeyup={handleCaretMove}
        onblur={() => setTimeout(() => (menuOpen = false), 140)}
      ></textarea>
      {#if menuOpen && acState.items.length > 0}
        <ul
          class="code-ac-popup"
          role="listbox"
          style={`top:${menuPos.top}px;left:${menuPos.left}px;max-height:${menuPos.maxHeight}px`}
        >
          {#each acState.items as item, i (item.kind + ':' + item.label + ':' + i)}
            <li role="option" aria-selected={i === selectedIdx}>
              <button
                type="button"
                class="code-ac-item"
                class:selected={i === selectedIdx}
                onmousedown={(e) => {
                  e.preventDefault();
                  void acceptItem(item);
                }}
              >
                <span class={`ac-badge ac-${item.kind}`}>{item.kind}</span>
                <span class="ac-main">
                  <strong>{item.label}</strong>
                  <small>{item.detail}</small>
                </span>
                <span class="ac-doc">{item.doc}</span>
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
  </div>
</div>
