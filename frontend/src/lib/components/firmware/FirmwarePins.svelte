<script lang="ts">
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  const n = (v: number, d = 2) => v.toLocaleString('it-IT', { maximumFractionDigits: d });
</script>

{#if run.pins.length}
  <table>
    <thead><tr><th>Contatto</th><th>Uso</th><th>Tensione</th><th>Acceso</th><th>Frequenza</th><th>Corrente</th></tr></thead>
    <tbody>
      {#each run.pins as p (p.gpio)}
        <tr><td>{p.name}</td><td>{p.mode}</td><td>{n(p.volts)} V</td><td>{Math.round(p.duty * 100)}%</td><td>{p.freq ? `${n(p.freq, 0)} Hz` : '–'}</td><td>{n(p.current_ma, 1)} mA</td></tr>
      {/each}
    </tbody>
  </table>
{:else}<p class="muted">Avvia il programma per vedere i contatti che usa.</p>{/if}

<style>
  table{width:100%;border-collapse:collapse;font-size:12px}
  th{text-align:left;color:#93a5b8;font-weight:500}
  th,td{padding:4px 6px;border-bottom:1px solid #2c3846}
</style>
