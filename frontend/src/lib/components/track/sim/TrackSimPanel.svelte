<script lang="ts">
  // "Simula marcia": run the train along the circuit, check fit, clearances, couplers,
  // grade changes and speed, then animate it in the main 3D viewport (transient layer).
  import { onDestroy, untrack } from 'svelte';
  import type * as THREE from 'three';
  import { api } from '$lib/services/api';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import type { TrackFamilyCatalog, TrackLayoutCommand, TrackVehicleCommand } from '$lib/models/track';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import {
    GRAVITY_FAMILIES,
    PLAYBACK_RATES,
    SEVERITY_COLOR,
    buildSimRequest,
    exampleTrain,
    fmtMm,
    fmtSpeed,
    fmtTime,
    fitChoices,
    fitTarget,
    frameAt,
    framingFor,
    leadToTrack,
    limitRatio,
    sAtTime,
    summaryText,
    timeAtS,
    trackToLead,
    type FitResult,
    type InterpolatedFrame,
    type SimIssue,
    type SimResult
  } from '$lib/editor/trackSim';
  import { onOverlayFrame, watchOverlayHost, type OverlayHost } from '../../viewportOverlay';
  import ProgressLoader from '../../ProgressLoader.svelte';
  import { TrackSimLayer, type FollowMode } from './trackSimLayer';
  import TrackSimIssues from './TrackSimIssues.svelte';
  import TrackSimProfile from './TrackSimProfile.svelte';
  import TrackSimView from './TrackSimView.svelte';

  let {
    family,
    layout,
    vehicle,
    color = '#5eb8ff',
    fullscreen = false
  }: {
    family: TrackFamilyCatalog;
    layout: TrackLayoutCommand;
    vehicle: TrackVehicleCommand;
    color?: string;
    fullscreen?: boolean;
  } = $props();

  // ---------------------------------------------------------------- settings
  let gravity = $derived(GRAVITY_FAMILIES.has(family.id));
  let leads = $derived(family.vehicles.filter((v) => v.role === 'lead'));
  let mods = $derived(family.vehicles.filter((v) => v.role === 'module'));
  // default convoy: the example's own (e.g. single cars on the loop course), else the Veicoli tab
  const exTrain = untrack(() => exampleTrain(family.examples, layout.items));
  let lead = $state(untrack(() => exTrain?.style ?? vehicle.style));
  let modules = $state(untrack(() => exTrain?.modules ?? vehicle.modules));
  let moduleStyle = $state(untrack(() => exTrain?.module_style ?? vehicle.module_style));
  // switching to another example while the tab is open applies its convoy
  let lastSig = untrack(() => layout.items.map((i) => i.piece).join('|'));
  $effect(() => {
    const sig = layout.items.map((i) => i.piece).join('|');
    if (sig === lastSig) return;
    lastSig = sig;
    const t = untrack(() => exampleTrain(family.examples, layout.items));
    if (t) {
      lead = t.style;
      modules = t.modules;
      moduleStyle = t.module_style;
    }
  });
  let speed = $state(200);
  let launch = $state(250);
  let friction = $state(untrack(() => (family.id === 'waterslide' ? 0.04 : 0.03)));
  let collisions = $state(true);
  let showTrack = $state(true);

  // ---------------------------------------------------------------- run
  let busy = $state(false);
  let error = $state('');
  let result = $state.raw<SimResult | null>(null);
  let job = $state<ProgressJob | null>(null);
  let ticket = 0;
  let stale = $derived(!!result && result.family !== family.id);

  async function run() {
    job?.abort();
    const t = ++ticket;
    const j = startJob('sim');
    job = j;
    busy = true;
    error = '';
    const req = buildSimRequest(
      {
        family: family.id,
        items: $state.snapshot(layout.items) as never,
        elevation: layout.elevation,
        connector: layout.connector,
        clearance: layout.clearance,
        ties: layout.ties,
        supports: layout.supports
      },
      { style: lead || 'auto', modules, module_style: moduleStyle || 'auto', options: { ...$state.snapshot(vehicle.options) } },
      { speed, launch, friction, collisions }
    );
    try {
      const r = await api.trackSimulate(req, j.call([0, 0.8]));
      if (t !== ticket) return;
      stopPlayback();
      result = r;
      selected = null;
      s = 0;
      simTime = 0;
      buildLayer(r);
      frameCircuit(r);
      const vm = await api.mesh(r.vehicle.objects, false, j.call([0.8, showTrack && r.track_objects.length ? 0.9 : 1]));
      if (t !== ticket) return;
      layer?.setVehicleMeshes(vm.meshes);
      applyFrame();
      if (showTrack && r.track_objects.length) await loadTrack(r, j);
      playing = true;
    } catch (e) {
      if (t !== ticket) return;
      error = isCancelError(e) ? 'Simulazione annullata.' : formatMechanicalError(e);
    } finally {
      if (t === ticket) {
        busy = false;
        job = null;
      }
    }
  }

  async function loadTrack(r: SimResult, j?: ProgressJob) {
    if (!layer || layer.hasTrack || !r.track_objects.length) return;
    const tm = await api.mesh(r.track_objects, false, j?.call([0.9, 1]));
    if (result === r) layer?.setTrackMeshes(tm.meshes);
  }

  function cancel() {
    job?.abort();
    ticket++;
    busy = false;
    job = null;
    error = 'Simulazione annullata.';
  }

  // ---------------------------------------------------------------- 3D layer + playback
  let layer = $state.raw<TrackSimLayer | null>(null);
  let layerTick = $state(0);
  let host = $state<OverlayHost | null>(null);
  let view = $state<'main' | 'panel'>('main');
  let useMain = $derived(view === 'main' && !!host && !fullscreen);
  let follow = $state<FollowMode>('off');
  let playing = $state(false);
  let loop = $state(true);
  let rate = $state(1);
  let s = $state(0);
  let simTime = 0;
  let frame = $state<InterpolatedFrame | null>(null);
  let selected = $state<SimIssue | null>(null);
  let savedCam: { pos: THREE.Vector3; target: THREE.Vector3; up: THREE.Vector3 } | null = null;
  let panelCam: { camera: THREE.PerspectiveCamera; controls: { target: THREE.Vector3; update(): void } } | null = null;
  let lastReadout = 0;

  const unwatch = watchOverlayHost((h) => (host = h));
  const unframe = onOverlayFrame((dt) => {
    if (useMain && host) tick(dt, host.camera, host.controls);
  });

  function buildLayer(r: SimResult) {
    disposeLayer();
    layer = new TrackSimLayer(r);
    layer.trackVisible = showTrack;
    layerTick++;
  }

  function disposeLayer() {
    restoreCamera();
    layer?.dispose();
    layer = null;
    layerTick++;
  }

  // attach the layer to the main viewport scene when it is the chosen view
  $effect(() => {
    layerTick;
    const h = host;
    const main = useMain;
    if (!layer) return;
    if (main && h) {
      if (layer.group.parent !== h.scene) h.scene.add(layer.group);
    } else if (layer.group.parent && h && layer.group.parent === h.scene) {
      restoreCamera();
      h.scene.remove(layer.group);
    }
  });

  $effect(() => {
    const v = showTrack;
    if (layer) layer.trackVisible = v;
    if (v && result && layer && !layer.hasTrack) void loadTrack(result);
  });

  $effect(() => {
    if (follow === 'off') restoreCamera();
  });

  function saveCamera(camera: THREE.PerspectiveCamera, controls: { target: THREE.Vector3 }) {
    if (!savedCam) savedCam = { pos: camera.position.clone(), target: controls.target.clone(), up: camera.up.clone() };
  }

  function restoreCamera() {
    const h = useMain ? host : null;
    if (savedCam && h) {
      h.camera.position.copy(savedCam.pos);
      h.camera.up.copy(savedCam.up);
      h.controls.target.copy(savedCam.target);
      h.controls.update();
    }
    if (panelCam) panelCam.camera.up.set(0, 0, 1);
    savedCam = null;
  }

  function endS() {
    return result?.steps.length ? result.steps[result.steps.length - 1].s : 0;
  }

  function tick(dt: number, camera: THREE.PerspectiveCamera, controls: { target: THREE.Vector3; update(): void; enabled?: boolean }) {
    if (!result || !layer) return;
    if (playing) {
      const steps = result.steps;
      const tEnd = steps[steps.length - 1]?.t ?? 0;
      simTime += dt * rate;
      if (simTime > tEnd) {
        if (loop) simTime = 0;
        else {
          simTime = tEnd;
          playing = false;
        }
      }
      s = sAtTime(steps, simTime);
    }
    const f = frameAt(result.steps, s);
    layer.update(f);
    if (follow !== 'off') {
      saveCamera(camera, controls);
      layer.follow(camera, controls, follow, f, dt);
    }
    const now = performance.now();
    if (now - lastReadout > 90) {
      lastReadout = now;
      frame = f;
    }
  }

  function applyFrame() {
    if (!result || !layer) return;
    const f = frameAt(result.steps, s);
    layer.update(f);
    frame = f;
  }

  function seek(v: number) {
    s = Math.max(0, Math.min(endS(), v));
    if (result) simTime = timeAtS(result.steps, s);
    applyFrame();
  }

  function stopPlayback() {
    playing = false;
  }

  function pickIssue(i: SimIssue) {
    selected = i;
    playing = false;
    seek((i.s_from + i.s_to) / 2);
    layer?.mark(i.track_s);
    if (useMain && host && follow === 'off' && layer) {
      // frame the problem point
      const r = result!;
      const pts = r.centerline;
      const k = Math.min(pts.length - 1, Math.max(0, Math.round((i.track_s / Math.max(1, r.length)) * (pts.length - 1))));
      const p = pts[k];
      const h = host;
      const off = h.camera.position.clone().sub(h.controls.target);
      const d = Math.min(Math.max(off.length(), 120), 400);
      off.setLength(d);
      h.controls.target.set(p[0], p[1], p[2]);
      h.camera.position.set(p[0] + off.x, p[1] + off.y, p[2] + off.z);
      h.controls.update();
    }
  }

  /** Main view, free camera: show the whole circuit (the editor camera is usually framed on much smaller parts). */
  function frameCircuit(r: SimResult) {
    const h = host;
    if (!useMain || !h || follow !== 'off') return;
    const fr = framingFor(r.centerline, h.camera.fov);
    if (!fr) return;
    const off = h.camera.position.clone().sub(h.controls.target);
    if (off.lengthSq() < 1e-9) off.set(1, -1, 0.8);
    off.setLength(fr.distance);
    h.controls.target.set(...fr.target);
    h.camera.position.set(fr.target[0] + off.x, fr.target[1] + off.y, fr.target[2] + off.z);
    if (h.camera.far < fr.distance * 4) {
      h.camera.far = fr.distance * 4;
      h.camera.updateProjectionMatrix();
    }
    h.controls.update();
  }

  function closeSim() {
    playing = false;
    disposeLayer();
    result = null;
    frame = null;
  }

  onDestroy(() => {
    ticket++;
    job?.abort();
    unframe();
    unwatch();
    disposeLayer();
  });

  // ---------------------------------------------------------------- readouts
  let trackS = $derived(result ? leadToTrack(result, s) : 0);
  let couplers = $derived.by(() => {
    if (!result || !frame) return [];
    return result.vehicle.cars.slice(1).map((car, k) => {
      const c = frame!.cpl[k] ?? [0, 0, 0, 0];
      const lim = car.coupler;
      // ball socket: angle between the car axes ~ hypot(yaw, pitch) against the cone (roll free)
      const cone = limitRatio(Math.hypot(c[0], c[1]), lim?.cone);
      const worst = Math.max(cone, limitRatio(c[0], lim?.yaw), limitRatio(c[1], lim?.pitch), limitRatio(c[2], lim?.roll), limitRatio(c[3], lim?.slack));
      return { label: `${result!.vehicle.cars[k].label} – ${car.label}`, yaw: c[0], pitch: c[1], roll: c[2], gap: c[3], worst };
    });
  });
  let gaugeColor = (r: number) => (r > 1.25 ? SEVERITY_COLOR.error : r > 1 ? SEVERITY_COLOR.warning : r > 0.8 ? '#e8d36a' : '#7be0a6');

  // ---------------------------------------------------------------- fit check
  // a piece of the circuit (sent with its own customised shape and options) or a catalogue piece
  let fitChoice = $state(untrack(() => (layout.items.length ? 'c:0' : family.pieces[0] ? `p:${family.pieces[0].id}` : '')));
  let choices = $derived(fitChoices(layout.items, family.pieces));
  let fitItem = $derived(fitTarget(fitChoice, layout.items));
  let fitBusy = $state(false);
  let fitError = $state('');
  let fit = $state.raw<FitResult | null>(null);

  async function runFit() {
    const target = fitItem ? (structuredClone($state.snapshot(fitItem)) as NonNullable<typeof fitItem>) : null;
    if (!target) return;
    fitBusy = true;
    fitError = '';
    try {
      fit = await api.trackFit({
        family: family.id,
        piece: target.piece,
        path: target.path,
        options: target.options,
        clearance: layout.clearance,
        connector: layout.connector,
        ties: layout.ties,
        train: { style: lead || 'auto', modules: 0, module_style: moduleStyle || 'auto', options: { ...$state.snapshot(vehicle.options) } },
        stations: 5
      });
    } catch (e) {
      fitError = formatMechanicalError(e);
    } finally {
      fitBusy = false;
    }
  }
