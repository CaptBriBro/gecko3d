<script lang="ts">
  import type { Project, CadObject, Mesh } from '$lib/models/project';
  import type { FaceHit, CouplingFields, CouplingCommand } from '$lib/models/face';
  import { couplingDefaults } from '$lib/models/face';
  import type { MechanicalResult } from '$lib/models/mechanical';
  import type { FeatureFace } from '$lib/models/parametric';
  import { api } from '$lib/services/api';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import {
    FEATURE_FACES,
    faceLocalToVec3,
    getFaceFrame,
    getFloorInsetAt,
    getTimelineBounds,
    type PlacedFeature
  } from '$lib/editor/facePlacement';
  import type { FeatureOverlayData } from './featureOverlay3d';
  import PreviewInspector from './PreviewInspector.svelte';
  import FeatureFacePlacer from './FeatureFacePlacer.svelte';
  import DimensionInput from './DimensionInput.svelte';

  let {
    project,
    hit,
    faceMode = false,
    onEnableFaceMode,
    onPreviewOverlay,
    onApply
  }: {
    project: Project;
    hit: FaceHit | null;
    faceMode?: boolean;
    onEnableFaceMode?: () => void;
    onPreviewOverlay?: (data: FeatureOverlayData | null) => void;
    onApply: (objects: CadObject[], ids: string[]) => void;
  } = $props();

  let mode = $state<'single' | 'pair'>('single');
  let singleHostId = $state('');
  let singleFace = $state<FeatureFace>('+X');
  let singleRole = $state<'a' | 'b'>('a');
  let singleOffset = $state<{ x: number; y: number }>({ x: 0, y: 0 });
  let singleMirrorX = $state(false);
  let singleMirrorY = $state(false);
  let compTargetId = $state('');
  let compFace = $state<FeatureFace>('-X');

  let a = $state<FaceHit | null>(null);
  let b = $state<FaceHit | null>(null);
  let activeSlot = $state<'a' | 'b'>('a');
  let id = $state('');
  let settings = $state<CouplingFields>({ ...couplingDefaults });
  let result = $state<MechanicalResult | null>(null);
  let base = $state.raw<Project | null>(null);
  let meshes = $state.raw<Mesh[]>([]);
  let busy = $state(false);
  let error = $state('');
  let lastHitKey = '';
  let liveApplied = $state(false);
  let liveSingleId = $state('');
  let lastAutoSig = '';
  let autoTimer: ReturnType<typeof setTimeout> | null = null;

  const SINGLE_STYLES: [CouplingFields['style'], string][] = [
    ['peg', 'Perno / sede'],
    ['dovetail', 'Coda di rondine'],
    ['tongue', 'Incastro rettangolare'],
    ['trapezoid', 'Incastro trapezoidale'],
    ['snap', 'Snap-fit a gancio'],
    ['magnet', 'Sede magnete'],
    ['screw', 'Foro vite / pilota']
  ];

  const PAIR_STYLES: [CouplingFields['style'], string][] = [
    ['peg', 'Perno e sede'],
    ['tongue', 'Incastro rettangolare'],
    ['trapezoid', 'Incastro trapezoidale'],
    ['magnet', 'Sedi magneti opposte'],
    ['screw', 'Foro pilota e passante'],
    ['portal', 'Portale cavo'],
    ['dovetail', 'Coda di rondine scorrevole'],
    ['snap', 'Snap-fit a gancio'],
    ['gasket', 'Scanalatura guarnizione'],
    ['hinge', 'Cerniera con perno']
  ];

  let eligibleHosts = $derived(
    project.cad_objects.filter(
      (o) =>
        ['parametric', 'box', 'cylinder', 'extrusion'].includes(o.type) &&
        !o.generated_group &&
        !o.template_id &&
        !o.assembly_instance_id &&
        !o.reference_kind &&
        !o.cuts.length
    )
  );
  let singleHost = $derived(
    project.cad_objects.find((o) => o.id === singleHostId) ?? eligibleHosts[0] ?? null
  );

  $effect(() => {
    if (!singleHostId && eligibleHosts.length) {
      singleHostId = eligibleHosts[0].id;
    }
  });

  let pairs = $derived(
    project.cad_objects.flatMap((o) =>
      (o.timeline?.features ?? []).flatMap((f) =>
        f.kind === 'face_coupling' && f.role === 'a' && !o.assembly_instance_id
          ? [{ body: o, feature: f }]
          : []
      )
    )
  );

  function closestAxisFace(n: FaceHit['normal']): FeatureFace {
    const ax = Math.abs(n[0]);
    const ay = Math.abs(n[1]);
    const az = Math.abs(n[2]);
    if (ax >= ay && ax >= az) return n[0] >= 0 ? '+X' : '-X';
    if (ay >= ax && ay >= az) return n[1] >= 0 ? '+Y' : '-Y';
    return n[2] >= 0 ? '+Z' : '-Z';
  }

  let virtualSingleFeature = $derived.by<PlacedFeature>(() => {
    const isRound = ['peg', 'magnet', 'screw'].includes(settings.style);
    if (isRound && singleRole === 'a' && settings.style === 'peg') {
      return {
        id: 'virtual-joint',
        enabled: true,
        kind: 'boss',
        face: singleFace,
        x: singleOffset.x,
        y: singleOffset.y,
        diameter: Math.max(1, settings.diameter),
        height: Math.max(0.5, settings.depth),
        mirror_x: singleMirrorX,
        mirror_y: singleMirrorY
      };
    }
    if (isRound) {
      return {
        id: 'virtual-joint',
        enabled: true,
        kind: 'hole',
        face: singleFace,
        x: singleOffset.x,
        y: singleOffset.y,
        diameter: Math.max(1, settings.diameter),
        depth: Math.max(0.5, settings.depth),
        through: false,
        mirror_x: singleMirrorX,
        mirror_y: singleMirrorY
      };
    }
    return {
      id: 'virtual-joint',
      enabled: true,
      kind: 'pocket',
      face: singleFace,
      x: singleOffset.x,
      y: singleOffset.y,
      width: Math.max(1, settings.width),
      length: Math.max(1, settings.length),
      depth: Math.max(0.5, settings.depth),
      through: false,
      mirror_x: singleMirrorX,
      mirror_y: singleMirrorY
    };
  });

  function setFullLength() {
    if (!singleHost?.timeline) return;
    const frame = getFaceFrame(getTimelineBounds(singleHost.timeline), singleFace);
    settings = { ...settings, width: Number(frame.width.toFixed(2)) };
    singleOffset = { x: 0, y: singleOffset.y };
    reset();
  }

  let compCandidates = $derived(eligibleHosts.filter((o) => o.id !== singleHost?.id));
  $effect(() => {
    if (!compTargetId && compCandidates.length) compTargetId = compCandidates[0].id;
  });

  let roleLabels = $derived(
    settings.style === 'dovetail'
      ? { a: 'Guida sporgente (Maschio)', b: 'Scasso / canale (Femmina)' }
      : settings.style === 'peg'
        ? { a: 'Perno sporgente (Maschio)', b: 'Foro / sede (Femmina)' }
        : settings.style === 'snap'
          ? { a: 'Linguetta a gancio (Maschio)', b: 'Sede / scasso (Femmina)' }
          : { a: 'Sporgente (Maschio)', b: 'Scasso / sede (Femmina)' }
  );

  // Live 3D blue face highlight + joint preview in main viewport.
  $effect(() => {
    if (!onPreviewOverlay) return;
    if (mode === 'single' && singleHost?.timeline) {
      onPreviewOverlay({
        object: singleHost,
        feature: virtualSingleFeature,
        error: Boolean(error),
        jointPreview: {
          style: settings.style,
          role: singleRole,
          taper: settings.taper,
          collar: settings.collar,
          angle: settings.angle
        }
      });
    } else if (mode === 'pair' && !id) {
      const targetHit = activeSlot === 'a' ? (a ?? b) : (b ?? a);
      const targetObj = targetHit ? project.cad_objects.find((o) => o.id === targetHit.id) : null;
      if (targetHit && targetObj?.timeline) {
        onPreviewOverlay({
          object: targetObj,
          error: Boolean(error),
          feature: {
            id: 'virtual-pair-face',
            enabled: true,
            kind: ['peg', 'magnet', 'screw'].includes(settings.style) ? 'hole' : 'pocket',
            face: closestAxisFace(targetHit.normal),
            x: 0,
            y: 0,
            diameter: Math.max(1, settings.diameter),
            width: Math.max(1, settings.width),
            length: Math.max(1, settings.length),
            depth: Math.max(0.5, settings.depth),
            through: false
          } as PlacedFeature
        });
      } else {
        onPreviewOverlay(null);
      }
    } else {
      onPreviewOverlay(null);
    }
    return () => onPreviewOverlay(null);
  });

  let stepText = $derived(
    !a
      ? 'Passo 1 di 2: clicca una faccia piana sul pezzo A nel 3D (o usa i pulsanti rapidi).'
      : !b
        ? 'Passo 2 di 2: clicca una faccia piana sul pezzo B nel 3D (o usa i pulsanti rapidi).'
        : 'Pronto: clicca una faccia nel 3D per aggiornare subito A o B, oppure premi Calcola anteprima.'
  );

  function reset() {
    result = null;
    error = '';
  }

  function cloneHit(h: FaceHit): FaceHit {
    return {
      ...h,
      point: [...h.point] as FaceHit['point'],
      normal: [...h.normal] as FaceHit['normal']
    };
  }

  function applyQuickPairFace(slot: 'a' | 'b', targetId: string, f: FeatureFace) {
    const obj = project.cad_objects.find((o) => o.id === targetId);
    if (!obj?.timeline) return;
    const frame = getFaceFrame(getTimelineBounds(obj.timeline), f);
    const localCenter = faceLocalToVec3(
      frame,
      (frame.uMin + frame.uMax) / 2,
      (frame.vMin + frame.vMax) / 2,
      0
    );
    const picked: FaceHit = {
      id: obj.id,
      point: [
        Number((obj.position[0] + localCenter[0]).toFixed(3)),
        Number((obj.position[1] + localCenter[1]).toFixed(3)),
        Number((obj.position[2] + localCenter[2]).toFixed(3))
      ],
      normal: [...frame.normal],
      x_dir: f === '+X' || f === '-X' ? [0, 1, 0] : [1, 0, 0]
    };
    if (slot === 'a') a = picked;
    else b = picked;
    activeSlot = slot;
    reset();
  }

  $effect(() => {
    if (!hit || id) return;
    const key = `${hit.id}:${hit.point.map((v) => v.toFixed(3)).join(',')}:${hit.normal.map((v) => v.toFixed(3)).join(',')}`;
    if (key === lastHitKey) return;
    lastHitKey = key;
    const copy = cloneHit(hit);
    if (mode === 'single') {
      singleHostId = hit.id;
      singleFace = closestAxisFace(hit.normal);
      singleOffset = { x: 0, y: 0 };
      reset();
      return;
    }
    if (!a) {
      a = copy;
      activeSlot = 'b';
    } else if (!b) {
      if (hit.id === a.id) a = copy;
      else {
        b = copy;
        activeSlot = 'b';
      }
    } else if (hit.id === a.id) {
      a = copy;
      activeSlot = 'a';
    } else if (hit.id === b.id) {
      b = copy;
      activeSlot = 'b';
    } else if (activeSlot === 'a') {
      a = copy;
    } else {
      b = copy;
    }
    reset();
  });

  function capture(role: 'a' | 'b') {
    if (!hit) return;
    const copy = cloneHit(hit);
    if (role === 'a') a = copy;
    else b = copy;
    activeSlot = role;
    reset();
  }

  function handleSinglePatch(changes: Partial<PlacedFeature>) {
    if (changes.face && changes.face !== singleFace) {
      singleFace = changes.face;
      singleOffset = { x: 0, y: 0 };
      reset();
      return;
    }
    if (changes.mirror_x !== undefined) singleMirrorX = Boolean(changes.mirror_x);
    if (changes.mirror_y !== undefined) singleMirrorY = Boolean(changes.mirror_y);
    if (changes.x !== undefined || changes.y !== undefined) {
      singleOffset = {
        x: changes.x ?? singleOffset.x,
        y: changes.y ?? singleOffset.y
      };
    }
    reset();
  }

  function setDirection(role: 'a' | 'b', value: string) {
    const picked = role === 'a' ? a : b;
    if (!picked) return;
    const x_dir =
      value === 'auto' ? null : value === 'x' ? [1, 0, 0] : value === 'y' ? [0, 1, 0] : [0, 0, 1];
    const next = { ...picked, x_dir: x_dir as FaceHit['x_dir'] };
    if (role === 'a') a = next;
    else b = next;
    reset();
  }

  function select(idValue: string) {
    id = idValue;
    if (idValue) mode = 'pair';
    const found = pairs.find((p) => p.feature.coupling_id === id);
    settings = { ...couplingDefaults };
    if (found) {
      for (const k of Object.keys(settings) as (keyof CouplingFields)[]) {
        Object.assign(settings, { [k]: found.feature[k] ?? settings[k] });
      }
    }
    reset();
  }

  function patch(k: keyof CouplingFields, v: number | string) {
    settings = { ...settings, [k]: v };
    if (k === 'style') {
      settings.angle = 0;
      settings.separation = 0;
      if (v === 'snap') {
        settings.depth = Math.max(settings.depth, 6);
        settings.collar = Math.min(settings.collar, 1.2);
        settings.length = Math.min(settings.length, 6);
      }
    }
    reset();
  }

  let existingSingleJoints = $derived(
    singleHost?.timeline?.features.filter((f) => f.kind === 'face_joint') ?? []
  );

  function removeExistingSingleJoint(featureId: string) {
    if (!singleHost?.timeline) return;
    const nextObjects = project.cad_objects.map((o) =>
      o.id === singleHost!.id && o.timeline
        ? { ...o, timeline: { ...o.timeline, features: o.timeline.features.filter((f) => f.id !== featureId) } }
        : o
    );
    onApply(nextObjects, [singleHost.id]);
    reset();
  }

  function formatHit(picked: FaceHit | null): string {
    if (!picked) return '—';
    const name = project.cad_objects.find((o) => o.id === picked.id)?.name ?? picked.id;
    const pt = picked.point.map((x) => x.toFixed(1)).join(', ');
    const n = picked.normal.map((x) => x.toFixed(1)).join(', ');
    return `${name} · pt (${pt}) · n (${n})`;
  }

  const common: [keyof CouplingFields, string, number, number, number][] = [
    ['depth', 'Profondità', 0.5, 30, 0.1],
    ['clearance', 'Gioco per lato', 0.05, 1, 0.05],
    ['backing', 'Materiale minimo', 0.5, 8, 0.1],
    ['separation', 'Separazione (0 = montato)', 0, 100, 1]
  ];

  let fields = $derived([
    ...common.filter(
      (f) =>
        !(mode === 'single' && f[0] === 'separation') &&
        !(['hinge', 'snap'].includes(settings.style) && f[0] === 'separation') &&
        !(settings.style === 'hinge' && f[0] === 'depth')
    ),
    ...(['peg', 'magnet', 'screw'].includes(settings.style)
      ? ([['diameter', 'Diametro', 1, 40, 0.1] as (typeof common)[number]])
      : ([
          ['width', 'Larghezza U', 2, 100, 0.5] as (typeof common)[number],
          ['length', 'Lunghezza V', 2, 100, 0.5] as (typeof common)[number]
        ])),
    ...(settings.style === 'portal'
      ? ([
          ['collar', 'Cornice', 1, 8, 0.1],
          ['wall_a', 'Parete A', 1, 50, 0.1],
          ['wall_b', 'Parete B', 1, 50, 0.1]
        ] as typeof common)
      : settings.style === 'screw'
        ? ([['wall_b', 'Spessore passante B', 1, 50, 0.1]] as typeof common)
        : ['trapezoid', 'dovetail'].includes(settings.style)
          ? ([['taper', 'Rapporto lati', 0.3, 1, 0.05]] as typeof common)
          : []),
    ...(['snap', 'gasket', 'hinge'].includes(settings.style)
      ? ([
          [
            'collar',
            settings.style === 'hinge'
              ? 'Spessore radiale nocca'
              : settings.style === 'snap'
                ? 'Sporgenza gancio'
                : 'Larghezza scanalatura',
            1,
            8,
            0.1
          ]
        ] as typeof common)
      : []),
    ...(settings.style === 'hinge'
      ? ([
          ['diameter', 'Diametro perno', 1, 40, 0.1],
          ['angle', 'Apertura (gradi)', 0, 90, 1]
        ] as typeof common)
      : settings.style === 'snap'
        ? ([['angle', 'Rotazione °', 0, 360, 15]] as typeof common)
        : [])
  ]);

  let autoSig = $derived(
    mode === 'single'
      ? JSON.stringify({ mode, singleHostId, singleFace, singleRole, singleOffset, singleMirrorX, singleMirrorY, settings })
      : JSON.stringify({ mode, id, a, b, settings })
  );

  $effect(() => {
    const sig = autoSig;
    if (busy || sig === lastAutoSig) return;
    if (mode === 'single' && !singleHost?.timeline) return;
    if (mode === 'pair' && !id && (!a || !b || a.id === b.id)) return;
    if (autoTimer) clearTimeout(autoTimer);
    autoTimer = setTimeout(() => {
      if (sig !== lastAutoSig && !busy) {
        lastAutoSig = sig;
        void generate(false, false, true);
      }
    }, 340);
    return () => {
      if (autoTimer) clearTimeout(autoTimer);
    };
  });

  async function generate(remove = false, complementary = false, isAuto = false) {
    busy = true;
    result = null;
    error = '';
    try {
      const snapshot = project;
      let targetProject = snapshot;
      let cmd: CouplingCommand;
      if (mode === 'single') {
        const target = complementary
          ? project.cad_objects.find((o) => o.id === compTargetId)
          : singleHost;
        if (!target?.timeline) throw Error('Seleziona un solido valido');
        const oldIds = new Set((target.timeline?.features ?? []).map((f) => f.id));
        if (!complementary && isAuto && liveSingleId) {
          const filtered = snapshot.cad_objects.map((o) =>
            o.id === target.id && o.timeline
              ? { ...o, timeline: { ...o.timeline, features: o.timeline.features.filter((f) => f.id !== liveSingleId) } }
              : o
          );
          targetProject = { ...snapshot, cad_objects: filtered };
        }
        const targetFace = complementary ? compFace : singleFace;
        const targetRole: 'a' | 'b' = complementary ? (singleRole === 'a' ? 'b' : 'a') : singleRole;
        const bounds = getTimelineBounds(target.timeline);
        const frame = getFaceFrame(bounds, targetFace);
        const floorInset = getFloorInsetAt(frame, bounds.shell, singleOffset.x, singleOffset.y);
        const localPt = faceLocalToVec3(frame, singleOffset.x, singleOffset.y, -floorInset);
        const worldPt: FaceHit['point'] = [
          target.position[0] + localPt[0],
          target.position[1] + localPt[1],
          target.position[2] + localPt[2]
        ];
        cmd = {
          kind: 'face_joint',
          object_id: target.id,
          role: targetRole,
          mirror_x: singleMirrorX,
          mirror_y: singleMirrorY,
          face: {
            point: worldPt,
            normal: [...frame.normal],
            x_dir: targetFace === '+X' || targetFace === '-X' ? [0, 1, 0] : [1, 0, 0]
          },
          ...settings
        };
        const r = await api.mechanical(targetProject, cmd);
        if (project !== snapshot) throw Error('Progetto modificato: riprova');
        if (!complementary) {
          const newHost = r.objects.find((o) => o.id === target.id);
          const created = (newHost?.timeline?.features ?? []).find((f) => !oldIds.has(f.id));
          if (created) liveSingleId = created.id;
        }
        onApply(r.objects, r.printable_ids);
        liveApplied = true;
        return;
      } else if (remove) {
        cmd = { kind: 'face_couple_remove', coupling_id: id };
      } else if (id) {
        cmd = { kind: 'face_couple_update', coupling_id: id, changes: { ...settings } };
      } else {
        if (!a || !b || a.id === b.id) throw Error('Acquisisci due facce su corpi diversi');
        const { id: first_id, ...first_face } = a;
        const { id: second_id, ...second_face } = b;
        cmd = {
          kind: 'face_couple',
          first_id,
          second_id,
          first_face,
          second_face,
          ...settings
        };
      }
      const r = await api.mechanical(snapshot, cmd);
      if (project !== snapshot) throw Error('Progetto modificato: riprova');
      onApply(r.objects, r.printable_ids);
      liveApplied = true;
      result = null;
      if (mode === 'pair' && remove) {
        id = '';
        a = null;
        b = null;
        lastHitKey = '';
      }
      return;
    } catch (e) {
      error = formatMechanicalError(e);
      liveApplied = false;
    } finally {
      busy = false;
    }
  }

  function apply() {
    if (result && base === project) {
      const r = result;
      result = null;
      onApply(r.objects, r.printable_ids);
      id = '';
      a = null;
      b = null;
      lastHitKey = '';
    }
  }
