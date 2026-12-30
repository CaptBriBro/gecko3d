const assert = require('node:assert/strict');
const test = require('node:test');

const {
  STUDIO_MENUS,
  TOOL_META,
  WIDE_TOOLS,
  FACE_PICK_TOOLS,
  createPrimitiveObject,
  validateCadPatch,
  validateCadRemove,
  validateCadCut,
  resolveEntityId,
  convertPrimitiveToParametric,
  appendModifierToCadObject,
  createBooleanHoleForObject,
  removeElectronicInstance,
  duplicateCadObject,
  objectHasCoupling,
  repairDuplicateCouplings,
  removeCadObjectWithCouplings,
  preparePartsForScene,
  appendHolePresetToCadObject,
  nextTransparencyOpacity
} = require('../.test-build-graph/editor/studioMenu.js');
const {
  createHistory,
  pushHistory,
  undoHistory,
  redoHistory
} = require('../.test-build-graph/editor/studioHistory.js');

test('STUDIO_MENUS defines 11 complete menus without duplicate items per menu', () => {
  assert.equal(STUDIO_MENUS.length, 11);
  const expectedIds = ['project', 'tracks', 'scenery', 'castles', 'habitats', 'robots', 'electronics', 'parts', 'tripo', 'edit', 'view'];
  assert.deepEqual(STUDIO_MENUS.map((m) => m.id), expectedIds);

  const referencedTools = new Set();
  for (const menu of STUDIO_MENUS) {
    const seen = new Set();
    assert.ok(menu.items.length > 0, `Menu ${menu.id} must not be empty`);
    for (const item of menu.items) {
      if (item.kind === 'separator' || item.kind === 'heading') continue;
      const key = `${item.kind}:${item.id}`;
      assert.ok(!seen.has(key), `Duplicate item ${key} in menu ${menu.id}`);
      seen.add(key);
      if (item.kind === 'tool') {
        assert.ok(TOOL_META[item.id], `Missing TOOL_META for ${item.id}`);
        referencedTools.add(item.id);
      }
    }
  }

  for (const toolId of Object.keys(TOOL_META)) {
    assert.ok(referencedTools.has(toolId), `Tool ${toolId} is not reachable from any menu`);
  }
  for (const wideId of WIDE_TOOLS) {
    assert.ok(TOOL_META[wideId], `Wide tool ${wideId} missing from TOOL_META`);
  }
  for (const faceId of FACE_PICK_TOOLS) {
    assert.ok(TOOL_META[faceId], `Face pick tool ${faceId} missing from TOOL_META`);
  }
});

test('createPrimitiveObject builds valid default solids', () => {
  const box = createPrimitiveObject('box', 'b1');
  assert.equal(box.id, 'b1');
  assert.equal(box.type, 'box');
  assert.deepEqual(box.params, { width: 5, depth: 5, height: 3 });
  assert.deepEqual(box.position, [0, 0, 1.5]);

  const sphere = createPrimitiveObject('sphere', 's1');
  assert.deepEqual(sphere.params, { radius: 2 });
  assert.deepEqual(sphere.position, [0, 0, 2]);

  const cyl = createPrimitiveObject('cylinder', 'c1');
  assert.deepEqual(cyl.params, { radius: 2, height: 4 });
  assert.deepEqual(cyl.position, [0, 0, 2]);

  const cone = createPrimitiveObject('cone', 'k1');
  assert.deepEqual(cone.params, { radius: 2, height: 4 });
  assert.deepEqual(cone.position, [0, 0, 2]);
});

test('validateCadPatch blocks protected coupling pin and face part transforms', () => {
  const normal = createPrimitiveObject('box', 'n1');
  assert.equal(validateCadPatch(normal, { position: [1, 2, 3] }), null);
  assert.ok(validateCadPatch(undefined, { visible: false }));

  const pin = { ...normal, coupling_pin: 'pair-1' };
  assert.ok(validateCadPatch(pin, { position: [1, 0, 0] }));
  assert.ok(validateCadPatch(pin, { params: { width: 10 } }));
  assert.equal(validateCadPatch(pin, { visible: false }), null);

  const facePart = {
    ...normal,
    face_part_recipe: { host_id: 'h1' }
  };
  assert.ok(validateCadPatch(facePart, { rotation: [0, 0, 90] }));
  assert.equal(validateCadPatch(facePart, { name: 'Sportello' }), null);
});

