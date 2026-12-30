<script lang="ts">
  // «Cambia stile» for castle groups already in the scene (castles, structures, bricks).
  // Regenerates the same recipe with the new style and replaces the group in place
  // (onAddPartsToScene(parts, groupKey): one undoable step per group, same group id).
  import { api } from '$lib/services/api';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Project } from '$lib/models/project';
  import type { CastleCatalog, CastleStyle } from '$lib/models/castle';
  import { emptyCastleCatalog, loadCastleCatalog } from '$lib/editor/castlePlan';
  import { castleBricksOf, restyleCommand, restyleRecipe, styleById, tunedBricks, withModifierPreset } from '$lib/editor/castleStyles';
  import { getGroupKey } from '$lib/editor/groupHelpers';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import ProgressLoader from '../ProgressLoader.svelte';
  import CastleStyleChooser from './CastleStyleChooser.svelte';

  let {
    project,
    groupKey,
    onAddPartsToScene
  }: {
    project: Project;
    groupKey: string;
    onAddPartsToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
  } = $props();

  const KIND_LABEL: Record<string, string> = { castle_brick: 'Mattoni', castle_structure: 'Struttura', castle_layout: 'Castello' };

  let catalog = $state<CastleCatalog>(emptyCastleCatalog());
  let loadError = $state('');
  loadCastleCatalog()
    .then((c) => (catalog = c))
    .catch((e) => (loadError = formatMechanicalError(e)));

  interface CastleGroup {
    key: string;
    recipe: Record<string, unknown>;
    kind: string;
    label: string;
    count: number;
  }

  let groups = $derived.by(() => {
    const out = new Map<string, CastleGroup>();
    for (const o of project.cad_objects) {
      const key = getGroupKey(o);
      if (!key) continue;
      const g = out.get(key);
      if (g) {
        g.count++;
        continue;
      }
      const recipe = restyleRecipe(o);
      if (recipe) out.set(key, { key, recipe, kind: String(recipe.kind), label: `${KIND_LABEL[String(recipe.kind)] ?? 'Castello'} · ${o.name}`, count: 1 });
    }
    return out;
  });
  let group = $derived(groups.get(groupKey) ?? null);
  let styles = $derived(catalog.styles ?? []);
  let current = $derived(styleById(styles, group?.recipe.style));
  let hasBricks = $derived(!!group && castleBricksOf(group.recipe).length > 0);
  let currentPreset = $derived.by(() => {
    const b = group ? castleBricksOf(group.recipe)[0] : null;
    const o = b?.options as Record<string, unknown> | undefined;
    return typeof o?.modifier_preset === 'string' ? o.modifier_preset : null;
  });

  // choice: a castle style or (bricks only) a plain modifier preset
  let pickedStyle = $state<CastleStyle | null>(null);
  let pickedPreset = $state<string | null>(null);
  let replaceModifiers = $state(false);
  let also = $state<string[]>([]);
  let lastGroup = '';
  $effect(() => {
    if (groupKey !== lastGroup) {
      lastGroup = groupKey;
      pickedStyle = null;
      pickedPreset = null;
      replaceModifiers = false;
      also = [];
      message = '';
      error = '';
    }
  });

  let targets = $derived([groupKey, ...also].map((k) => groups.get(k)).filter((g): g is CastleGroup => !!g));
  let tuned = $derived(targets.reduce((n, g) => n + tunedBricks(g.recipe, catalog.modifier_presets), 0));
  let others = $derived([...groups.values()].filter((g) => g.key !== groupKey && (!group || g.kind === group.kind || hasBricks)));

  let busy = $state(false);
  let job = $state<ProgressJob | null>(null);
  let error = $state('');
  let message = $state('');

  function commandFor(g: CastleGroup): Record<string, unknown> | null {
    if (pickedStyle) return restyleCommand(g.recipe, pickedStyle, styleById(styles, g.recipe.style), { replaceModifiers, mode: 'drop' });
    if (!pickedPreset) return null;
    if (g.kind === 'castle_brick') return withModifierPreset(g.recipe, pickedPreset);
    const out = structuredClone(g.recipe);
    const bricks = castleBricksOf(out);
    if (!bricks.length) return null;
    for (const b of bricks) Object.assign(b, withModifierPreset(b, pickedPreset));
    return out;
  }

  async function apply() {
    if (busy || (!pickedStyle && !pickedPreset)) return;
    busy = true;
    error = '';
    message = '';
    const list = targets.slice();
    let done = 0;
    try {
      for (const g of list) {
        const cmd = commandFor(g);
        if (!cmd) continue;
        delete cmd.replace_group;
        const j = startJob('castle-style');
        job = j;
        // the castle command does not need the scene: the group is replaced client-side
        const r = await api.mechanical({ ...project, cad_objects: [] }, cmd as unknown as MechanicalCommand, j.call([0, 1]));
        const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
        onAddPartsToScene(r.objects.filter((o) => keep.has(o.id)), g.key);
        done++;
      }
      const what = pickedStyle ? `stile «${pickedStyle.label}»` : `effetto «${catalog.modifier_presets.find((p) => p.id === pickedPreset)?.label ?? pickedPreset}»`;
      message = `${what[0].toUpperCase()}${what.slice(1)} applicato a ${done} ${done === 1 ? 'gruppo' : 'gruppi'} (annulla con Ctrl+Z).`;
    } catch (e) {
      error = isCancelError(e) ? 'Cambio di stile annullato.' : formatMechanicalError(e);
    } finally {
      busy = false;
      job = null;
    }
  }

  function cancel() {
    job?.abort();
  }
