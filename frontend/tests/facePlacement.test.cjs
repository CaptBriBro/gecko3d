const test = require('node:test');
const assert = require('node:assert/strict');
const {
  getTimelineBounds,
  getFaceFrame,
  computeFeatureMargins,
  snapFaceCenterOnRim,
  getSymmetricPositions,
  applyEdgeMargin,
  getFloorInsetAt,
  referenceToFaceLocal,
  faceLocalToReference
} = require('../.test-build-graph/editor/facePlacement.js');

const shelledTimeline = {
  profile: { kind: 'rectangle', x: 0, y: 0, width: 51.5, length: 50 },
  height: 20,
  features: [
    { id: 's1', enabled: true, kind: 'shell', thickness: 4, opening: '+Z' }
  ]
};

test('getFaceFrame computes exact dimensions for all 6 faces', () => {
  const b = getTimelineBounds(shelledTimeline);
  const top = getFaceFrame(b, '+Z');
  assert.equal(top.width, 51.5);
  assert.equal(top.height, 50);
  assert.equal(top.depthSpan, 20);
  assert.equal(top.isShellOpening, true);
  assert.ok(top.cavityRect);
  assert.equal(top.cavityRect.uMin, -21.75);
  assert.equal(top.cavityRect.uMax, 21.75);

  const right = getFaceFrame(b, '+X');
  assert.equal(right.width, 50);
  assert.equal(right.height, 20);
  assert.equal(right.depthSpan, 51.5);
  assert.equal(right.isShellOpening, false);
  assert.equal(right.origin[0], 25.75);
  assert.equal(right.origin[2], 10);
});

test('computeFeatureMargins detects cavity vs rim vs wall fits', () => {
  const b = getTimelineBounds(shelledTimeline);
  const top = getFaceFrame(b, '+Z');

  // Inside cavity (depth 2 doesn't reach floor)
  const inCavity = computeFeatureMargins(top, {
    id: 'p1', enabled: true, kind: 'pocket', face: '+Z', x: 10, y: 0, width: 8, length: 10, depth: 2, through: false
  });
  assert.equal(inCavity.status, 'cavity');
  assert.equal(inCavity.insideCavity, true);

  // Through hole inside cavity cuts floor -> ok
  const throughCavity = computeFeatureMargins(top, {
    id: 'p2', enabled: true, kind: 'pocket', face: '+Z', x: 10, y: 0, width: 8, length: 10, depth: 2, through: true
  });
  assert.equal(throughCavity.status, 'ok');

  // Snapped on right rim -> overlapsRim
  const rimPos = snapFaceCenterOnRim(top, {
    id: 'p3', enabled: true, kind: 'pocket', face: '+Z', x: 0, y: 0, width: 4, length: 10, depth: 2, through: false
  }, 'right');
  const onRim = computeFeatureMargins(top, {
    id: 'p3', enabled: true, kind: 'pocket', face: '+Z', x: rimPos.x, y: rimPos.y, width: 4, length: 10, depth: 2, through: false
  });
  assert.equal(onRim.status, 'rim');
  assert.equal(onRim.fitsOuter, true);

  // On +X wall -> ok with exact margins
  const wall = getFaceFrame(b, '+X');
  const onWall = computeFeatureMargins(wall, {
    id: 'p4', enabled: true, kind: 'pocket', face: '+X', x: 0, y: 0, width: 8, length: 10, depth: 2, through: false
  });
  assert.equal(onWall.status, 'ok');
  assert.equal(onWall.left, 21);
  assert.equal(onWall.right, 21);
  assert.equal(onWall.bottom, 5);
  assert.equal(onWall.top, 5);
});

test('getSymmetricPositions and applyEdgeMargin compute exact corner symmetry', () => {
  assert.deepEqual(getSymmetricPositions(10, 6, false, false), [[10, 6]]);
  assert.deepEqual(getSymmetricPositions(10, 6, true, false), [[10, 6], [-10, 6]]);
  assert.deepEqual(getSymmetricPositions(10, 6, false, true), [[10, 6], [10, -6]]);
  assert.deepEqual(getSymmetricPositions(10, 6, true, true), [[10, 6], [10, -6], [-10, 6], [-10, -6]]);
  // Center deduplication
  assert.deepEqual(getSymmetricPositions(0, 6, true, true), [[0, 6], [0, -6]]);
  assert.deepEqual(getSymmetricPositions(0, 0, true, true), [[0, 0]]);

  const b = getTimelineBounds(shelledTimeline);
  const top = getFaceFrame(b, '+Z'); // xlen=51.5, xmin=-25.75, xmax=25.75
  const f = { id: 'h', enabled: true, kind: 'hole', face: '+Z', x: 0, y: 0, diameter: 4, depth: 2, through: true };
  const movedLeft = applyEdgeMargin(top, f, 'left', 5);
  assert.equal(movedLeft.x, -18.75); // -25.75 + 5 + 2
  const m = computeFeatureMargins(top, { ...f, x: movedLeft.x });
  assert.equal(m.left, 5);
  const movedRight = applyEdgeMargin(top, f, 'right', 5);
  assert.equal(movedRight.x, 18.75);
});

test('explicit-depth shell reports solid floor inset and roundtrips face_joint refs', () => {
  const blindShell = {
    profile: { kind: 'rectangle', x: 0, y: 0, width: 57.5, length: 55 },
    height: 17,
    features: [{ id: 's1', enabled: true, kind: 'shell', thickness: 1, opening: '+Z', depth: 5 }]
  };
  const b = getTimelineBounds(blindShell);
  const top = getFaceFrame(b, '+Z');
  assert.equal(top.cavityDepth, 5);
  assert.equal(getFloorInsetAt(top, b.shell, 0, 0), 5);
  assert.equal(getFloorInsetAt(top, b.shell, 28.5, 0), 0); // on rim

  const inside = computeFeatureMargins(top, {
    id: 'h1', enabled: true, kind: 'hole', face: '+Z', x: 0, y: 0, diameter: 6, depth: 3, through: false
  });
  assert.equal(inside.status, 'ok');
  assert.match(inside.message, /fondo svuotato/i);

  const ref = faceLocalToReference(b, '+X', 4, -2);
  assert.equal(ref.anchor, null);
  assert.deepEqual(ref.normal, [1, 0, 0]);
  const back = referenceToFaceLocal(b, ref);
  assert.equal(back.face, '+X');
  assert.equal(back.x, 4);
  assert.equal(back.y, -2);

  // Side face (+X) cavity dashed box stops at blind shell depth (Z=12 => v = +3.5, vMax = +8.5)
  const side = getFaceFrame(b, '+X');
  assert.ok(side.cavityRect);
  assert.equal(side.cavityRect.vMax, 8.5);
  assert.equal(side.cavityRect.vMin, 3.5);
});
