const test = require('node:test');
const assert = require('node:assert/strict');
const {
  groupCadObjects,
  explodeGroupObjects,
  reassembleGroupObjects,
  isGroupExploded
} = require('../.test-build-graph/editor/groupHelpers.js');

function makeNest() {
  return [
    {
      id: 'n1', name: 'Modulo · corpo', type: 'parametric', params: {},
      position: [0, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1], color: '#456780', visible: true, cuts: [],
      mechanical_group: 'g-nest', mechanical_role: 'body', mechanical_recipe: { kind: 'modular_nest' }
    },
    {
      id: 'n2', name: 'Modulo · coperchio', type: 'parametric', params: {},
      position: [0, 0, 26], rotation: [0, 0, 0], scale: [1, 1, 1], color: '#d5e0e5', visible: true, cuts: [],
      mechanical_group: 'g-nest', mechanical_role: 'lid', mechanical_recipe: { kind: 'modular_nest' }
    },
    {
      id: 'solo', name: 'Blocco', type: 'box', params: {},
      position: [50, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1], color: '#83b2d8', visible: true, cuts: []
    }
  ];
}

test('groupCadObjects groups multi-part mechanical objects and keeps standalone items', () => {
  const entries = groupCadObjects(makeNest(), ['n1', 'n2']);
  assert.equal(entries.length, 2);
  assert.equal(entries[0].kind, 'group');
  assert.equal(entries[0].label, 'Formicaio modulare');
  assert.equal(entries[0].parts.length, 2);
  assert.equal(entries[0].allPrintable, true);
  assert.equal(entries[1].kind, 'single');
  assert.equal(entries[1].obj.id, 'solo');
});

test('explodeGroupObjects and reassembleGroupObjects roundtrip cleanly', () => {
  const initial = makeNest();
  assert.equal(isGroupExploded(initial.slice(0, 2)), false);

  const exploded = explodeGroupObjects(initial, 'mech:g-nest');
  assert.equal(isGroupExploded(exploded.slice(0, 2)), true);
  assert.ok(exploded[1].position[2] > initial[1].position[2] + 10);
  // Standalone object untouched
  assert.deepEqual(exploded[2].position, [50, 0, 0]);

  const reassembled = reassembleGroupObjects(exploded, 'mech:g-nest');
  assert.equal(isGroupExploded(reassembled.slice(0, 2)), false);
  assert.deepEqual(reassembled[0].position, [0, 0, 0]);
  assert.deepEqual(reassembled[1].position, [0, 0, 26]);
});
