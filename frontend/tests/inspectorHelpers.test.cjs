const test = require('node:test');
const assert = require('node:assert/strict');
const {
  cadTypeLabel,
  getProfileBounds,
  summarizeProfile,
  summarizeFeature,
  isIdentityScale,
  isUniformScale,
  applyScaleChange,
  applyResizeToCadObject,
  getCadBoundsMm,
  alignCadObjects,
  suggestJointSettings,
  validateJointFit,
  MODIFIER_CATEGORIES,
  QUICK_MODIFIER_KINDS
} = require('../.test-build-graph/editor/inspectorHelpers.js');

test('cadTypeLabel translates known CAD types to Italian and preserves unknown', () => {
  assert.equal(cadTypeLabel('box'), 'Blocco');
  assert.equal(cadTypeLabel('cylinder'), 'Cilindro');
  assert.equal(cadTypeLabel('sphere'), 'Sfera');
  assert.equal(cadTypeLabel('cone'), 'Cono');
  assert.equal(cadTypeLabel('parametric'), 'Parametrico');
  assert.equal(cadTypeLabel('extrusion'), 'Estrusione');
  assert.equal(cadTypeLabel('line'), 'Linea');
  assert.equal(cadTypeLabel('custom_solid'), 'custom_solid');
});

test('getProfileBounds computes XY bounds for rectangle, circle, polygon and mixed', () => {
  assert.deepEqual(
    getProfileBounds({ kind: 'rectangle', x: 0, y: 0, width: 30, length: 20 }),
    { width: 30, length: 20 }
  );
  assert.deepEqual(
    getProfileBounds({ kind: 'circle', x: 5, y: -5, radius: 10 }),
    { width: 20, length: 20 }
  );
  assert.deepEqual(
    getProfileBounds({
      kind: 'polygon',
      points: [
        [-10, -5],
        [40, -5],
        [40, 25]
      ]
    }),
    { width: 50, length: 30 }
  );
  assert.equal(getProfileBounds({ kind: 'polygon', points: [[0, 0]] }), null);
  assert.deepEqual(
    getProfileBounds({
      kind: 'mixed',
      entities: [
        { kind: 'segment', id: 's1', start: [-5, 0], end: [5, 0] },
        { kind: 'circle', id: 'c1', center: [0, 10], radius: 4 }
      ],
      constraints: []
    }),
    { width: 10, length: 14 }
  );
  assert.equal(
    getProfileBounds({ kind: 'mixed', entities: [], constraints: [] }),
    null
  );
});

test('summarizeProfile formats readable Italian summaries', () => {
  assert.equal(
    summarizeProfile({
      profile: { kind: 'rectangle', x: 0, y: 0, width: 30, length: 20 },
      height: 4,
      features: []
    }),
    'Rettangolo 30 × 20 mm · H 4 mm'
  );
  assert.equal(
    summarizeProfile({
      profile: { kind: 'circle', x: 0, y: 0, radius: 10 },
      height: 6,
      features: []
    }),
    'Cerchio Ø 20 mm · H 6 mm'
  );
  assert.equal(
    summarizeProfile({
      profile: {
        kind: 'polygon',
        points: [
          [0, 0],
          [96, 0],
          [96, 64],
          [0, 64]
        ]
      },
      height: 18,
      features: []
    }),
    'Poligono (4 pt · 96 × 64 mm) · H 18 mm'
  );
});