test('validateCadRemove enforces coupling, face part, assembly class, and split guards', () => {
  const base = createPrimitiveObject('box', 'base');
  const pin = { ...createPrimitiveObject('cylinder', 'pin'), coupling_pin: 'c1' };
  const host = createPrimitiveObject('box', 'host');
  const door = { ...createPrimitiveObject('box', 'door'), face_part_recipe: { host_id: 'host' } };
  const member = { ...createPrimitiveObject('box', 'mem'), assembly_instance_id: 'ai1' };
  const src = createPrimitiveObject('box', 'src');
  const split = { ...createPrimitiveObject('box', 'spl'), split_recipe: { source_id: 'src' } };

  const all = [base, pin, host, door, member, src, split];
  assert.equal(validateCadRemove(all, 'base'), null);
  assert.ok(validateCadRemove(all, 'pin'));
  assert.ok(validateCadRemove(all, 'host'));
  assert.ok(validateCadRemove(all, 'door'));
  assert.ok(validateCadRemove(all, 'mem'));
  assert.ok(validateCadRemove(all, 'src'));
  assert.equal(validateCadRemove(all, 'spl'), null);
});

test('validateCadCut rejects self-cuts, circular cuts, lines, and protected parts', () => {
  const a = { ...createPrimitiveObject('box', 'a'), cuts: ['b'] };
  const b = { ...createPrimitiveObject('box', 'b'), cuts: [] };
  const c = { ...createPrimitiveObject('box', 'c'), cuts: [] };
  const line = { ...createPrimitiveObject('box', 'l'), type: 'line' };
  const pin = { ...createPrimitiveObject('cylinder', 'p'), coupling_pin: 'x' };
  const door = { ...createPrimitiveObject('box', 'd'), face_part_recipe: { host_id: 'c' } };

  const list = [a, b, c, line, pin, door];
  assert.equal(validateCadCut(list, 'a', 'c'), null);
  assert.ok(validateCadCut(list, 'a', 'a'));
  assert.ok(validateCadCut(list, 'b', 'a')); // circular: a cuts b
  assert.ok(validateCadCut(list, 'a', 'l'));
  assert.ok(validateCadCut(list, 'a', 'p'));
  assert.ok(validateCadCut(list, 'c', 'd'));
  assert.ok(validateCadCut(list, 'a', 'd'));
});

test('resolveEntityId strips sub-mesh suffix deterministically', () => {
  assert.equal(resolveEntityId('abc-123'), 'abc-123');
  assert.equal(resolveEntityId('abc-123::body'), 'abc-123');
  assert.equal(resolveEntityId('abc-123::pin:4'), 'abc-123');
  assert.equal(resolveEntityId('abc-123::port:0'), 'abc-123');
});

test('convertPrimitiveToParametric preserves world position for box, cylinder, extrusion and rejects sphere/cone', () => {
  const box = { ...createPrimitiveObject('box', 'b1'), position: [10, 20, 1.5], params: { width: 8, depth: 6, height: 3 } };
  const cBox = convertPrimitiveToParametric(box);
  assert.ok('object' in cBox);
  assert.equal(cBox.object.type, 'parametric');
  assert.deepEqual(cBox.object.position, [10, 20, 0]);
  assert.deepEqual(cBox.object.timeline.profile, { kind: 'rectangle', x: 0, y: 0, width: 8, length: 6 });
  assert.equal(cBox.object.timeline.height, 3);

  const cyl = { ...createPrimitiveObject('cylinder', 'c1'), position: [0, 0, 2], params: { radius: 2, height: 4 } };
  const cCyl = convertPrimitiveToParametric(cyl);
  assert.ok('object' in cCyl);
  assert.deepEqual(cCyl.object.position, [0, 0, 0]);
  assert.deepEqual(cCyl.object.timeline.profile, { kind: 'circle', x: 0, y: 0, radius: 2 });

  const ext = { ...createPrimitiveObject('box', 'e1'), type: 'extrusion', position: [1, 2, 3], params: { points: [[0, 0], [4, 0], [4, 3]], height: 5 } };
  const cExt = convertPrimitiveToParametric(ext);
  assert.ok('object' in cExt);
  assert.deepEqual(cExt.object.position, [1, 2, 3]);
  assert.equal(cExt.object.timeline.profile.kind, 'polygon');

  assert.ok('error' in convertPrimitiveToParametric(createPrimitiveObject('sphere', 's1')));
  assert.ok('error' in convertPrimitiveToParametric(createPrimitiveObject('cone', 'k1')));
});

