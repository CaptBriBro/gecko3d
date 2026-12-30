const test = require('node:test');
const assert = require('node:assert/strict');
const t = require('../.test-build-graph/editor/tripoViews.js');
const p = require('../.test-build-graph/editor/organicPlacements.js');

const png = (size = 10) => ({ name: 'a.png', size, type: 'image/png' });

test('viste: frontale obbligatoria, formati e dimensioni', () => {
  assert.match(t.viewsProblem({}), /frontale/);
  assert.match(t.viewsProblem({ left: png() }), /obbligatoria/);
  assert.match(t.viewsProblem({ front: { name: 'a.gif', size: 3, type: 'image/gif' } }), /PNG, JPEG o WebP/);
  assert.match(t.viewsProblem({ front: png(), back: png(25 * 1024 * 1024) }), /Retro.*20 MB/);
  assert.equal(t.viewsProblem({ front: png(), right: png() }), null);
  assert.equal(t.generationMode({ front: png() }), 'una foto');
  assert.equal(t.generationMode({ front: png(), left: png() }), 'più viste');
});

test('riepilogo piano e opzioni ignorate', () => {
  const plan = { id: 'x', tipo: 'generazione', tool: 'tripo_multiview_to_3d', opzioni: { model: 'v3.5', texture: true, pbr: false, idempotency_key: 'k', inputs: [] },
    ignorate: ['quad', 'qualita_geometria'], viste: ['front', 'back'], impronte: [], riferimento: null, saldo: 10, costo: true };
  assert.deepEqual(t.planLines(plan), ['Foto: Fronte, Retro', 'Versione modello: v3.5', 'Texture: sì', 'Materiali PBR: no']);
  assert.match(t.ignoredText(plan), /quad, qualità geometria/);
  assert.equal(t.ignoredText({ ...plan, ignorate: [] }), '');
});

test('host di storage dall errore 409', () => {
  assert.equal(t.storageHostFromError(Object.assign(Error('x'), { body: { code: 'host_storage', host: 'cdn.example.org' } })), 'cdn.example.org');
  assert.equal(t.storageHostFromError(Error('x')), null);
});

test('etichette avanzamento', () => {
  const base = { id: 'a', nome: 'n', tipo: null, creato: null, scade: null, crediti: null, ha_anteprima: false, errore: null };
  assert.equal(t.taskLabel({ ...base, stato: 'running', avanzamento: 41.6, pronto: false, in_attesa: true }), 'In lavorazione 42%');
  assert.equal(t.taskLabel({ ...base, stato: 'success', avanzamento: 100, pronto: true, in_attesa: false }), 'Pronto');
  assert.equal(t.taskLabel({ ...base, stato: 'failed', avanzamento: null, pronto: false, in_attesa: false, errore: 'bad' }), 'Non riuscito: bad');
});

test('posizionamenti GLB immutabili', () => {
  const pl = { id: 'g1', asset_id: 'a'.repeat(32), name: 'Vaso', location: [0, 0, 0], rotation: [0, 0, 0], visible: true };
  const proj = { id: 'p', cad_objects: [] };
  const a = p.addPlacement(proj, pl);
  assert.equal(proj.organic_placements, undefined);
  assert.throws(() => p.addPlacement(a, pl), /già/);
  const m = p.movePlacement(a, 'g1', [10, 0, 5], [0, 0, 270]);
  assert.deepEqual(m.organic_placements[0].location, [10, 0, 5]);
  assert.deepEqual(m.organic_placements[0].rotation, [0, 0, -90]);
  assert.throws(() => p.movePlacement(a, 'g1', [1e6, 0, 0]), /fuori limite/);
  assert.equal(p.toggleVisible(m, 'g1').organic_placements[0].visible, false);
  assert.equal(p.removePlacement(m, 'g1').organic_placements.length, 0);
  assert.equal(p.placementIdFromViewport(p.glbViewportId('g1')), 'g1');
  assert.equal(p.placementIdFromViewport('cad1'), null);
});