</script>

<div class="tsim" style="--accent:{color}">
  <section class="tsim-card">
    <h4>Convoglio</h4>
    <div class="tsim-grid">
      <label>Mezzo di testa
        <select bind:value={lead}>
          <option value="auto">Automatico</option>
          {#each leads as v (v.id)}<option value={v.id}>{v.label}</option>{/each}
        </select>
      </label>
      {#if mods.length}
        <label>Moduli trainati
          <select bind:value={moduleStyle}>
            <option value="auto">Automatico</option>
            {#each mods as v (v.id)}<option value={v.id}>{v.label}</option>{/each}
          </select>
        </label>
        <label>Numero di moduli
          <input type="number" min="0" max="8" step="1" bind:value={modules} />
        </label>
      {/if}
      {#if gravity}
        <label title="Velocità alla partenza (stazione / torre)">Lancio mm/s
          <input type="number" min="0" max="3000" step="10" bind:value={launch} />
        </label>
        <label title="Coefficiente di resistenza (rotolamento / scivolamento + aria)">Attrito
          <input type="number" min="0" max="0.5" step="0.005" bind:value={friction} />
        </label>
      {:else}
        <label>Velocità mm/s
          <input type="number" min="10" max="5000" step="10" bind:value={speed} />
        </label>
      {/if}
    </div>
    <label class="check tsim-check" title="Confronta la carrozzeria reale (B-rep) con i pezzi reali del circuito: più preciso, qualche secondo in più">
      <input type="checkbox" bind:checked={collisions} /> Controlla gli ingombri sui pezzi reali
    </label>
    {#if exTrain}<p class="tsim-note">Convoglio suggerito dall’esempio: {exTrain.modules ? `${exTrain.modules} moduli` : 'solo il mezzo di testa'}.</p>{/if}
    <p class="tsim-note">{layout.items.length} pezzi del circuito «Circuito». Le ruote stanno sul binario a ogni passo: si controllano ganci, scartamento, sottoscocca, ingombri{gravity ? ' e velocità' : ''}.</p>
    <div class="tsim-actions">
      <button type="button" class="primary" disabled={busy || !layout.items.length} onclick={run}>{busy ? 'Simulazione…' : result ? 'Rifai la simulazione' : 'Avvia simulazione'}</button>
      {#if result}<button type="button" onclick={closeSim}>Chiudi</button>{/if}
    </div>
    {#if busy}<ProgressLoader {busy} progressId={job?.id ?? null} text="Costruzione dei pezzi e marcia del convoglio…" compact onCancel={cancel} />{/if}
    {#if error}<div class="mech-inline-error" role="alert">{error}</div>{/if}
  </section>

  {#if result}
    <section class="tsim-card">
      <div class="tsim-summary" class:ok={result.summary.ok}>
        <b>{summaryText(result.summary)}</b>
        {#if stale}<span class="tsim-stale">Simulazione di un’altra famiglia: rifalla.</span>{/if}
      </div>
      <div class="tsim-stats">
        <span title="Distanza minima della carrozzeria dai pezzi reali">Ingombro min <b>{result.summary.min_clearance != null ? fmtMm(result.summary.min_clearance, 2) : result.summary.collision_checked ? '> 1 mm' : 'non controllato'}</b></span>
        <span title="Distanza minima del fondo dal piano di rotolamento">Sottoscocca <b>{fmtMm(result.summary.min_underside, 2)}</b></span>
        <span>Imbardata max <b>{result.summary.max_yaw.toFixed(1)}°</b></span>
        <span>Beccheggio max <b>{result.summary.max_pitch.toFixed(1)}°</b></span>
        <span>Rollio max <b>{result.summary.max_roll.toFixed(1)}°</b></span>
        <span>Velocità <b>{fmtSpeed(result.summary.min_speed)} – {fmtSpeed(result.summary.max_speed)}</b></span>
        <span>g verticali <b>{result.summary.min_g.toFixed(2)} … {result.summary.max_g.toFixed(2)}</b></span>
        <span>Giro <b>{fmtTime(result.summary.lap_time)}</b></span>
      </div>
      {#each result.notes as n, i (i)}<p class="tsim-note warn">{n}</p>{/each}
    </section>

    <section class="tsim-card">
      <div class="tsim-play">
        <button type="button" class="mini" onclick={() => (playing = !playing)}>{playing ? '❚❚ Pausa' : '▶ Avvia'}</button>
        <button type="button" class="mini" onclick={() => { playing = false; seek(0); }} title="Torna alla partenza">⏮</button>
        <select bind:value={rate} aria-label="Velocità di riproduzione">
          {#each PLAYBACK_RATES as r (r)}<option value={r}>×{r}</option>{/each}
        </select>
        <label class="check tsim-check"><input type="checkbox" bind:checked={loop} /> Ciclo</label>
        <select bind:value={follow} aria-label="Telecamera">
          <option value="off">Camera libera</option>
          <option value="chase">Insegui</option>
          <option value="onboard">A bordo</option>
        </select>
      </div>
      <input class="tsim-scrub" type="range" min="0" max={endS()} step="0.5" value={s}
             oninput={(e) => { playing = false; seek(Number(e.currentTarget.value)); }} aria-label="Posizione del convoglio" />
      <div class="tsim-live">
        <span>s <b>{Math.round(s)}</b> / {Math.round(endS())} mm</span>
        <span>v <b>{frame ? fmtSpeed(frame.v) : '—'}</b></span>
        <span>g <b>{frame ? frame.g.toFixed(2) : '—'}</b> · lat <b>{frame ? frame.gl.toFixed(2) : '—'}</b></span>
        <span>t <b>{frame ? fmtTime(frame.t) : '—'}</b></span>
      </div>
      {#if couplers.length}
        <table class="tsim-cpl">
          <thead><tr><th>Aggancio</th><th>imb.</th><th>becc.</th><th>roll.</th><th>gioco</th></tr></thead>
          <tbody>
            {#each couplers as c, i (i)}
              <tr style="--g:{gaugeColor(c.worst)}">
                <td title={c.label}><i></i>{c.label}</td>
                <td>{c.yaw.toFixed(1)}°</td><td>{c.pitch.toFixed(1)}°</td><td>{c.roll.toFixed(1)}°</td><td>{c.gap.toFixed(2)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
      <div class="tsim-viewsel">
        <div class="mech-seg" role="group" aria-label="Dove mostrare l’animazione">
          <button type="button" class:active={useMain} disabled={!host || fullscreen} onclick={() => (view = 'main')}
                  title={host && !fullscreen ? 'Anima il convoglio nella vista 3D principale' : 'Vista principale non visibile: uso la vista nel pannello'}>Vista principale</button>
          <button type="button" class:active={!useMain} onclick={() => (view = 'panel')}>Nel pannello</button>
        </div>
        <label class="check tsim-check" title="Mostra i pezzi reali del circuito (servono gli ingombri reali)">
          <input type="checkbox" bind:checked={showTrack} disabled={!result.track_objects.length} /> Pezzi del circuito
        </label>
      </div>
      {#if !useMain}
        {#key layerTick}
          <TrackSimView layer={layer} height={fullscreen ? 380 : 260}
                        onReady={(camera, controls) => (panelCam = { camera, controls })}
                        onFrame={(dt, camera, controls) => tick(dt, camera, controls)} />
        {/key}
      {:else}
        <p class="tsim-note">Il convoglio si muove nella vista 3D principale (livello temporaneo: gli oggetti del progetto non cambiano). Zone rosse/gialle = problemi.</p>
      {/if}
    </section>

    <section class="tsim-card">
      <h4>Profilo altimetrico e velocità</h4>
      <TrackSimProfile {result} {trackS} onSeek={(ts) => { playing = false; seek(trackToLead(result!, ts)); }} />
    </section>

    <section class="tsim-card">
      <h4>Problemi lungo il percorso</h4>
      <TrackSimIssues issues={result.issues} {selected} onPick={pickIssue} />
    </section>
  {/if}

  <section class="tsim-card">
    <h4>Prova di montaggio su un pezzo</h4>
    <p class="tsim-note">Posa il mezzo di testa sul pezzo in 5 posizioni: ruote e guide in sede, interferenze con la forma reale (volume esatto B-rep dove tocca).</p>
    <div class="tsim-actions">
      <select bind:value={fitChoice} aria-label="Pezzo da provare">
        {#if choices.circuit.length}
          <optgroup label="Pezzi del circuito">
            {#each choices.circuit as c (c.value)}<option value={c.value}>{c.label}</option>{/each}
          </optgroup>
        {/if}
        <optgroup label="Catalogo">
          {#each choices.catalog as c (c.value)}<option value={c.value}>{c.label}</option>{/each}
        </optgroup>
      </select>
      <button type="button" disabled={fitBusy || !fitItem} onclick={runFit}>{fitBusy ? 'Prova…' : 'Prova di montaggio'}</button>
    </div>
    {#if fitError}<div class="mech-inline-error" role="alert">{fitError}</div>{/if}
    {#if fit}
      <div class="tsim-summary" class:ok={fit.ok}><b>{fit.piece_label}: {fit.ok ? 'si monta correttamente' : 'problemi di montaggio'}</b></div>
      <ul class="tsim-fit">
        {#each fit.messages as m, i (i)}<li>{m}</li>{/each}
      </ul>
      <table class="tsim-cpl">
        <thead><tr><th>s mm</th><th>ruote</th><th>gioco min</th><th>compenetr.</th><th>volume</th></tr></thead>
        <tbody>
          {#each fit.stations as st, i (i)}
            {#each st.cars as c, j (j)}
              <tr style="--g:{c.wheels_ok && c.max_penetration <= 0.3 ? '#7be0a6' : SEVERITY_COLOR.error}">
                <td><i></i>{Math.round(st.s)}</td>
                <td>{c.wheels_ok ? 'in sede' : 'fuori'}</td>
                <td>{fmtMm(c.min_clearance, 2)}</td>
                <td>{fmtMm(c.max_penetration, 2)}</td>
                <td>{c.interference_volume != null ? `${c.interference_volume.toFixed(1)} mm³` : c.max_penetration > 0.3 ? `≈${c.interference_volume_points.toFixed(1)} mm³` : '—'}</td>
              </tr>
            {/each}
          {/each}
        </tbody>
      </table>
    {/if}
  </section>
</div>

<style>
  .tsim {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tsim-card {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 8px 10px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 8px;
    font-size: 11px;
    color: #c4d4e3;
  }
  h4 {
    margin: 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tsim-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    gap: 6px;
  }
  .tsim-grid label {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 10.5px;
    color: #9fb4c9;
    min-width: 0;
  }
  .tsim-grid select,
  .tsim-grid input {
    width: 100%;
    min-width: 0;
  }
  .tsim-check {
    display: inline-flex;
    flex-direction: row;
    align-items: center;
    gap: 5px;
    margin: 0;
    font-size: 10.5px;
  }
  .tsim-note {
    margin: 0;
    font-size: 10px;
    color: #8fb0cc;
    line-height: 1.4;
  }
  .tsim-note.warn {
    color: #f4d38d;
  }
  .tsim-actions,
  .tsim-play,
  .tsim-viewsel {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }
  .tsim-actions .primary {
    flex: 1;
  }
  .tsim-summary {
    padding: 6px 8px;
    border-radius: 6px;
    background: #2f2516;
    border: 1px solid #d6a04488;
    color: #f4d38d;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .tsim-summary.ok {
    background: #15291f;
    border-color: #3f9b6a88;
    color: #a8f0c6;
  }
  .tsim-stale {
    font-size: 10px;
  }
  .tsim-stats,
  .tsim-live {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    font-size: 10.5px;
    color: #9fb4c9;
  }
  .tsim-stats b,
  .tsim-live b {
    color: #e4eef7;
  }
  .tsim-scrub {
    width: 100%;
    accent-color: var(--accent);
  }
  .tsim-cpl {
    width: 100%;
    border-collapse: collapse;
    font-size: 10px;
    table-layout: fixed;
  }
  .tsim-cpl th {
    text-align: left;
    color: #7f95aa;
    font-weight: 600;
  }
  .tsim-cpl th:first-child {
    width: 42%;
  }
  .tsim-cpl td {
    padding: 2px 3px;
    border-top: 1px solid #22313f;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .tsim-cpl td i {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--g);
    margin-right: 4px;
  }
  .tsim-fit {
    margin: 0;
    padding-left: 16px;
    font-size: 10.5px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
</style>
