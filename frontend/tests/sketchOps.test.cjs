const test = require('node:test');
const assert = require('node:assert/strict');
const {
  combineProfiles,
  offsetProfile,
  chamferProfileCorners,
  roundProfileCorners,
  mirrorProfile,
  scaleProfile
} = require('../.test-build-graph/editor/sketchOps.js');

const rect = { kind: 'rectangle', x: 0, y: 0, width: 30, length: 20 };

test('offsetProfile expands and shrinks rectangles and circles cleanly', () => {
  const exp = offsetProfile(rect, 2);
  assert.equal(exp.ok, true);
  assert.equal(exp.profile.width, 34);
  assert.equal(exp.profile.length, 24);

  const shr = offsetProfile(rect, -3);
  assert.equal(shr.ok, true);
  assert.equal(shr.profile.width, 24);
  assert.equal(shr.profile.length, 14);

  const bad = offsetProfile(rect, -12);
  assert.equal(bad.ok, false);

  const circ = offsetProfile({ kind: 'circle', x: 0, y: 0, radius: 10 }, 2.5);
  assert.equal(circ.ok, true);
  assert.equal(circ.profile.radius, 12.5);
});

test('offsetProfile offsets polygons outward and inward', () => {
  const poly = { kind: 'polygon', points: [[-10, -10], [10, -10], [10, 10], [-10, 10]] };
  const exp = offsetProfile(poly, 2);
  assert.equal(exp.ok, true);
  const xs = exp.profile.points.map((p) => p[0]);
  assert.equal(Math.min(...xs), -12);
  assert.equal(Math.max(...xs), 12);
});

test('roundProfileCorners and chamferProfileCorners produce valid polygons', () => {
  const ch = chamferProfileCorners(rect, 2);
  assert.equal(ch.ok, true);
  assert.equal(ch.profile.kind, 'polygon');
  assert.equal(ch.profile.points.length, 8);

  const rd = roundProfileCorners(rect, 3, 4);
  assert.equal(rd.ok, true);
  assert.equal(rd.profile.kind, 'polygon');
  assert.ok(rd.profile.points.length >= 16);
});

test('combineProfiles union merges overlapping rectangles without erasing the first', () => {
  const other = { kind: 'rectangle', x: 15, y: 0, width: 20, length: 10 };
  const res = combineProfiles(rect, other, 'union');
  assert.equal(res.ok, true);
  assert.equal(res.profile.kind, 'polygon');
  const xs = res.profile.points.map((p) => p[0]);
  assert.equal(Math.min(...xs), -15);
  assert.equal(Math.max(...xs), 25);
});

test('combineProfiles cut creates mixed hole when strictly inside and notch when overlapping edge', () => {
  const hole = { kind: 'circle', x: 0, y: 0, radius: 4 };
  const inner = combineProfiles(rect, hole, 'cut');
  assert.equal(inner.ok, true);
  assert.equal(inner.profile.kind, 'mixed');
  assert.equal(inner.profile.holes.length, 1);
  assert.equal(inner.profile.holes[0][0].kind, 'circle');

  const edgeCut = { kind: 'rectangle', x: 15, y: 0, width: 10, length: 8 };
  const notch = combineProfiles(rect, edgeCut, 'cut');
  assert.equal(notch.ok, true);
  assert.equal(notch.profile.kind, 'polygon');
  assert.ok(notch.profile.points.length >= 6);
});

test('combineProfiles warns when shapes are disjoint', () => {
  const far = { kind: 'rectangle', x: 100, y: 100, width: 10, length: 10 };
  const u = combineProfiles(rect, far, 'union');
  assert.equal(u.ok, false);
  const c = combineProfiles(rect, far, 'cut');
  assert.equal(c.ok, false);
});

test('mirrorProfile and scaleProfile work cleanly', () => {
  const poly = { kind: 'polygon', points: [[0, 0], [10, 0], [0, 10]] };
  const mir = mirrorProfile(poly, 'x');
  assert.equal(mir.points.length, 3);
  const sc = scaleProfile(rect, 1.5);
  assert.equal(sc.ok, true);
  assert.equal(sc.profile.width, 45);
});
