<script lang="ts">
  import { tick } from 'svelte';
  import { highlightCpp } from '$lib/editor/firmwarePlan';
  import type { Diagnostic } from '$lib/models/firmware';

  let { value, marks, readonly = false, onChange, onRun, goto = null }: {
    value: string;
    marks: Map<number, Diagnostic>;
    readonly?: boolean;
    onChange: (next: string) => void;
    onRun?: () => void;
    /** line to show, with a counter so that the same line can be asked twice */
    goto?: { line: number; nonce: number } | null;
  } = $props();

  let area: HTMLTextAreaElement | undefined = $state();
  let paint: HTMLPreElement | undefined = $state();
  let gutter: HTMLDivElement | undefined = $state();
  let html = $derived(highlightCpp(value + '\n'));
  let lines = $derived(value.split('\n').length);
  const LINE = 18;

  function scroll() {
    if (!area) return;
    if (paint) { paint.scrollTop = area.scrollTop; paint.scrollLeft = area.scrollLeft; }
    if (gutter) gutter.scrollTop = area.scrollTop;
  }
  $effect(() => {
    const g = goto;
    if (!g || !area) return;
    const at = area.value.split('\n').slice(0, g.line - 1).join('\n').length + (g.line > 1 ? 1 : 0);
    area.focus();
    area.setSelectionRange(at, at);
    area.scrollTop = Math.max(0, (g.line - 5) * LINE);
    scroll();
  });
  async function replace(from: number, to: number, insert: string, caret = from + insert.length) {
    onChange(value.slice(0, from) + insert + value.slice(to));
    await tick();
    area?.setSelectionRange(caret, caret);
    scroll();
  }
  function key(e: KeyboardEvent) {
    if (!area || readonly) return;
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') { e.preventDefault(); onRun?.(); return; }
    const a = area.selectionStart, b = area.selectionEnd;
    if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); void replace(a, b, '  '); }
    else if (e.key === 'Enter') {
      e.preventDefault();
      const line = value.slice(value.lastIndexOf('\n', a - 1) + 1, a);
      const pad = (line.match(/^[ \t]*/)?.[0] ?? '') + (/[{(]\s*$/.test(line) ? '  ' : '');
      void replace(a, b, '\n' + pad);
    } else if (e.key === '}' && a === b) {
      const start = value.lastIndexOf('\n', a - 1) + 1;
      if (/^ {2,}$/.test(value.slice(start, a))) { e.preventDefault(); void replace(a - 2, b, '}'); }
    }
  }
</script>

<div class="cpp">
  <div class="gutter" bind:this={gutter} aria-hidden="true">
    {#each { length: lines } as _, i (i)}
      {@const m = marks.get(i + 1)}
      <div class={m?.severity ?? ''} title={m?.message ?? ''}>{i + 1}</div>
    {/each}
    <div class="end"></div>
  </div>
  <div class="stage">
    <pre bind:this={paint} aria-hidden="true">{@html html}</pre>
    <textarea bind:this={area} {value} {readonly} aria-label="Programma dell'ESP32" spellcheck="false" autocapitalize="off" autocomplete="off" wrap="off"
      oninput={(e) => { onChange(e.currentTarget.value); scroll(); }} onkeydown={key} onscroll={scroll}></textarea>
  </div>
</div>

<style>
  .cpp{display:grid;grid-template-columns:auto minmax(0,1fr);height:min(52vh,460px);min-height:240px;resize:vertical;overflow:hidden;border:1px solid #3c4a5a;border-radius:6px;background:#141c25}
  .gutter{overflow:hidden;text-align:right;padding:8px 0;background:#19232e;color:#63778c;user-select:none;font:12px/18px ui-monospace,Menlo,Consolas,monospace}
  .gutter div{padding:0 8px 0 10px;height:18px}
  .gutter .end{height:60px}
  .gutter .error{background:#8c3b3b;color:#fff;border:0;border-radius:0;font-size:12px;line-height:18px;white-space:nowrap}
  .gutter .warning{background:#775a26;color:#fff;border:0;font-size:12px;line-height:18px;white-space:nowrap}
  .stage{position:relative;min-width:0}
  pre,textarea{position:absolute;inset:0;margin:0;padding:8px 10px;border:0;font:12px/18px ui-monospace,Menlo,Consolas,monospace;tab-size:2;white-space:pre;overflow:auto;letter-spacing:0}
  pre{color:#d5e0ea;pointer-events:none;overflow:hidden}
  textarea{width:100%;height:100%;resize:none;background:transparent;color:transparent;caret-color:#fff;outline:none;border-radius:0}
  textarea::selection{background:#3f6f9d88}
  pre :global(i){font-style:normal}
  pre :global(.c){color:#7d92a5}
  pre :global(.s){color:#e6b980}
  pre :global(.p){color:#c79be0}
  pre :global(.n){color:#e8a07a}
  pre :global(.k){color:#82b1ff}
  pre :global(.t){color:#6fd0c0}
  pre :global(.a){color:#8fd48b}
</style>
