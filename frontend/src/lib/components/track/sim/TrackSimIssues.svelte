<script lang="ts">
  // Problems found by the run simulator; click one to jump there.
  import { SEVERITY_COLOR, SEVERITY_LABEL, SIM_KIND_LABEL, sortIssues, type SimIssue, type SimSeverity } from '$lib/editor/trackSim';

  let {
    issues,
    selected = null,
    onPick
  }: {
    issues: SimIssue[];
    selected?: SimIssue | null;
    onPick: (issue: SimIssue) => void;
  } = $props();

  let show = $state<Record<SimSeverity, boolean>>({ error: true, warning: true, info: false });
  let list = $derived(sortIssues(issues).filter((i) => show[i.severity]));
  let counts = $derived({
    error: issues.filter((i) => i.severity === 'error').length,
    warning: issues.filter((i) => i.severity === 'warning').length,
    info: issues.filter((i) => i.severity === 'info').length
  });
</script>

<div class="tsi">
  <div class="tsi-filters" role="group" aria-label="Filtra per gravità">
    {#each ['error', 'warning', 'info'] as const as sev (sev)}
      <button type="button" class="mini" class:on={show[sev]} style="--c:{SEVERITY_COLOR[sev]}" onclick={() => (show[sev] = !show[sev])}>
        <i></i>{SEVERITY_LABEL[sev]} {counts[sev]}
      </button>
    {/each}
  </div>
  {#if !list.length}
    <p class="tsi-empty">{issues.length ? 'Nessun elemento con i filtri scelti.' : 'Nessun problema rilevato.'}</p>
  {:else}
    <ul>
      {#each list.slice(0, 200) as it, i (i)}
        <li>
          <button type="button" class:sel={selected === it} style="--c:{SEVERITY_COLOR[it.severity]}" onclick={() => onPick(it)}
                  title="Vai a questo punto della marcia">
            <span class="k">{SIM_KIND_LABEL[it.kind]}</span>
            <span class="m">{it.message}</span>
            <span class="w">pezzo {it.piece_index + 1} · {it.piece_label} · {Math.round(it.track_s)} mm</span>
          </button>
        </li>
      {/each}
    </ul>
    {#if list.length > 200}<p class="tsi-empty">… altri {list.length - 200}</p>{/if}
  {/if}
</div>

<style>
  .tsi {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .tsi-filters {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;
  }
  .tsi-filters button {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    opacity: 0.55;
  }
  .tsi-filters button.on {
    opacity: 1;
    border-color: var(--c);
  }
  .tsi-filters i {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--c);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
    max-height: 260px;
    overflow-y: auto;
  }
  li button {
    width: 100%;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 1px;
    padding: 5px 8px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-left: 3px solid var(--c);
    border-radius: 5px;
    color: #d6e3ef;
    font-size: 10.5px;
    line-height: 1.35;
  }
  li button:hover,
  li button.sel {
    background: #1b2a3a;
  }
  .k {
    font-weight: 700;
    color: var(--c);
    font-size: 9.5px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }
  .w {
    color: #8ba3ba;
    font-size: 9.5px;
  }
  .tsi-empty {
    margin: 0;
    font-size: 10.5px;
    color: #8fb0cc;
  }
</style>