test('summarizeFeature covers common modifiers cleanly', () => {
  assert.equal(
    summarizeFeature({ id: '1', enabled: true, kind: 'hole', x: 0, y: 0, diameter: 3.2, through: true, depth: 2 }),
    'Ø 3.2 mm · passante'
  );
  assert.equal(
    summarizeFeature({ id: '2', enabled: true, kind: 'hole', x: 0, y: 0, diameter: 4, through: false, depth: 2.5 }),
    'Ø 4 mm · prof. 2.5 mm'
  );
  assert.equal(
    summarizeFeature({ id: '3', enabled: true, kind: 'pocket', x: 0, y: 0, width: 8, length: 6, depth: 1.5, through: false }),
    '8×6 mm · prof. 1.5 mm'
  );
  assert.equal(
    summarizeFeature({ id: '4', enabled: true, kind: 'boss', x: 0, y: 0, diameter: 7, height: 4 }),
    'Ø 7 · H 4 mm'
  );
  assert.equal(
    summarizeFeature({ id: '5', enabled: true, kind: 'fillet', radius: 1, edges: 'vertical' }),
    'R 1 mm · verticali'
  );
  assert.equal(
    summarizeFeature({ id: '6', enabled: true, kind: 'chamfer', distance: 0.5, edges: 'top' }),
    '0.5 mm · superiori'
  );
  assert.equal(
    summarizeFeature({ id: '7', enabled: true, kind: 'shell', thickness: 1.2, opening: '+Z' }),
    'parete 1.2 mm · +Z'
  );
  assert.equal(
    summarizeFeature({ id: '8', enabled: true, kind: 'box_cut', x: 0, y: 0, z: 0, width: 4, length: 5, height: 2 }),
    '4×5×2 mm'
  );
});

test('scale helpers validate input and handle uniform vs per-axis changes', () => {
  assert.equal(isIdentityScale([1, 1, 1]), true);
  assert.equal(isIdentityScale([1, 1.2, 1]), false);
  assert.equal(isUniformScale([2, 2, 2]), true);
  assert.equal(isUniformScale([2, 1, 2]), false);

  assert.deepEqual(applyScaleChange([1, 1, 1], 0, 1.5, true), [1.5, 1.5, 1.5]);
  assert.deepEqual(applyScaleChange([1, 1, 1], 1, 2, false), [1, 2, 1]);
  const orig = [1, 1.2, 0.8];
  assert.equal(applyScaleChange(orig, 0, 0.01, true), orig);
  assert.equal(applyScaleChange(orig, 0, NaN, false), orig);
});

test('modifier categories expose unique quick modifier kinds', () => {
  const all = MODIFIER_CATEGORIES.flatMap((c) => c.items.map((i) => i.kind));
  assert.equal(all.length, QUICK_MODIFIER_KINDS.size);
  assert.ok(QUICK_MODIFIER_KINDS.has('hole'));
  assert.ok(QUICK_MODIFIER_KINDS.has('pocket'));
  assert.ok(QUICK_MODIFIER_KINDS.has('box_add'));
  assert.ok(QUICK_MODIFIER_KINDS.has('fillet'));
  assert.ok(QUICK_MODIFIER_KINDS.has('chamfer'));
  assert.ok(QUICK_MODIFIER_KINDS.has('shell'));
});

function makeCad(overrides) {
  return {
    id: 'obj-1',
    name: 'Test',
    type: 'box',
    position: [0, 0, 5],
    rotation: [0, 0, 0],
    scale: [1, 1, 1],
    params: { width: 20, depth: 10, height: 10 },
    color: '#83b2d8',
    visible: true,
    cuts: [],
    ...overrides
  };
}

test('applyResizeToCadObject stretches box anchoring opposite face on X/Y/Z', () => {
  const b = makeCad({});
  const rx = applyResizeToCadObject(b, { axis: 0, sign: 1, deltaMm: 6, sizeBeforeMm: 20 });
  assert.equal(rx.params.width, 26);
  assert.equal(rx.position[0], 3); // -X face anchored at -10

  const ry = applyResizeToCadObject(b, { axis: 1, sign: -1, deltaMm: 4, sizeBeforeMm: 10 });
  assert.equal(ry.params.depth, 14);
  assert.equal(ry.position[1], -2); // +Y face anchored at +5

  const clamped = applyResizeToCadObject(b, { axis: 2, sign: 1, deltaMm: -50, sizeBeforeMm: 10 });
  assert.equal(clamped.params.height, 0.5);
  assert.equal(clamped.position[2], 0.25); // bottom anchored at 0
});

