const test = require('node:test');
const assert = require('node:assert/strict');
const {
  IRIS_SLIDER_SPECS,
  getLayoutOptions,
  supportsAutoLivePreview,
  isModifierKind,
  getLivePreviewDelay,
  validateIrisDraft,
  formatMechanicalError,
  buildPartLabels,
  summarizeInterference,
  getIrisRoleGroup,
  transformIrisMeshes
} = require('../.test-build-graph/editor/irisHelpers.js');

const validIris = {
  outer_diameter: 80,
  aperture: 40,
  blades: 6,
  plate_thickness: 3,
  blade_thickness: 1,
  pivot_diameter: 2.5,
  clearance: 0.25,
  driver_travel: 18,
  blade_swing: 50
};

test('iris slider specs cover geometry and motion', () => {
  assert.ok(IRIS_SLIDER_SPECS.some((s) => s.key === 'outer_diameter'));
  assert.ok(IRIS_SLIDER_SPECS.some((s) => s.key === 'aperture'));
  assert.ok(IRIS_SLIDER_SPECS.some((s) => s.key === 'blades'));
  assert.ok(IRIS_SLIDER_SPECS.some((s) => s.key === 'blade_swing'));
});

test('layout options include assembly, exploded, print for iris', () => {
  const opts = getLayoutOptions('iris');
  assert.deepEqual(
    opts.map((o) => o.value),
    ['assembly', 'exploded', 'print']
  );
  assert.equal(getLayoutOptions('gear').length, 0);
  assert.equal(supportsAutoLivePreview('iris'), true);
  assert.equal(supportsAutoLivePreview('gear'), true);
  assert.equal(supportsAutoLivePreview('modular_nest'), true);
  assert.equal(supportsAutoLivePreview('tower_nest'), true);
  assert.equal(supportsAutoLivePreview('modular_outworld'), true);
  assert.equal(supportsAutoLivePreview('split'), false);
  assert.equal(supportsAutoLivePreview('fastener'), false);
  assert.equal(supportsAutoLivePreview('mount_hatch'), false);
  assert.equal(supportsAutoLivePreview('couple_boxes'), false);
  assert.equal(isModifierKind('split'), true);
  assert.equal(isModifierKind('iris'), false);
  assert.equal(getLivePreviewDelay('nest_connector'), 300);
  assert.equal(getLivePreviewDelay('gear'), 300);
  assert.equal(getLivePreviewDelay('iris'), 450);
  assert.equal(getLivePreviewDelay('modular_nest'), 650);
});

test('validateIrisDraft accepts valid defaults and catches narrow ring', () => {
  assert.deepEqual(validateIrisDraft(validIris), []);
  const narrow = validateIrisDraft({ ...validIris, outer_diameter: 50, aperture: 40 });
  assert.equal(narrow.length, 1);
  assert.match(narrow[0], /Corona iride troppo stretta/);
});

test('validateIrisDraft catches invalid servo linkage config', () => {
  const issues = validateIrisDraft({
    ...validIris,
    servo_linkage: true,
    drive_post_diameter: 0,
    servo_shaft_shape: 'd',
    servo_shaft_diameter: 4,
    servo_flat_depth: 5
  });
  assert.equal(issues.length, 2);
});

test('validateIrisDraft catches drive post height too short', () => {
  const issues = validateIrisDraft({
    ...validIris,
    drive_post_diameter: 3,
    drive_post_height: 2
  });
  assert.equal(issues.length, 1);
  assert.match(issues[0], /Altezza presa disco/);
});

test('formatMechanicalError extracts detail cleanly', () => {
  assert.equal(formatMechanicalError('Error: Corona stretta'), 'Corona stretta');
  assert.equal(formatMechanicalError('{"detail":"Parametro non valido"}'), 'Parametro non valido');
  assert.equal(formatMechanicalError(''), 'Errore imprevisto nel calcolo.');
});

test('summarizeInterference handles ok, warn, incomplete and labels', () => {
  const labels = buildPartLabels([
    { id: 'a', name: 'Iride · lamella 1' },
    { id: 'b', name: 'Iride · disco attuatore' }
  ]);
  assert.equal(summarizeInterference(null, labels).state, 'unknown');
  assert.equal(
    summarizeInterference({ issues: [], complete: true, tested_pairs: 12, skipped: [] }, labels).state,
    'ok'
  );
  const warn = summarizeInterference(
    {
      complete: true,
      tested_pairs: 12,
      skipped: [],
      issues: [
        {
          first: 'a',
          second: 'b',
          first_name: 'a',
          second_name: 'b',
          status: 'intersection',
          volume_mm3: 1.42,
          message: 'Interferenza nominale'
        }
      ]
    },
    labels
  );
  assert.equal(warn.state, 'warn');
  assert.equal(warn.count, 1);
  assert.equal(warn.pairs[0].firstName, 'Iride · lamella 1');
  assert.equal(warn.pairs[0].secondName, 'Iride · disco attuatore');
  assert.equal(
    summarizeInterference({ issues: [], complete: false, tested_pairs: 4, skipped: ['x'] }, labels).state,
    'incomplete'
  );
});

test('getIrisRoleGroup classifies iris part names', () => {
  assert.equal(getIrisRoleGroup('Iride · lamella 3'), 'blades');
  assert.equal(getIrisRoleGroup('Iride · distanziale 1'), 'spacers');
  assert.equal(getIrisRoleGroup('Iride · perno fisso 2'), 'pins');
  assert.equal(getIrisRoleGroup('Iride · manovella servo'), 'servo');
  assert.equal(getIrisRoleGroup('Iride · disco attuatore'), 'rings');
});

test('transformIrisMeshes rotates driver and blades and translates followers cleanly', () => {
  const meshes = [
    { id: 'base', vertices: [[10, 0, 0]] },
    { id: 'drv', vertices: [[10, 0, 10]] },
    { id: 'b1', vertices: [[29.4, 5, 6]] },
    { id: 'f1', vertices: [[29.4, 5, 6]] }
  ];
  const labels = {
    base: 'Iride · base',
    drv: 'Iride · disco attuatore',
    b1: 'Iride · lamella 1',
    f1: 'Iride · perno attuatore 1'
  };
  const out = transformIrisMeshes(meshes, labels, validIris, 0, 1);
  // Base stays fixed
  assert.deepEqual(out[0].vertices[0], [10, 0, 0]);
  // Driver rotates by +18° around (0, 0)
  const rad18 = (18 * Math.PI) / 180;
  assert.ok(Math.abs(out[1].vertices[0][0] - 10 * Math.cos(rad18)) < 1e-6);
  assert.ok(Math.abs(out[1].vertices[0][1] - 10 * Math.sin(rad18)) < 1e-6);
  // Blade 1 moved (rotated by +50° around its pivot)
  assert.ok(Math.hypot(out[2].vertices[0][0] - 29.4, out[2].vertices[0][1] - 5) > 1);
  // Follower 1 moved
  assert.ok(Math.hypot(out[3].vertices[0][0] - 29.4, out[3].vertices[0][1] - 5) > 1);
  // No-op when fromU === toU
  assert.equal(transformIrisMeshes(meshes, labels, validIris, 0.5, 0.5), meshes);
});
