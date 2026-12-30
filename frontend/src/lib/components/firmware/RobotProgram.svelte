<script lang="ts">
  /** Ties the motors of a robot of the scene to the circuit and writes a program that moves it. */
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { hasSketch } from '$lib/editor/firmwarePlan';
  import { sceneRobots } from '$lib/editor/robotMotion';
  import type { Project } from '$lib/models/project';

  let { project, onApplied }: { project: Project; onApplied: (p: Project, notes: string[]) => void } = $props();
  let todo = $derived(sceneRobots(project).filter((r) => r.free.length));
  let busy = $state('');
  let error = $state('');

  async function connect(group: string, sketch: boolean) {
    busy = group;
    error = '';
    const id = project.id;
    try {
      const r = await api.firmwareRobot(project, group, sketch);
      if (project.id !== id) return;
      run.stop();
      onApplied({ ...r.project, revision: project.revision }, r.notes);
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
    finally { busy = ''; }
  }
</script>

{#each todo as r (r.group)}
  <div class="robot">
    <p><b>{r.name}</b>: {r.free.length === r.joints.length ? `${r.joints.length === 1 ? 'uno snodo' : `${r.joints.length} snodi`} da programmare` : `${r.free.length} snodi su ${r.joints.length} non hanno un motore`}. Metto i motori nel circuito, li collego alla scheda e scrivo un programma che lo muove. Poi lo cambi come vuoi.</p>
    <div>
      <button type="button" class="primary" disabled={!!busy} onclick={() => void connect(r.group, true)}>{busy === r.group ? 'Collego…' : hasSketch(project) ? 'Collega e sostituisci il programma' : 'Collega e programma'}</button>
      {#if hasSketch(project)}<button type="button" disabled={!!busy} onclick={() => void connect(r.group, false)}>Collega e tieni il mio programma</button>{/if}
    </div>
  </div>
{/each}
{#if error}<p class="error">{error}</p>{/if}

<style>
  .robot{background:#29463f;border:1px solid #45796b;border-radius:7px;padding:8px 10px;margin:8px 0;font-size:12px}
  p{margin:0 0 8px}
  .robot div{display:flex;flex-wrap:wrap;gap:6px}
</style>