test('applyResizeToCadObject handles parametric rectangle, circle and polygon Z', () => {
  const rect = makeCad({
    type: 'parametric',
    params: {},
    position: [0, 0, 2],
    timeline: { profile: { kind: 'rectangle', x: 0, y: 0, width: 30, length: 20 }, height: 10, features: [] }
  });
  const rTop = applyResizeToCadObject(rect, { axis: 2, sign: 1, deltaMm: 5, sizeBeforeMm: 10 });
  assert.equal(rTop.timeline.height, 15);
  assert.equal(rTop.position[2], 2); // bottom Z=2 anchored

  const rBottom = applyResizeToCadObject(rect, { axis: 2, sign: -1, deltaMm: 4, sizeBeforeMm: 10 });
  assert.equal(rBottom.timeline.height, 14);
  assert.equal(rBottom.position[2], -2); // top Z=12 anchored

  const rX = applyResizeToCadObject(rect, { axis: 0, sign: 1, deltaMm: 8, sizeBeforeMm: 30 });
  assert.equal(rX.timeline.profile.width, 38);
  assert.equal(rX.position[0], 4);

  const circ = makeCad({
    type: 'parametric',
    params: {},
    position: [0, 0, 0],
    timeline: { profile: { kind: 'circle', x: 0, y: 0, radius: 10 }, height: 6, features: [] }
  });
  const cX = applyResizeToCadObject(circ, { axis: 0, sign: 1, deltaMm: 4, sizeBeforeMm: 20 });
  assert.equal(cX.timeline.profile.radius, 12);
  assert.equal(cX.position[0], 2);

  const poly = makeCad({
    type: 'parametric',
    params: {},
    position: [0, 0, 0],
    timeline: { profile: { kind: 'polygon', points: [[0, 0], [20, 0], [20, 10], [0, 10]] }, height: 8, features: [] }
  });
  const pZ = applyResizeToCadObject(poly, { axis: 2, sign: 1, deltaMm: 2, sizeBeforeMm: 8 });
  assert.equal(pZ.timeline.height, 10);
  const pX = applyResizeToCadObject(poly, { axis: 0, sign: 1, deltaMm: 10, sizeBeforeMm: 20 });
  assert.equal(pX.scale[0], 1.5);
  assert.equal(pX.position[0], 5);
});

test('applyResizeToCadObject handles cylinder, sphere and rotated fallback', () => {
  const cyl = makeCad({ type: 'cylinder', params: { radius: 5, height: 12 }, position: [0, 0, 6] });
  const cylR = applyResizeToCadObject(cyl, { axis: 1, sign: -1, deltaMm: 4, sizeBeforeMm: 10 });
  assert.equal(cylR.params.radius, 7);
  assert.equal(cylR.position[1], -2);

  const sph = makeCad({ type: 'sphere', params: { radius: 4 }, position: [0, 0, 4] });
  const sphZ = applyResizeToCadObject(sph, { axis: 2, sign: 1, deltaMm: 2, sizeBeforeMm: 8 });
  assert.equal(sphZ.params.radius, 5);
  assert.equal(sphZ.position[2], 5);

  const rot = makeCad({ rotation: [0, 0, Math.PI / 4], params: { width: 20, depth: 10, height: 10 }, position: [0, 0, 5] });
  const rotRes = applyResizeToCadObject(rot, { axis: 0, sign: 1, deltaMm: 5, sizeBeforeMm: 20 });
  assert.equal(rotRes.params.width, 20); // keeps geometry untouched
  assert.equal(rotRes.scale[0], 1.25);
  assert.equal(rotRes.position[0], 2.5);
});

