<script lang="ts">
  import { formatMm } from '$lib/editor/castlePlan';

  // Explains the modular grid: "1 modulo = 8 mm, 1 corso = 6 mm".
  let { module, course }: { module: number; course: number } = $props();
  let open = $state(false);
</script>

<div class="cgi">
  <button type="button" class="cgi-chip" aria-expanded={open} onclick={() => (open = !open)} title="Che cosa sono moduli e corsi?">
    <svg width="34" height="20" viewBox="0 0 34 20" aria-hidden="true">
      <rect x="2" y="5" width="14" height="9" rx="1" fill="#c9a46c" stroke="#5b4327" />
      <rect x="17" y="5" width="14" height="9" rx="1" fill="#d8b77f" stroke="#5b4327" />
      <path d="M2 17h14" stroke="#e6b04f" stroke-width="1.2" />
      <path d="M2 15.5v3M16 15.5v3" stroke="#e6b04f" />
      <path d="M33 5v9" stroke="#f08b6b" stroke-width="1.2" />
    </svg>
    <span>1 modulo = <b>{formatMm(module, 1)}</b></span>
    <span>1 corso = <b>{formatMm(course, 1)}</b></span>
    <span class="cgi-q">?</span>
  </button>
  {#if open}
    <p class="cgi-text">
      Tutto il castello sta su una <b>griglia</b>: in pianta le misure sono multipli del <b>modulo</b> ({formatMm(module, 1)}), in altezza dei
      <b>corsi</b> di pietra ({formatMm(course, 1)} l’uno). Così mattoni, mura e torri combaciano sempre. Esempio: un muro alto 16 corsi misura
      {formatMm(16 * course, 1)}; uno spesso 2 moduli misura {formatMm(2 * module, 1)}. Puoi cambiare modulo e corso in «Aspetto della pietra».
    </p>
  {/if}
</div>

<style>
  .cgi {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .cgi-chip {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    align-self: flex-start;
    padding: 3px 10px 3px 5px;
    border-radius: 999px;
    background: #2b2115;
    border: 1px solid #8a6a3a;
    color: #f4e2bf;
    font-size: 10.5px;
  }
  .cgi-chip:hover {
    background: #36291a;
  }
  .cgi-chip b {
    color: var(--c-gold, #e6b04f);
  }
  .cgi-q {
    display: grid;
    place-items: center;
    width: 15px;
    height: 15px;
    border-radius: 50%;
    background: #4a3820;
    font-size: 9.5px;
    font-weight: 700;
  }
  .cgi-text {
    margin: 0;
    font-size: 10.5px;
    line-height: 1.45;
    color: #dccbaa;
    padding: 6px 9px;
    border-left: 2px solid var(--c-gold, #e6b04f);
    background: #231b12;
    border-radius: 0 6px 6px 0;
  }
</style>
