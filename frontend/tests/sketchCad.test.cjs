const test = require('node:test');
const assert = require('node:assert/strict');
const {
  computeFitView,
  zoomViewAt,
  adaptiveGridSteps,
  snapPoint,
  regularPolygon,
  lShapePolygon,
  translateProfile,
  centerProfile,
  rotateProfile90,
  resizeRectangleHandle,
  updatePolygonVertex,
  insertPolygonMidpoint,
  removePolygonVertex,
  profileMetrics
} = require('../.test-build-graph/editor/sketchCad.js');

test('computeFitView frames small rectangle properly instead of ±25mm', () => {
  const rect = { kind: 'rectangle', x: 1, y: 2, width: 2, length: 3.5 };
  const v = computeFitView(rect, 1.45);
  assert.equal(v.cx, 1);
  assert.equal(v.cy, 2);
  assert.ok(v.halfW < 5 && v.halfW >= 2.2);
});

test('zoomViewAt keeps cursor world point stationary and clamps bounds', () => {
  const v = { cx: 0, cy: 0, halfW: 20, halfH: 10 };
  const wx = 8;
  const wy = -4;
  const z = zoomViewAt(v, wx, wy, 0.5);
  assert.equal(z.halfW, 10);
  assert.equal(z.halfH, 5);
  // Relative position of cursor remains the same fraction of view
  assert.equal((wx - z.cx) / z.halfW, (wx - v.cx) / v.halfW);
  assert.equal((wy - z.cy) / z.halfH, (wy - v.cy) / v.halfH);

  assert.equal(zoomViewAt(v, 0, 0, 0.001).halfW, 0.5);
  assert.equal(zoomViewAt(v, 0, 0, 1000).halfW, 2000);
});

test('adaptiveGridSteps and snapPoint behave predictably', () => {
  assert.deepEqual(adaptiveGridSteps(2), { minor: 0.1, major: 0.5 });
  assert.deepEqual(adaptiveGridSteps(20), { minor: 1, major: 5 });
  assert.deepEqual(snapPoint(1.26, -2.74, 0.5, true), [1.5, -2.5]);
  assert.deepEqual(snapPoint(1.26, -2.74, 0.5, false), [1.26, -2.74]);
});

test('shape generators, transforms and vertex edits work immutably', () => {
  const hex = regularPolygon(6, 10);
  assert.equal(hex.length, 6);
  const l = lShapePolygon(30, 20, 8);
  assert.equal(l.length, 6);

  const rect = { kind: 'rectangle', x: 5, y: -3, width: 20, length: 10 };
  assert.deepEqual(translateProfile(rect, 2, 3), { kind: 'rectangle', x: 7, y: 0, width: 20, length: 10 });
  assert.deepEqual(centerProfile(rect), { kind: 'rectangle', x: 0, y: 0, width: 20, length: 10 });
  assert.deepEqual(rotateProfile90(rect), { kind: 'rectangle', x: 5, y: -3, width: 10, length: 20 });

  const resized = resizeRectangleHandle({ kind: 'rectangle', x: 0, y: 0, width: 20, length: 10 }, 'e', 16, 0);
  assert.deepEqual(resized, { kind: 'rectangle', x: 3, y: 0, width: 26, length: 10 });

  const poly = { kind: 'polygon', points: [[0, 0], [10, 0], [10, 10]] };
  assert.deepEqual(updatePolygonVertex(poly, 1, [12, 2]).points[1], [12, 2]);
  const added = insertPolygonMidpoint(poly, 0);
  assert.equal(added.points.length, 4);
  assert.deepEqual(added.points[1], [5, 0]);
  assert.equal(removePolygonVertex(poly, 0).points.length, 3); // cannot drop below 3
  assert.equal(removePolygonVertex(added, 1).points.length, 3);
});

test('profileMetrics computes exact area and perimeter', () => {
  assert.deepEqual(profileMetrics({ kind: 'rectangle', x: 0, y: 0, width: 2, length: 3.5 }), {
    width: 2,
    length: 3.5,
    area: 7,
    perimeter: 11
  });
  const cm = profileMetrics({ kind: 'circle', x: 0, y: 0, radius: 10 });
  assert.equal(cm.width, 20);
  assert.ok(Math.abs(cm.area - Math.PI * 100) < 0.01);

  const pm = profileMetrics({ kind: 'polygon', points: [[0, 0], [10, 0], [10, 5], [0, 5]] });
  assert.deepEqual(pm, { width: 10, length: 5, area: 50, perimeter: 30 });
});