test('getCadBoundsMm and alignCadObjects handle stack, center-xy and side-by-side', () => {
  const lower = makeCad({ params: { width: 20, depth: 10, height: 6 }, position: [0, 0, 3] });
  const upper = makeCad({ id: 'obj-2', type: 'cylinder', params: { radius: 4, height: 8 }, position: [30, -15, 4] });

  const lb = getCadBoundsMm(lower);
  const ub = getCadBoundsMm(upper);
  assert.deepEqual(lb, { width: 20, length: 10, height: 6, cx: 0, cy: 0, minZ: 0, maxZ: 6 });
  assert.deepEqual(ub, { width: 8, length: 8, height: 8, cx: 30, cy: -15, minZ: 0, maxZ: 8 });

  const stacked = alignCadObjects(lower, upper, 'stack');
  assert.deepEqual(stacked.position, [0, 0, 10]); // minZ=6 => centerZ=10

  const centered = alignCadObjects(lower, upper, 'center-xy');
  assert.deepEqual(centered.position, [0, 0, 4]);

  const side = alignCadObjects(lower, upper, 'side-by-side');
  assert.equal(side.position[0], 22); // 10 + 8 gap + 4
  assert.equal(side.position[1], 0);
  assert.equal(side.position[2], 4); // minZ aligned with lower.minZ=0
});

test('validateJointFit catches screenshot case and suggestJointSettings proposes safe fit', () => {
  const block = makeCad({ params: { width: 5, depth: 5, height: 3 }, position: [0, 0, 1.5] });
  const cyl = makeCad({ id: 'obj-2', type: 'cylinder', params: { radius: 2, height: 4 }, position: [20, 0, 2] });

  const warn = validateJointFit(block, cyl, {
    kind: 'trapezoid',
    width: 7.4,
    length: 5,
    diameter: 3,
    depth: 3,
    clearance: 0.25
  });
  assert.ok(warn && warn.includes('4 × 4 × 3 mm'));
  assert.ok(warn.includes('Adatta misure'));

  const suggested = suggestJointSettings(block, cyl, 'trapezoid');
  assert.ok(suggested.width <= 4);
  assert.ok(suggested.length <= 4);
  assert.ok(suggested.depth < 3);
  assert.equal(suggested.count, 1);

  const okWarn = validateJointFit(block, cyl, {
    kind: 'trapezoid',
    width: suggested.width,
    length: suggested.length,
    diameter: suggested.diameter,
    depth: suggested.depth,
    clearance: 0.25
  });
  assert.equal(okWarn, null);
});

test('adjustTimelineFeaturesOnResize supports fixed, edge and proportional modes', () => {
  const { adjustTimelineFeaturesOnResize } = require('../.test-build-graph/editor/inspectorHelpers.js');
  const tl = {
    profile: { kind: 'rectangle', x: 0, y: 0, width: 50, length: 40 },
    height: 20,
    features: [
      { id: 'h1', enabled: true, kind: 'hole', face: '+Z', x: 20, y: 15, diameter: 4, through: true, depth: 2 }
    ]
  };
  assert.equal(adjustTimelineFeaturesOnResize(tl, 0, 50, 70, 'fixed').features[0].x, 20);
  // 5 mm from +25 edge -> stays 5 mm from +35 edge => x = 30
  assert.equal(adjustTimelineFeaturesOnResize(tl, 0, 50, 70, 'edge').features[0].x, 30);
  // proportional: 20 * 70 / 50 = 28
  assert.equal(adjustTimelineFeaturesOnResize(tl, 0, 50, 70, 'proportional').features[0].x, 28);
});

test('cadTypeLabel names the kit of track_part objects (castle vs track)', () => {
  assert.equal(cadTypeLabel('track_part', 'castle_layout'), 'Castello');
  assert.equal(cadTypeLabel('track_part', 'track_layout'), 'Pista');
  assert.equal(cadTypeLabel('track_part', 'modular_track'), 'Pista');
  assert.equal(cadTypeLabel('track_part'), 'Pezzo del kit');
});