test('appendModifierToCadObject converts box and adapts defaults to small off-center solids', () => {
  const box = createPrimitiveObject('box', 'b2');
  const first = appendModifierToCadObject(box, 'hole');
  assert.ok('object' in first);
  assert.equal(first.object.type, 'parametric');
  assert.equal(first.object.timeline.features.length, 1);
  assert.equal(first.object.timeline.features[0].kind, 'hole');
  assert.equal(first.object.timeline.features[0].id, first.featureId);

  const second = appendModifierToCadObject(first.object, 'pocket');
  assert.ok('object' in second);
  assert.equal(second.object.timeline.features.length, 2);
  assert.equal(second.object.timeline.features[1].kind, 'pocket');

  const small = {
    ...createPrimitiveObject('box', 'sm'),
    type: 'parametric',
    params: {},
    position: [0, 0, 0],
    timeline: {
      profile: { kind: 'rectangle', x: 2, y: 1, width: 2, length: 3.5 },
      height: 3,
      features: []
    }
  };
  const fil = appendModifierToCadObject(small, 'fillet');
  assert.ok('object' in fil);
  assert.ok(fil.object.timeline.features[0].radius <= 0.45);

  const chm = appendModifierToCadObject(small, 'chamfer');
  assert.ok('object' in chm);
  assert.ok(chm.object.timeline.features[0].distance <= 0.35);

  const pk = appendModifierToCadObject(small, 'pocket');
  assert.ok('object' in pk);
  assert.equal(pk.object.timeline.features[0].x, 2);
  assert.equal(pk.object.timeline.features[0].y, 1);
  assert.ok(pk.object.timeline.features[0].width < 2);
  assert.ok(pk.object.timeline.features[0].length < 3.5);

  const ba = appendModifierToCadObject(small, 'box_add');
  assert.ok('object' in ba);
  assert.equal(ba.object.timeline.features[0].z, 3);

  const shelled = {
    ...createPrimitiveObject('box', 'sh1'),
    type: 'parametric',
    timeline: {
      profile: { kind: 'rectangle', x: 0, y: 0, width: 50, length: 50 },
      height: 20,
      features: [{ id: 's1', kind: 'shell', thickness: 4, opening: '+Z', enabled: true }]
    }
  };
  const pkShelled = appendModifierToCadObject(shelled, 'pocket');
  assert.ok('object' in pkShelled);
  assert.equal(pkShelled.object.timeline.features[1].through, true);
});

test('createBooleanHoleForObject creates hidden cylinder centered on target', () => {
  const sphere = { ...createPrimitiveObject('sphere', 'sp1'), position: [5, -3, 2], name: 'Sfera' };
  const hole = createBooleanHoleForObject(sphere, 'h1');
  assert.equal(hole.id, 'h1');
  assert.equal(hole.type, 'cylinder');
  assert.equal(hole.visible, false);
  assert.deepEqual(hole.position, [5, -3, 2]);
});

test('removeElectronicInstance removes instance, drops nets under 2 endpoints, and clears spatial pose', () => {
  const project = {
    instances: [{ id: 'i1' }, { id: 'i2' }, { id: 'i3' }],
    nets: [
      { id: 'n1', endpoints: [{ instance_id: 'i1', pin: '1' }, { instance_id: 'i2', pin: '1' }] },
      { id: 'n2', endpoints: [{ instance_id: 'i1', pin: '2' }, { instance_id: 'i2', pin: '2' }, { instance_id: 'i3', pin: '2' }] }
    ],
    package_poses: { i1: { pivot: [0, 0, 0], rotation: [0, 0, 0], translation: [0, 0, 0] }, i2: { pivot: [0, 0, 0], rotation: [0, 0, 0], translation: [0, 0, 0] } }
  };
  const next = removeElectronicInstance(project, 'i1');
  assert.deepEqual(next.instances.map((i) => i.id), ['i2', 'i3']);
  assert.deepEqual(next.nets.map((n) => n.id), ['n2']);
  assert.equal(next.nets[0].endpoints.length, 2);
  assert.equal('i1' in next.package_poses, false);
  assert.equal('i2' in next.package_poses, true);
});

