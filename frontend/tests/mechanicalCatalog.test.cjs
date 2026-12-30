const test = require('node:test');
const assert = require('node:assert/strict');
const {
  MECHANICAL_CATEGORIES,
  MECHANICAL_ITEMS,
  getMechanicalCategory,
  getMechanicalItem,
  getItemsByCategory,
  getDefaultKindForCategory
} = require('../.test-build-graph/editor/mechanicalCatalog.js');

test('all 24 mechanical kinds are categorized uniquely into single, combined, or modifier', () => {
  assert.deepEqual(
    MECHANICAL_CATEGORIES.map((c) => c.id),
    ['single', 'combined', 'modifier']
  );
  assert.equal(MECHANICAL_ITEMS.length, 24);
  const seen = new Set();
  for (const item of MECHANICAL_ITEMS) {
    assert.ok(!seen.has(item.kind), `Duplicate kind ${item.kind}`);
    seen.add(item.kind);
    assert.ok(['single', 'combined', 'modifier'].includes(item.category));
    assert.ok(item.label.trim().length > 0);
  }
});

test('ant nests (formicai) are classified as combined objects', () => {
  assert.equal(getMechanicalCategory('modular_nest'), 'combined');
  assert.equal(getMechanicalCategory('tower_nest'), 'combined');
  assert.equal(getMechanicalCategory('modular_outworld'), 'combined');
  assert.equal(getMechanicalCategory('iris'), 'combined');
  assert.equal(getMechanicalCategory('box_closure'), 'combined');
});

test('modifiers operating on existing scene objects are classified as modifier', () => {
  assert.equal(getMechanicalCategory('split'), 'modifier');
  assert.equal(getMechanicalCategory('fastener'), 'modifier');
  assert.equal(getMechanicalCategory('mount_hatch'), 'modifier');
  assert.equal(getMechanicalCategory('couple_boxes'), 'modifier');
  assert.equal(getItemsByCategory('modifier').length, 4);
});

test('standalone parts are classified as single objects', () => {
  assert.equal(getMechanicalCategory('gear'), 'single');
  assert.equal(getMechanicalCategory('motor_mount'), 'single');
  assert.equal(getMechanicalCategory('port_plug'), 'single');
  assert.equal(getMechanicalCategory('tube_adapter'), 'single');
  assert.equal(getMechanicalCategory('test_tube_holder'), 'single');
  assert.equal(getItemsByCategory('single').length, 11);
  assert.equal(getItemsByCategory('combined').length, 9);
});

test('helpers return sensible defaults and metadata', () => {
  assert.equal(getDefaultKindForCategory('single'), 'gear');
  assert.equal(getDefaultKindForCategory('combined'), 'iris');
  assert.equal(getDefaultKindForCategory('modifier'), 'split');
  assert.equal(getMechanicalItem('iris').label, 'Iride (kit meccanico)');
});