</script>

{#if group}
  <section class="crc" aria-label="Stile del castello">
    <div class="crc-head">
      <b>Stile</b>
      <small>{current ? `Attuale: ${current.label}` : 'Nessuno stile scelto'} · pianta, misure e incastri restano uguali</small>
    </div>
    {#if loadError}<p class="crc-err" role="alert">{loadError}</p>{/if}
    <CastleStyleChooser
      {styles}
      value={pickedStyle?.id ?? current?.id ?? null}
      presets={hasBricks ? catalog.modifier_presets : []}
      presetValue={pickedPreset ?? (pickedStyle ? null : currentPreset)}
      disabled={busy}
      compact
      onPick={(s) => {
        pickedStyle = s;
        pickedPreset = null;
      }}
      onPickPreset={(id) => {
        pickedPreset = id;
        pickedStyle = null;
      }}
    />
    {#if pickedStyle && tuned > 0}
      <label class="crc-check">
        <input type="checkbox" bind:checked={replaceModifiers} disabled={busy} />
        Sostituisci anche gli effetti ({tuned} {tuned === 1 ? 'mattone ha' : 'mattoni hanno'} effetti modificati a mano: senza spunta restano i tuoi)
      </label>
    {/if}
    {#if others.length}
      <details class="crc-also">
        <summary>Applica anche ad altri gruppi ({also.length}/{others.length})</summary>
        {#each others as g (g.key)}
          <label class="crc-check">
            <input
              type="checkbox"
              disabled={busy}
              checked={also.includes(g.key)}
              onchange={(e) => (also = e.currentTarget.checked ? [...also, g.key] : also.filter((k) => k !== g.key))}
            />
            {g.label} <small>({g.count} pezzi)</small>
          </label>
        {/each}
      </details>
    {/if}
    <button type="button" class="primary" disabled={busy || (!pickedStyle && !pickedPreset)} onclick={apply}>
      {busy ? 'Cambio stile…' : targets.length > 1 ? `Cambia stile a ${targets.length} gruppi` : 'Cambia stile'}
    </button>
    {#if busy}<ProgressLoader busy progressId={job?.id ?? null} text="Rigenero il castello con il nuovo stile…" compact onCancel={cancel} />{/if}
    {#if error}<p class="crc-err" role="alert">{error}</p>{/if}
    {#if message && !error}<p class="crc-ok" role="status">{message}</p>{/if}
  </section>
{/if}

<style>
  .crc {
    display: flex;
    flex-direction: column;
    gap: 6px;
    border: 1px solid #8886;
    border-radius: 8px;
    padding: 8px;
    margin: 6px 0;
  }
  .crc-head {
    display: flex;
    flex-direction: column;
  }
  .crc-head small {
    opacity: 0.8;
  }
  .crc-check {
    display: flex;
    flex-direction: row;
    gap: 6px;
    align-items: flex-start;
    font-size: 12px;
  }
  .crc-also summary {
    cursor: pointer;
    font-size: 12px;
  }
  .crc-err {
    color: #d55;
    margin: 0;
  }
  .crc-ok {
    color: #3a7;
    margin: 0;
  }
</style>
