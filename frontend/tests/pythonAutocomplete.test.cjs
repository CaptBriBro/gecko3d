const test = require('node:test');
const assert = require('node:assert/strict');
const {
  getCompletions,
  getCallSignatureHint,
  applyCompletion,
  highlightPython
} = require('../.test-build-graph/editor/pythonAutocomplete.js');

test('completes cad.* functions after dot preserving catalog priority', () => {
  const code = 'obj = cad.par';
  const res = getCompletions(code, code.length);
  assert.ok(res.items.some((i) => i.label === 'parametric' && i.kind === 'fn'));
  assert.equal(res.replaceStart, code.indexOf('par'));
  assert.equal(res.replaceEnd, code.length);

  const all = getCompletions('cad.', 4);
  const boxIdx = all.items.findIndex((i) => i.label === 'box');
  const asmIdx = all.items.findIndex((i) => i.label === 'assembly_instance');
  assert.ok(boxIdx === 0);
  assert.ok(asmIdx === -1 || boxIdx < asmIdx);
});

test('completes bpy.* entries after dot', () => {
  const code = 'bpy.ops.mesh.prim';
  const res = getCompletions(code, code.length);
  assert.ok(res.items.some((i) => i.label === 'ops.mesh.primitive_cylinder_add'));
});

test('completes object properties and methods after variable dot', () => {
  const code = 'obj_1.loc';
  const res = getCompletions(code, code.length);
  assert.ok(res.items.some((i) => i.insertText === 'location = (0, 0, 0)' && i.kind === 'prop'));
});

test('computes call signature hint and active parameter ignoring nested commas', () => {
  const code = 'cad.box(20, 10, 5, location=(1, 2, 3), ';
  const hint = getCallSignatureHint(code, code.length);
  assert.ok(hint);
  assert.equal(hint.name, 'cad.box');
  assert.equal(hint.activeParam, 4);
  assert.equal(hint.params[4], 'name="Box"');
});

test('suggests named parameters inside cad.parametric call and features snippets', () => {
  const paramCode = 'cad.parametric({"kind": "rectangle"}, he';
  const paramRes = getCompletions(paramCode, paramCode.length);
  assert.ok(paramRes.items.some((i) => i.label === 'height=' && i.kind === 'param'));

  const featCode = 'cad.parametric(p, features=[ho';
  const featRes = getCompletions(featCode, featCode.length);
  assert.ok(featRes.items.some((i) => i.label === 'hole' && i.kind === 'feat'));
});

test('suggests real scene objects and script variables', () => {
  const code = 'base = cad.box(10, 10, 2)\nMod';
  const res = getCompletions(code, code.length, [
    { name: 'Modulo · corpo', type: 'parametric' }
  ]);
  assert.ok(
    res.items.some(
      (i) => i.label === 'Modulo · corpo' && i.insertText === 'bpy.data.objects["Modulo · corpo"]'
    )
  );

  const varCode = 'base = cad.box(10, 10, 2)\nba';
  const varRes = getCompletions(varCode, varCode.length);
  assert.ok(varRes.items.some((i) => i.label === 'base' && i.kind === 'obj'));
});

test('applyCompletion replaces the matched prefix and positions cursor', () => {
  const code = 'x = cad.bo';
  const res = getCompletions(code, code.length);
  const item = res.items.find((i) => i.label === 'box');
  assert.ok(item);
  const applied = applyCompletion(code, code.length, item, res.replaceStart, res.replaceEnd);
  assert.ok(applied.code.startsWith('x = cad.box('));
  assert.equal(applied.cursor, applied.code.length);
});

test('highlightPython escapes HTML safely and highlights tokens', () => {
  const html = highlightPython('# <script>alert(1)</script>\nobj = cad.box(10, "ok")');
  assert.ok(!html.includes('<script>'));
  assert.ok(html.includes('&lt;script&gt;'));
  assert.ok(html.includes('class="py-cmt"'));
  assert.ok(html.includes('class="py-ns"'));
  assert.ok(html.includes('class="py-num"'));
  assert.ok(html.includes('class="py-str"'));
});
