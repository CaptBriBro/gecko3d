<script lang="ts">
  import { CUT_CSS, cutListCsv, HOW_TO_READ, isEnd, mm, shortName, variantTitle, viewScale, viewSvg, viewTitle, workshopHtml } from '$lib/editor/cutDrawing';
  import { workshop } from '$lib/editor/workshop.svelte';

  // Cut list on the left, dimensioned drawing of the chosen piece on the right.
  let rows = $derived(workshop.data?.cut_list ?? []);
  let row = $derived(rows[workshop.row]);
  let piece = $derived(row?.variants?.[workshop.variant]);
  let active = $state('');
  let faces = $derived(piece?.views.filter((v) => !isEnd(v)) ?? []);
  let ends = $derived(piece?.views.filter(isEnd) ?? []);
  let title = $derived(`Distinta · ${workshop.title}`);

  $effect(() => {
    void piece;
    active = '';
  });

  const inView = (el: HTMLElement) => el.scrollIntoView({ block: 'nearest' });
  const opened = (el: HTMLDialogElement) => el.showModal();

  function save(text: string, type: string, name: string) {
    const url = URL.createObjectURL(new Blob([text], { type }));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function print() {
    if (!workshop.data) return;
    const frame = document.createElement('iframe');
    frame.style.cssText = 'position:fixed;width:0;height:0;border:0';
    frame.srcdoc = workshopHtml(title, workshop.data);
    frame.onload = () => {
      frame.contentWindow!.onafterprint = () => frame.remove();
      frame.contentWindow!.focus();
      frame.contentWindow!.print();
    };
    document.body.append(frame);
  }
</script>

{#if workshop.open}
  <dialog class="ws" aria-label={title} {@attach opened} onclose={() => workshop.close()}>
    <header>
      <b>{title}</b>
      {#if workshop.data}
        <button type="button" class="mini" onclick={print}>Stampa tutti i disegni</button>
        <button type="button" class="mini" onclick={() => save(workshopHtml(title, workshop.data!), 'text/html;charset=utf-8', 'terrario-disegni.html')}>Scarica i disegni</button>
        <button type="button" class="mini" onclick={() => save(cutListCsv(rows, workshop.data!.hardware), 'text/csv;charset=utf-8', 'terrario-distinta.csv')}>Scarica CSV</button>
      {/if}
      <button type="button" class="mini ws-x" onclick={() => workshop.close()}>Chiudi</button>
    </header>

    {#if workshop.error}
      <p class="ws-msg" role="alert">Distinta non disponibile: {workshop.error}</p>
    {:else if !workshop.data || !row}
      <p class="ws-msg">{workshop.busy ? 'Preparo i disegni dei pezzi…' : 'Nessun pezzo da tagliare.'}</p>
    {:else}
      <div class="ws-body">
        <nav aria-label="Pezzi">
          {#each rows as r, i (i)}
            {#if r.stock_label !== rows[i - 1]?.stock_label}<h4>{r.stock_label}</h4>{/if}
            <button type="button" class:on={i === workshop.row} aria-current={i === workshop.row} onclick={() => workshop.pick(i)} {@attach (el) => { if (i === workshop.row) inView(el as HTMLElement); }}>
              <span>{r.count} × {r.name}</span><small>{mm(r.length)} × {mm(r.width)} × {mm(r.thickness)} · {r.material}</small>
            </button>
          {/each}
          {#if workshop.data.hardware.length}
            <h4>Da comprare</h4>
            <ul>{#each workshop.data.hardware as h (h.name)}<li>{h.count} × {h.name}</li>{/each}</ul>
          {/if}
        </nav>

        <main>
          <h3>{variantTitle(row, workshop.variant)} <small>{mm(row.length)} × {mm(row.width)} × {mm(row.thickness)} mm · {row.material}</small></h3>
          {#if (row.variants?.length ?? 0) > 1}
            <p class="ws-hint">Stessa misura di partenza, lavorazioni diverse: scegli quale.</p>
            <div class="ws-tabs" role="tablist" aria-label="Pezzi con lavorazioni diverse">
              {#each row.variants ?? [] as v, i (i)}
                <button type="button" role="tab" aria-selected={i === workshop.variant} class:on={i === workshop.variant} title={v.parts.map((p) => p.name).join('\n')} onclick={() => workshop.pick(workshop.row, i)}>{v.count} × {shortName(v.parts[0].name)}</button>
              {/each}
            </div>
          {/if}
          {#if piece}
            <p class="ws-parts">{piece.parts.map((p) => p.name).join('; ')} · capo A = {piece.ends[0]}, capo B = {piece.ends[1]}</p>
            {#if piece.mirror_of !== null}
              <p class="ws-mirror">È lo specchio di «{shortName(row.variants![piece.mirror_of].parts[0].name)}»: stesse misure, lato opposto. Non sono intercambiabili.</p>
            {/if}
            <div class="ws-sheet">
              {#each faces as v (v.face)}
                <figure><figcaption>{viewTitle(piece, v)}{#if viewScale(v).stretched}<i> · lunghezza accorciata nel disegno, valgono i numeri</i>{/if}</figcaption>{@html viewSvg(v, active)}</figure>
              {/each}
              {#if ends.length}
                <div class="ws-ends">{#each ends as v (v.face)}<figure><figcaption>{viewTitle(piece, v)}</figcaption>{@html viewSvg(v, active)}</figure>{/each}</div>
              {/if}
            </div>
            <p class="ws-hint">{HOW_TO_READ}</p>
            {#if piece.works.length}
              <table>
                <thead><tr><th></th><th>N.</th><th>Giunto o lavorazione</th><th>Misure</th><th>Dove</th><th>Ci va</th></tr></thead>
                <tbody>
                  {#each piece.works as k (k.letter)}
                    <tr class:on={k.letter === active} onmouseenter={() => (active = k.letter)} onmouseleave={() => (active = '')}>
                      <td><b class:out={k.add}>{k.letter}</b></td><td>{k.count}</td><td>{k.what}</td><td>{k.measure}</td><td>{'AB'.includes(k.face) ? 'Capo' : 'Faccia'} {k.face}: {k.place}</td><td>{k.mates.join(', ')}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            {:else}<p>Solo da tagliare a misura: nessun giunto né foro.</p>{/if}
          {/if}
        </main>
      </div>
    {/if}
  </dialog>
  {@html `<style>${CUT_CSS}</style>`}
{/if}

<style>
  .ws {
    width: min(1180px, 95vw);
    height: min(860px, 92vh);
    padding: 0;
    border: 1px solid #35503b;
    border-radius: 10px;
    background: #17201b;
    color: #e4eee6;
    overflow: hidden;
  }
  .ws[open] {
    display: flex;
    flex-direction: column;
  }
  .ws::backdrop {
    background: #0009;
  }
  header {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 9px 12px;
    border-bottom: 1px solid #35503b;
  }
  header b {
    margin-right: auto;
  }
  .ws-body {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 270px minmax(0, 1fr);
  }
  nav,
  main {
    overflow: auto;
    padding: 10px 12px;
  }
  nav {
    border-right: 1px solid #35503b;
    font-size: 12px;
  }
  nav h4 {
    margin: 10px 0 4px;
    color: #9fd8a8;
    font-size: 11px;
  }
  nav button {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    width: 100%;
    margin-bottom: 3px;
    padding: 5px 8px;
    text-align: left;
    background: #1b2820;
    border: 1px solid transparent;
  }
  nav ul {
    margin: 0;
    padding-left: 16px;
  }
  small {
    color: #a9bdae;
    font-weight: 400;
  }
  .on {
    border-color: #7fd18c;
    background: #26392c;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 15px;
  }
  .ws-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .ws-tabs button {
    font-size: 11px;
    padding: 4px 8px;
  }
  .ws-parts,
  .ws-hint {
    margin: 6px 0;
    font-size: 11px;
    color: #a9bdae;
  }
  .ws-mirror {
    margin: 6px 0;
    font-size: 12px;
    color: #f4d38d;
  }
  .ws-sheet {
    background: #fff;
    color: #222;
    border-radius: 6px;
    padding: 8px;
  }
  .ws-ends {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
  }
  figure {
    margin: 0 0 6px;
  }
  figcaption {
    font-size: 12px;
    font-weight: 600;
  }
  figcaption i {
    font-weight: 400;
    color: #666;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }
  th,
  td {
    text-align: left;
    vertical-align: top;
    padding: 4px 6px;
    border-bottom: 1px solid #2a382e;
  }
  td b {
    display: inline-block;
    min-width: 20px;
    text-align: center;
    border-radius: 4px;
    background: #9cc7e8;
    color: #111;
  }
  td b.out {
    background: #ffd08a;
  }
  .ws-msg {
    padding: 20px;
  }
  @media (max-width: 760px) {
    .ws-body {
      grid-template-columns: 1fr;
      grid-template-rows: 32% 1fr;
    }
  }
</style>
