<script lang="ts">
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import { IRIS_SLIDER_SPECS, validateIrisDraft } from '$lib/editor/irisHelpers';
  import DimensionInput from './DimensionInput.svelte';

  type IrisCommand = Extract<MechanicalCommand, { kind: 'iris' }>;

  let {
    command,
    groups = [],
    onPatch,
    onLoadGroup,
    onToggleServo
  }: {
    command: IrisCommand;
    groups: string[];
    onPatch: (key: string, value: number | string | boolean) => void;
    onLoadGroup: (group: string) => void;
    onToggleServo: (enabled: boolean) => void;
  } = $props();

  let draftIssues = $derived(validateIrisDraft(command));
  let geomSpecs = IRIS_SLIDER_SPECS.filter((s) => s.group === 'geometry');
  let motionSpecs = IRIS_SLIDER_SPECS.filter((s) => s.group === 'motion');
</script>

<div class="iris-panel">
  <div class="iris-top-row">
    <label>
      Gruppo
      <select value={command.replace_group || ''} onchange={(e) => onLoadGroup(e.currentTarget.value)}>
        <option value="">Nuova iride</option>
        {#each groups as g}
          <option value={g}>Iride {g.slice(0, 8)}</option>
        {/each}
      </select>
    </label>
    <label>
      Profilo lamelle
      <select value={command.blade_profile ?? 'classic'} onchange={(e) => onPatch('blade_profile', e.currentTarget.value)}>
        <option value="classic">Classico</option>
        <option value="curved">Curvo (sperim.)</option>
      </select>
    </label>
  </div>

  <div class="iris-slider-grid">
    {#each geomSpecs as spec (spec.key)}
      {@const val = Number(command[spec.key])}
      <div class="iris-slider-item">
        <div class="iris-slider-head">
          <span class="iris-slider-label">{spec.label}</span>
          <div class="iris-slider-num">
            <input
              type="number"
              min={spec.min}
              max={spec.max}
              step={spec.step}
              value={val}
              aria-label={spec.label}
              oninput={(e) => {
                const n = Number(e.currentTarget.value);
                if (Number.isFinite(n)) onPatch(spec.key, n);
              }}
            />
            <span class="iris-unit">{spec.unit}</span>
          </div>
        </div>
        <input
          type="range"
          min={spec.min}
          max={spec.max}
          step={spec.step}
          value={val}
          aria-label={`Slider ${spec.label}`}
          oninput={(e) => onPatch(spec.key, Number(e.currentTarget.value))}
        />
      </div>
    {/each}
  </div>

  <details class="iris-details">
    <summary>Corsa meccanica (angolo disco e lamella)</summary>
    <div class="iris-slider-grid" style="margin-top:6px">
      {#each motionSpecs as spec (spec.key)}
        {@const val = Number(command[spec.key])}
        <div class="iris-slider-item">
          <div class="iris-slider-head">
            <span class="iris-slider-label">{spec.label}</span>
            <div class="iris-slider-num">
              <input
                type="number"
                min={spec.min}
                max={spec.max}
                step={spec.step}
                value={val}
                aria-label={spec.label}
                oninput={(e) => {
                  const n = Number(e.currentTarget.value);
                  if (Number.isFinite(n)) onPatch(spec.key, n);
                }}
              />
              <span class="iris-unit">{spec.unit}</span>
            </div>
          </div>
          <input
            type="range"
            min={spec.min}
            max={spec.max}
            step={spec.step}
            value={val}
            aria-label={`Slider ${spec.label}`}
            oninput={(e) => onPatch(spec.key, Number(e.currentTarget.value))}
          />
        </div>
      {/each}
    </div>
  </details>

  <details class="iris-details">
    <summary>Presa esterna e servo con biella (opzionale)</summary>
    <div style="margin-top:6px;display:grid;gap:6px">
      <div class="fields">
        <DimensionInput label="Presa disco Ø (0 = no)" min={0} max={12} step={0.1} value={command.drive_post_diameter ?? 0} onChange={(v) => onPatch('drive_post_diameter', v)} />
        <DimensionInput label="Altezza presa disco" min={2} max={30} step={0.5} value={command.drive_post_height ?? 7} onChange={(v) => onPatch('drive_post_height', v)} />
      </div>
      <label class="iris-check">
        <input type="checkbox" checked={command.servo_linkage ?? false} onchange={(e) => onToggleServo(e.currentTarget.checked)} />
        Servo con manovella e biella (prototipo)
      </label>
      {#if command.servo_linkage}
        <label>
          Albero servo
          <select value={command.servo_shaft_shape ?? 'round'} onchange={(e) => onPatch('servo_shaft_shape', e.currentTarget.value)}>
            <option value="round">Circolare</option>
            <option value="d">D</option>
          </select>
        </label>
        <div class="fields">
          <DimensionInput label="Distanza servo dal bordo" min={15} max={100} step={1} value={command.servo_offset ?? 30} onChange={(v) => onPatch('servo_offset', v)} />
          <DimensionInput label="Raggio manovella" min={5} max={40} step={0.5} value={command.servo_crank ?? 12} onChange={(v) => onPatch('servo_crank', v)} />
          <DimensionInput label="Lunghezza biella (0 = auto)" min={0} max={200} step={0.5} value={command.servo_link_length ?? 0} onChange={(v) => onPatch('servo_link_length', v)} />
          <DimensionInput label="Larghezza servo" min={8} max={60} step={1} value={command.servo_width ?? 20} onChange={(v) => onPatch('servo_width', v)} />
          <DimensionInput label="Lunghezza servo" min={8} max={60} step={1} value={command.servo_length ?? 12} onChange={(v) => onPatch('servo_length', v)} />
          <DimensionInput label="Profondità servo" min={5} max={80} step={1} value={command.servo_depth ?? 20} onChange={(v) => onPatch('servo_depth', v)} />
          <DimensionInput label="Diametro albero servo" min={1.5} max={10} step={0.1} value={command.servo_shaft_diameter ?? 4} onChange={(v) => onPatch('servo_shaft_diameter', v)} />
          {#if command.servo_shaft_shape === 'd'}
            <DimensionInput label="Spianatura albero servo" min={0.1} max={5} step={0.1} value={command.servo_flat_depth ?? 1} onChange={(v) => onPatch('servo_flat_depth', v)} />
          {/if}
          <DimensionInput label="Corsa angolare servo °" min={15} max={180} step={1} value={command.servo_angle_limit ?? 120} onChange={(v) => onPatch('servo_angle_limit', v)} />
        </div>
      {/if}
    </div>
  </details>

  {#if draftIssues.length}
    <div class="mech-inline-error" role="alert">
      <strong>Controllo rapido parametri:</strong>
      {#each draftIssues as issue}
        <div>• {issue}</div>
      {/each}
    </div>
  {/if}
</div>