</script>

<div class="tab-strip" role="tablist" aria-label="Modalità giunzione" style="margin-bottom:6px">
  <button
    type="button"
    role="tab"
    aria-selected={mode === 'single'}
    class:active={mode === 'single'}
    onclick={() => {
      mode = 'single';
      id = '';
      if (!SINGLE_STYLES.some(([s]) => s === settings.style)) patch('style', 'peg');
      reset();
    }}
  >
    Singolo pezzo
  </button>
  <button
    type="button"
    role="tab"
    aria-selected={mode === 'pair'}
    class:active={mode === 'pair'}
    onclick={() => {
      mode = 'pair';
      reset();
    }}
  >
    Due pezzi (A + B)
  </button>
</div>

{#if !faceMode && onEnableFaceMode}
  <div class="face-step-banner warn">
    <span>Selezione facce 3D disattivata. Puoi usare i 6 pulsanti faccia oppure attivarla.</span>
    <button type="button" class="mini primary" onclick={onEnableFaceMode}>
      Attiva clic faccia 3D
    </button>
  </div>
{/if}

{#if mode === 'single'}
  <label>
    Pezzo
    <select value={singleHost?.id ?? ''} disabled={busy} onchange={(e) => { singleHostId = e.currentTarget.value; singleOffset = { x: 0, y: 0 }; reset(); }}>
      {#each eligibleHosts as o (o.id)}
        <option value={o.id}>{o.name}</option>
      {/each}
    </select>
  </label>

  <div class="row" style="gap:4px">
    <button
      type="button"
      class="mini {singleRole === 'a' ? 'primary' : ''}"
      style="flex:1"
      onclick={() => { singleRole = 'a'; reset(); }}
    >
      {roleLabels.a}
    </button>
    <button
      type="button"
      class="mini {singleRole === 'b' ? 'primary' : ''}"
      style="flex:1"
      onclick={() => { singleRole = 'b'; reset(); }}
    >
      {roleLabels.b}
    </button>
  </div>

  {#if existingSingleJoints.length}
    <div class="mech-selector" style="padding:5px 7px;gap:3px">
      <small class="muted">Giunzioni già presenti su <b>{singleHost?.name}</b>:</small>
      {#each existingSingleJoints as ej (ej.id)}
        <div class="row" style="margin:0;justify-content:space-between;align-items:center;font-size:10.5px">
          <span>{ej.kind === 'face_joint' ? `${ej.style} · ${ej.role === 'a' ? 'Maschio' : 'Femmina'}` : ej.kind}</span>
          <button type="button" class="mini" title="Rimuovi questa giunzione" onclick={() => removeExistingSingleJoint(ej.id)}>×</button>
        </div>
      {/each}
    </div>
  {/if}

  {#if singleHost?.timeline}
    <FeatureFacePlacer
      timeline={singleHost.timeline}
      feature={virtualSingleFeature}
      previewShape={settings.style === 'dovetail' ? 'dovetail' : settings.style === 'trapezoid' ? 'trapezoid' : undefined}
      taper={settings.taper}
      onPatch={handleSinglePatch}
    />
  {/if}
{:else}
  <label>
    Coppia
    <select value={id} onchange={(e) => select(e.currentTarget.value)}>
      <option value="">Nuova coppia</option>
      {#each pairs as p (p.feature.coupling_id)}
        <option value={p.feature.coupling_id}>
          {p.body.name} · {p.feature.style} · {p.feature.coupling_id.slice(0, 8)}
        </option>
      {/each}
    </select>
  </label>

  {#if !id}
    <div class="face-step-banner">
      <span>{stepText}</span>
    </div>

    <div class="joint-picked-row" class:active-slot={activeSlot === 'a'}>
      <button type="button" class="slot-select-btn" onclick={() => (activeSlot = 'a')}>
        <b>A:</b> {formatHit(a)}
      </button>
      <div class="row" style="margin:0;gap:3px;flex:none">
        <button type="button" class="mini" disabled={!hit || busy} onclick={() => capture('a')}>Usa clic</button>
        {#if a}
          <button type="button" class="mini" title="Reimposta A" onclick={() => { a = null; activeSlot = 'a'; reset(); }}>×</button>
        {/if}
      </div>
    </div>

    <div class="joint-picked-row" class:active-slot={activeSlot === 'b'}>
      <button type="button" class="slot-select-btn" onclick={() => (activeSlot = 'b')}>
        <b>B:</b> {formatHit(b)}
      </button>
      <div class="row" style="margin:0;gap:3px;flex:none">
        <button type="button" class="mini" disabled={!hit || busy} onclick={() => capture('b')}>Usa clic</button>
        {#if b}
          <button type="button" class="mini" title="Reimposta B" onclick={() => { b = null; activeSlot = 'b'; reset(); }}>×</button>
        {/if}
      </div>
    </div>

    {#if eligibleHosts.length}
      {@const slotHost = (activeSlot === 'a' ? a?.id : b?.id) ?? eligibleHosts[0].id}
      <div class="row" style="flex-wrap:wrap;gap:3px;align-items:center">
        <small class="muted">Faccia rapida ({activeSlot.toUpperCase()}):</small>
        {#each FEATURE_FACES as opt (opt.id)}
          <button type="button" class="mini" onclick={() => applyQuickPairFace(activeSlot, slotHost, opt.id)}>
            {opt.shortLabel}
          </button>
        {/each}
      </div>
    {/if}

    <div class="fields">
      {#each ['a', 'b'] as role (role)}
        <label>
          Direzione U {role.toUpperCase()}
          <select disabled={role === 'a' ? !a : !b} onchange={(e) => setDirection(role as 'a' | 'b', e.currentTarget.value)}>
            <option value="auto">Automatica</option>
            <option value="x">X globale</option>
            <option value="y">Y globale</option>
            <option value="z">Z globale</option>
          </select>
        </label>
      {/each}
    </div>
  {/if}
{/if}

<label>
  Tipo
  <select value={settings.style} onchange={(e) => patch('style', e.currentTarget.value)}>
    {#each (mode === 'single' ? SINGLE_STYLES : PAIR_STYLES) as [v, l] (v)}
      <option value={v}>{l}</option>
    {/each}
  </select>
</label>

{#if settings.style === 'hinge'}
  <p class="muted">U = asse perno; Lunghezza V = distanza dal punto selezionato al bordo comune. Angolo 0–90°.</p>
{:else if settings.style === 'dovetail'}
  <p class="muted">Canale aperto lungo U; per la femmina la parete deve contenere l'intera altezza della coda di rondine.</p>
{:else if settings.style === 'snap'}
  <p class="warning">Inserimento elastico non simulato.</p>
{/if}

<div class="fields">
  {#each fields as [key, label, min, max, step] (key)}
    <DimensionInput
      {label}
      {min}
      {max}
      {step}
      value={Number(settings[key])}
      onChange={(v) => patch(key, v)}
    />
  {/each}
</div>

{#if mode === 'single' && !['peg', 'magnet', 'screw'].includes(settings.style) && singleHost?.timeline}
  <div class="row" style="gap:4px">
    <button type="button" class="mini" onclick={setFullLength}>
      Tutta lunghezza faccia
    </button>
  </div>
{/if}

<div class="row" style="align-items:center">
  <span
    style="font-size:11px;flex:1;padding:4px 8px;border-radius:5px;border:1px solid {error ? '#c95860' : liveApplied ? '#3f9d85' : '#3d5064'};background:{error ? '#3c1b20' : liveApplied ? '#17342c' : '#1b2633'};color:{error ? '#ffc8cd' : liveApplied ? '#c2f7e8' : '#b4c6d8'}"
    role="status"
  >
    {#if busy}
      Aggiornamento in corso…
    {:else if error}
      ✕ Geometria non valida (vedi dettaglio)
    {:else if liveApplied}
      ✓ Applicato live sul pezzo
    {:else if mode === 'pair'}
      Seleziona faccia A e faccia B nel 3D per accoppiare live
    {:else}
      Pronto — modifica i parametri per aggiornare live
    {/if}
  </span>
  {#if mode === 'pair' && id}
    <button type="button" disabled={busy} onclick={() => generate(true)}>Rimuovi coppia</button>
  {/if}
</div>

{#if mode === 'single' && compCandidates.length}
  <div class="mech-selector" style="margin-top:6px">
    <small class="muted"><b>Complementare su un altro pezzo</b> ({singleRole === 'a' ? roleLabels.b : roleLabels.a} con le stesse quote)</small>
    <div class="row" style="gap:4px">
      <select bind:value={compTargetId} aria-label="Pezzo complementare" style="flex:1">
        {#each compCandidates as o (o.id)}
          <option value={o.id}>{o.name}</option>
        {/each}
      </select>
      <select bind:value={compFace} aria-label="Faccia pezzo complementare" style="width:90px">
        {#each FEATURE_FACES as opt (opt.id)}
          <option value={opt.id}>{opt.shortLabel}</option>
        {/each}
      </select>
    </div>
    <button type="button" class="mini" disabled={busy || !compTargetId} onclick={() => generate(false, true)}>
      Applica complementare su pezzo selezionato
    </button>
  </div>
{/if}

{#if error}
  <div class="mech-inline-error" role="alert">{error}</div>
{/if}

{#if result}
  {@const partLabels = Object.fromEntries(result.objects.map((o) => [o.id, o.name]))}
  <div class="joint-preview-box">
    {#if mode === 'pair'}
      <PreviewInspector
        {meshes}
        {partLabels}
        movableId={b?.id ?? ''}
        explodeDir={a?.normal ?? [0, 0, 1]}
        explodeMm={0}
        showExplodeSlider={true}
        title="Anteprima accoppiamento 3D"
        height={240}
      />
    {:else}
      <div class="mech-ok-box">✓ Geometria verificata dal kernel CAD — pronta per essere applicata.</div>
    {/if}
    {#if result.warnings.length}
      <details>
        <summary class="muted" style="font-size:10.5px;cursor:pointer">ℹ Note tecniche ({result.warnings.length})</summary>
        {#each result.warnings as w, i (i)}
          <p class="warning" style="margin:4px 0">{w}</p>
        {/each}
      </details>
    {/if}
    <button type="button" class="primary" disabled={project !== base} onclick={apply}>
      {mode === 'single' ? 'Applica al pezzo' : 'Applica coppia'}
    </button>
  </div>
{/if}