test('duplicateCadObject creates autonomous offset copy without linked metadata', () => {
  const orig = {
    ...createPrimitiveObject('box', 'o1'),
    name: 'Base',
    cuts: ['c1'],
    generated_group: 'enclosure',
    assembly_instance_id: 'a1'
  };
  const copy = duplicateCadObject(orig, 'o2');
  assert.equal(copy.id, 'o2');
  assert.equal(copy.name, 'Base (copia)');
  assert.deepEqual(copy.position, [10, 0, 1.5]);
  assert.deepEqual(copy.cuts, []);
  assert.equal(copy.generated_group, undefined);
  assert.equal(copy.assembly_instance_id, undefined);
  const copy2 = duplicateCadObject(orig, 'o3', 20);
  assert.deepEqual(copy2.position, [20, 0, 1.5]);
});

test('duplicateCadObject strips face_coupling features and repairDuplicateCouplings cleans duplicates and orphans', () => {
  const mkCoupled = (id, cid, role) => ({
    ...createPrimitiveObject('box', id),
    type: 'parametric',
    timeline: {
      profile: { kind: 'rectangle', x: 0, y: 0, width: 20, length: 20 },
      height: 10,
      features: [{ id: `f-${id}`, kind: 'face_coupling', coupling_id: cid, role, enabled: true }]
    }
  });
  const a1 = mkCoupled('a1', 'c1', 'a');
  const b1 = mkCoupled('b1', 'c1', 'b');
  const copy = duplicateCadObject(a1, 'a2');
  assert.equal(copy.timeline.features.length, 0);

  const dupA = mkCoupled('dupA', 'c1', 'a');
  const orphan = mkCoupled('orph', 'c2', 'b');
  const res = repairDuplicateCouplings([a1, b1, dupA, orphan]);
  assert.equal(res.repairedCount, 2);
  assert.equal(res.objects[0].timeline.features.length, 1);
  assert.equal(res.objects[1].timeline.features.length, 1);
  assert.equal(res.objects[2].timeline.features.length, 0);
  assert.equal(res.objects[3].timeline.features.length, 0);

  assert.equal(objectHasCoupling(a1), true);
  assert.equal(objectHasCoupling(copy), false);
  const removed = removeCadObjectWithCouplings([a1, b1], 'a1');
  assert.equal(removed.objects.length, 1);
  assert.equal(removed.objects[0].id, 'b1');
  assert.equal(removed.objects[0].timeline.features.length, 0);
  assert.equal(removed.unlinkedCount, 1);
});

const { MAX_SCENE_OBJECTS } = require('../.test-build-graph/models/limits.js');
test('preparePartsForScene assigns fresh IDs, remaps cuts, strips generated flags, and enforces the scene cap', () => {
  let seq = 0;
  const makeId = () => `new-${++seq}`;
  const existing = [createPrimitiveObject('box', 'ex-1')];
  const body = {
    ...createPrimitiveObject('box', 'old-body'),
    generated_group: 'enclosure',
    generated_role: 'body',
    cuts: ['old-lid', 'missing-external'],
    timeline: { profile: { kind: 'rectangle', x: 0, y: 0, width: 40, length: 30 }, height: 20, features: [] }
  };
  const lid = {
    ...createPrimitiveObject('box', 'old-lid'),
    generated_group: 'enclosure',
    generated_role: 'lid',
    mechanical_role: 'lid',
    cuts: []
  };

  const res = preparePartsForScene(existing, [body, lid], makeId);
  assert.ok('objects' in res);
  assert.equal(res.objects.length, 3);
  assert.deepEqual(res.addedIds, ['new-1', 'new-2']);
  const addedBody = res.objects[1];
  const addedLid = res.objects[2];
  assert.equal(addedBody.id, 'new-1');
  assert.equal(addedLid.id, 'new-2');
  assert.deepEqual(addedBody.cuts, ['new-2']);
  assert.equal(addedBody.generated_group, undefined);
  assert.equal(addedBody.generated_role, undefined);
  assert.equal(addedLid.generated_group, undefined);
  assert.equal(addedLid.mechanical_role, 'lid');
  assert.deepEqual(addedBody.timeline.profile, body.timeline.profile);

  assert.ok('error' in preparePartsForScene(existing, [], makeId));
  const full = Array.from({ length: MAX_SCENE_OBJECTS - 1 }, (_, i) => createPrimitiveObject('box', `f-${i}`));
  assert.ok('error' in preparePartsForScene(full, [body, lid], makeId));
});

