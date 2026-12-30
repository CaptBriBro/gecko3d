const test = require('node:test');
const assert = require('node:assert/strict');
const { computeSnapOffset, DEFAULT_SNAP_OPTIONS, shiftAabb } = require('../.test-build-graph/editor/snap3d.js');

test('computeSnapOffset handles face contact, align, center, floor Z=0, and grid', () => {
  const target = { min: [0, 0, 0], max: [20, 20, 10] };

  // Face contact: moving.min.x = 21.1 -> snaps to target.max.x = 20 (-1.1 mm)
  const nearContact = { min: [21.1, 0, 0], max: [31.1, 20, 10] };
  const opts = { ...DEFAULT_SNAP_OPTIONS, enabled: true };
  const rContact = computeSnapOffset(nearContact, [target], opts, true);
  assert.ok(Math.abs(rContact.offset[0] - (-1.1)) < 1e-6);
  assert.match(rContact.summary, /Contatto X/);

  // Center align + floor contact: moving center X=10.8 -> target center X=10 (-0.8); minZ=0.9 -> 0 (-0.9)
  const nearCenter = { min: [5.8, 30, 0.9], max: [15.8, 40, 10.9] };
  const rCenter = computeSnapOffset(nearCenter, [target], opts, true);
  assert.ok(Math.abs(rCenter.offset[0] - (-0.8)) < 1e-6);
  assert.ok(Math.abs(rCenter.offset[2] - (-0.9)) < 1e-6);
  assert.match(rCenter.summary, /Centro X/);
  assert.match(rCenter.summary, /Piano Z=0/);

  // Edge align when center/contact are far away
  const nearEdge = { min: [0.7, 40, 0], max: [14.7, 50, 8] };
  const rAlign = computeSnapOffset(nearEdge, [target], { ...opts, center: false }, true);
  assert.ok(Math.abs(rAlign.offset[0] - (-0.7)) < 1e-6);
  assert.match(rAlign.summary, /Allinea X/);

  // Grid fallback when no object target is nearby
  const farAway = { min: [50.3, 50.6, 5.2], max: [60.3, 60.6, 15.2] };
  const rGrid = computeSnapOffset(farAway, [target], { ...opts, grid: true, gridStep: 1 }, true);
  const snapped = shiftAabb(farAway, rGrid.offset);
  assert.ok(Math.abs(((snapped.min[0] + snapped.max[0]) / 2) - 55) < 1e-6);
  assert.ok(Math.abs(((snapped.min[1] + snapped.max[1]) / 2) - 56) < 1e-6);
});
