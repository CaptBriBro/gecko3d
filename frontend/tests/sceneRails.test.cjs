const { test } = require('node:test');
const assert = require('node:assert/strict');
const R = require('../.test-build-graph/editor/sceneRails.js');

const obj = (id, group, recipe, more = {}) => ({ id, name: id, cuts: [], visible: true, mechanical_group: group, mechanical_recipe: recipe, position: [0, 0, 0], rotation: [0, 0, 0], ...more });
const hill = { kind: 'scenery', element: 'hill', layout: 'assembly', rail: { who: 'ground' }, rails: [] };
const oval = { kind: 'track_layout', family: 'train', layout: 'assembly', items: [{ piece: 'straight_240' }], elevation: 40 };

test('nothing to ask without both a track and a ground', () => {
  assert.equal(R.railsRequest({ cad_objects: [obj('a', 'h', hill)] }), null);
  assert.equal(R.railsRequest({ cad_objects: [obj('b', 't', oval)] }), null);
  // a track taken away: the hill must close again
  assert.ok(R.railsRequest({ cad_objects: [obj('a', 'h', { ...hill, rails: [{ group: 't' }] })] }));
});

test('the pose of a moved and turned hill, and of a raised track', () => {
  const a = obj('a', 'h', hill, { mechanical_role: 'scenery_ground', recipe_position: [10, 0, 0], position: [100, 60, 5], rotation: [0, 0, Math.PI / 2] });
  const b = obj('b', 't', oval, { position: [7, 8, 40] });
  const r = R.railsRequest({ cad_objects: [a, b] });
  assert.deepEqual(r.grounds[0].at, [100, 50, 5, 90]);
  assert.deepEqual(r.tracks[0].at, [7, 8, 0, 0]);
});

test('a single piece of track counts as a circuit of one', () => {
  const one = { kind: 'modular_track', family: 'train', layout: 'assembly', piece: 'straight_240', options: {}, elevation: 0 };
  const r = R.railsRequest({ cad_objects: [obj('a', 'h', hill), obj('b', 't', one)] });
  assert.equal(r.tracks[0].command.kind, 'track_layout');
  assert.equal(r.tracks[0].command.items[0].piece, 'straight_240');
  assert.ok(!('piece' in r.tracks[0].command));
});

test('regenerated groups take the place of the old ones, the rest stays', () => {
  const scene = [obj('x', undefined, undefined), obj('a', 'h', hill), obj('a2', 'h', hill), obj('b', 't', oval)];
  let n = 0;
  const out = R.swapGroups(scene, new Map([['mech:h', [obj('n1', 'zz', hill), obj('n2', 'zz', hill, { cuts: ['n1'] }), obj('n3', 'zz', hill)]]]), () => `new${++n}`);
  assert.deepEqual(out.map((o) => o.id), ['x', 'new1', 'new2', 'new3', 'b']);
  assert.ok(out.slice(1, 4).every((o) => o.mechanical_group === 'h'));
  assert.deepEqual(out[2].cuts, ['new1']);
});

test('only hills and loose rocks adapt, unless told not to', () => {
  assert.ok(R.adaptsToRails(hill));
  assert.ok(R.adaptsToRails({ ...hill, element: 'prop', prop: { piece: 'rocks' } }));
  assert.ok(!R.adaptsToRails({ ...hill, element: 'prop', prop: { piece: 'torii' } }));
  assert.ok(!R.adaptsToRails({ ...hill, rail: { who: 'none' } }));
  const r = R.withWho({ grounds: [{ group: 'a', command: hill }, { group: 'b', command: hill }], tracks: [] }, 'track', ['a']);
  assert.deepEqual(r.grounds.map((g) => g.command.rail.who), ['track', 'ground']);
});