test('appendHolePresetToCadObject sets diameter and Italian label', () => {
  const box = createPrimitiveObject('box', 'bp1');
  const res = appendHolePresetToCadObject(box, 3.2);
  assert.ok('object' in res);
  assert.equal(res.object.type, 'parametric');
  const f = res.object.timeline.features[0];
  assert.equal(f.kind, 'hole');
  assert.equal(f.diameter, 3.2);
  assert.equal(f.through, true);
  assert.equal(f.label, 'Foro Ø 3.2 mm');
  assert.ok('error' in appendHolePresetToCadObject(box, 0));
});

test('nextTransparencyOpacity toggles between opaque (1) and transparent (0.25)', () => {
  assert.equal(nextTransparencyOpacity(undefined), 0.25);
  assert.equal(nextTransparencyOpacity(1), 0.25);
  assert.equal(nextTransparencyOpacity(0.25), 1);
  assert.equal(nextTransparencyOpacity(0.5), 1);
});

test('studioHistory handles undo and redo with proxied state objects', () => {
  let h = createHistory(10);
  const v0 = new Proxy({ name: 'v0', items: [1] }, {});
  const v1 = new Proxy({ name: 'v1', items: [1, 2] }, {});
  const v2 = new Proxy({ name: 'v2', items: [1, 2, 3] }, {});

  h = pushHistory(h, v0);
  h = pushHistory(h, v1);

  const u1 = undoHistory(h, v2);
  assert.deepEqual(u1.value, { name: 'v1', items: [1, 2] });
  const u2 = undoHistory(u1.history, u1.value);
  assert.deepEqual(u2.value, { name: 'v0', items: [1] });
  const r1 = redoHistory(u2.history, u2.value);
  assert.deepEqual(r1.value, { name: 'v1', items: [1, 2] });
  const r2 = redoHistory(r1.history, r1.value);
  assert.deepEqual(r2.value, { name: 'v2', items: [1, 2, 3] });
});

test('Tripo3D (AI) has dedicated, discoverable menu entries opening the right section', () => {
  const M = require('../.test-build-graph/editor/studioMenu.js');
  const holder = M.STUDIO_MENUS.find((m) => m.items.some((i) => i.id === 'tripo-generate'));
  assert.equal(holder.label, 'Tripo 3D');                     // its own menu in the bar
  assert.equal(M.searchMenus('tripo').filter((r) => String((r.item ?? r).id).startsWith('tripo-')).length, 4);
  const tools = holder.items.filter((i) => i.kind === 'tool' && i.id.startsWith('tripo-')).map((i) => i.id);
  assert.deepEqual(tools, ['tripo-generate', 'tripo-views', 'tripo-library', 'tripo-settings']);
  assert.deepEqual(M.TRIPO_TAB_BY_TOOL, { 'tripo-generate': 'nuovo', 'tripo-views': 'nuovo', 'tripo-library': 'libreria', 'tripo-settings': 'impostazioni' });
  for (const id of tools) {
    assert.ok(M.TRIPO_TOOLS.has(id) && M.WIDE_TOOLS.has(id) && /Tripo3D/.test(M.TOOL_META[id].title + M.TOOL_META[id].subtitle));
  }
  assert.ok(M.searchMenus('foto').some((r) => (r.item ?? r).id === 'tripo-generate'), 'si trova cercando «foto»');
});

test('menus open in short columns and the search finds tools by everyday words', () => {
  const { menuSections, searchMenus } = require('../.test-build-graph/editor/studioMenu.js');
  for (const m of STUDIO_MENUS) {
    const cols = menuSections(m, false);
    assert.ok(cols.length && cols.length <= 4, m.id);
    for (const c of cols) assert.ok(c.label && c.items.length <= 9, `${m.id} ${c.label} ${c.items.length}`);
    assert.ok(cols.every((c) => c.items.every((i) => !i.expert)));
  }
  assert.ok(menuSections(STUDIO_MENUS.find((m) => m.id === 'edit'), true).some((c) => c.items.some((i) => i.id === 'python')));
  const first = (q) => searchMenus(q).map((h) => h.item.id);
  assert.equal(first('ciotola')[0], 'terrarium-tub');
  assert.equal(first('vaschette')[0], 'terrarium-tub');
  assert.ok(first('neon').includes('firmware-parts'));
  assert.ok(first('rollercoaster').includes('track-coaster'));
  assert.equal(first('ALBERO')[0], 'scenery-tree');
  assert.ok(first('citta umidita').length === 0 && first('umidita').includes('firmware-parts'));
  assert.ok(first('python').includes('python'));
  assert.deepEqual(first('  '), []);
  const ids = searchMenus('mouse').map((h) => h.item.id);
  assert.equal(new Set(ids).size, ids.length);
});
