const assert = require('node:assert/strict');
const test = require('node:test');

const { generateScenePython, generateSceneJson } = require('../.test-build-graph/editor/sceneCodegen.js');
const { createHistory, pushHistory, undoHistory, redoHistory } = require('../.test-build-graph/editor/studioHistory.js');

const sampleProject = {
  id: 'p1',
  name: 'Scatola Test',
  revision: 1,
  method: 'jumper',
  components: [],
  instances: [{ id: 'i1', component_id: 'c1', label: 'U1 · ESP32', x: 10, y: -5, rotation: 90, elevation: 0 }],
  nets: [],
  enclosure: { clearance: 2, wall: 2, floor: 2, headroom: 5, support: 2, lid: 2 },
  cad_objects: [
    {
      id: 'b1',
      name: 'Base',
      type: 'box',
      position: [0, 0, 1.5],
      rotation: [0, 0, 0],
      scale: [1, 1, 1],
      params: { width: 40, depth: 30, height: 3 },
      color: '#5599cc',
      visible: true,
      cuts: ['c1']
    },
    {
      id: 'c1',
      name: 'Foro',
      type: 'cylinder',
      position: [0, 0, 1.5],
      rotation: [0, 0, 0.5],
      scale: [1, 1, 1],
      params: { radius: 2, height: 6 },
      color: '#83b2d8',
      visible: false,
      cuts: []
    },
    {
      id: 's1',
      name: 'Cupola',
      type: 'sphere',
      position: [10, 0, 2],
      rotation: [0, 0, 0],
      scale: [1, 2, 1],
      params: { radius: 3 },
      color: '#83b2d8',
      visible: true,
      cuts: []
    },
    {
      id: 'k1',
      name: 'Punta',
      type: 'cone',
      position: [-10, 0, 2],
      rotation: [0, 0, 0],
      scale: [1, 1, 1],
      params: { radius: 2, height: 5 },
      color: '#83b2d8',
      visible: true,
      cuts: []
    },
    {
      id: 'par1',
      name: 'Piastra',
      type: 'parametric',
      position: [0, 25, 0],
      rotation: [0, 0, 0],
      scale: [1, 1, 1],
      params: {},
      color: '#83b2d8',
      visible: true,
      cuts: [],
      timeline: {
        profile: { kind: 'rectangle', x: 0, y: 0, width: 50, length: 30 },
        height: 4,
        features: [
          { id: 'f1', enabled: true, kind: 'hole', x: 0, y: 0, diameter: 3.2, through: true, depth: 2 },
          { id: 'f2', enabled: false, kind: 'pocket', x: 5, y: 0, width: 6, length: 6, through: false, depth: 1 },
          { id: 'f3', enabled: true, kind: 'fillet', radius: 1, edges: 'vertical' }
        ]
      }
    }
  ]
};

test('generateScenePython outputs validForma bpy script for primitives, parametric features, cuts, and electronics comment', () => {
  const py = generateScenePython(sampleProject);
  assert.ok(py.includes('import bpy'));
  assert.ok(py.includes('cad.clear()'));
  assert.ok(py.includes('obj_1 = cad.box(40, 30, 3, location=(0, 0, 1.5), name="Base")'));
  assert.ok(py.includes('cad.color(obj_1, "#5599cc")'));
  assert.ok(py.includes('primitive_cylinder_add(radius=2, depth=6'));
  assert.ok(py.includes('obj_2.rotation_euler = (0, 0, 0.5)'));
  assert.ok(py.includes('obj_2.hide_set(True)'));
  assert.ok(py.includes('primitive_uv_sphere_add(radius=3'));
  assert.ok(py.includes('obj_3.scale = (1, 2, 1)'));
  assert.ok(py.includes('primitive_cone_add(radius1=2, depth=5'));
  assert.ok(py.includes('obj_5 = cad.parametric('));
  assert.ok(py.includes('"kind": "hole"'));
  assert.ok(py.includes('"kind": "fillet"'));
  assert.ok(!py.includes('"kind": "pocket"')); // disabled feature excluded
  assert.ok(py.includes('cad.subtract(obj_1, obj_2)'));
  assert.ok(py.includes('# - U1 · ESP32: x=10 mm, y=-5 mm, z=0 mm, rot=90°'));
});

test('generateSceneJson outputs parseable snapshot', () => {
  const parsed = JSON.parse(generateSceneJson(sampleProject));
  assert.equal(parsed.name, 'Scatola Test');
  assert.equal(parsed.cad_objects.length, 5);
  assert.equal(parsed.instances.length, 1);
});

test('studioHistory supports push, undo, redo, maxSize cap, and future reset', () => {
  let h = createHistory(2);
  let current = { v: 0 };

  h = pushHistory(h, current);
  current = { v: 1 };
  h = pushHistory(h, current);
  current = { v: 2 };
  h = pushHistory(h, current);
  current = { v: 3 };
  assert.equal(h.past.length, 2); // capped

  const u1 = undoHistory(h, current);
  assert.deepEqual(u1.value, { v: 2 });
  h = u1.history;
  current = u1.value;

  const u2 = undoHistory(h, current);
  assert.deepEqual(u2.value, { v: 1 });
  h = u2.history;
  current = u2.value;

  const u3 = undoHistory(h, current);
  assert.equal(u3.value, null);

  const r1 = redoHistory(h, current);
  assert.deepEqual(r1.value, { v: 2 });
  h = r1.history;
  current = r1.value;

  // Pushing new state clears redo stack
  h = pushHistory(h, current);
  assert.equal(h.future.length, 0);
});
