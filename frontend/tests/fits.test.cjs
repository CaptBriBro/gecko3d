const {test}=require('node:test');const assert=require('node:assert/strict');const F=require('../.test-build-graph/models/fits.js');const G=require('../.test-build-graph/workflow/guidedBuild.js');

test('presets resolve to the documented values (mirror of backend/forma/domain/fits.py)',()=>{
  assert.deepEqual(F.resolveFits(null),{sliding:.25,press:.1,loose:.3,snap:.2,stacking:.2,seat:.2,gasket:25});
  assert.deepEqual(F.resolveFits({preset:'stretto',material:'PLA',nozzle:.4}),{sliding:.15,press:.05,loose:.2,snap:.12,stacking:.12,seat:.12,gasket:25});
  assert.deepEqual(F.resolveFits({preset:'largo',material:'PLA',nozzle:.4}),{sliding:.35,press:.18,loose:.45,snap:.3,stacking:.3,seat:.3,gasket:20});
});

test('material and nozzle modifiers add up and stay inside the range',()=>{
  const r=F.resolveFits({preset:'normale',material:'PETG',nozzle:.6});
  assert.equal(r.sliding,.35);assert.equal(r.press,.2);assert.equal(r.loose,.4);
  const t=F.resolveFits({preset:'stretto',material:'TPU',nozzle:.4});
  assert.equal(t.press,0);assert.equal(t.seat,.12);assert.equal(t.sliding,.25);
  for(const k of F.FIT_KINDS){const [lo,hi]=F.FIT_INFO[k].range;const v=F.resolveFits({preset:'largo',material:'TPU',nozzle:1.2})[k];assert.ok(v>=lo&&v<=hi,k);}
});

test('overrides win over the preset; equal-to-base values drop the override',()=>{
  const base={preset:'normale',material:'PLA',nozzle:.4};
  const f=F.withFit(base,'sliding',.4);
  assert.equal(F.resolveFits(f).sliding,.4);assert.ok(F.hasOverrides(f));
  assert.equal(F.resolveFits(f).press,.1);
  const back=F.withFit(f,'sliding',.25);
  assert.equal(back.sliding,undefined);assert.ok(!F.hasOverrides(back));
  assert.deepEqual(F.clearOverrides({...f,gasket:30}),base);
});

test('effective fits: own > project default > Normale; result is a copy',()=>{
  const proj={preset:'largo',material:'PETG',nozzle:.4};
  const own={preset:'stretto',material:'PLA',nozzle:.4,press:.02};
  assert.deepEqual(F.effectiveFits(own,proj),own);assert.notEqual(F.effectiveFits(own,proj),own);
  assert.deepEqual(F.effectiveFits(null,proj),proj);
  assert.deepEqual(F.effectiveFits(undefined,null),F.defaultFits());
  assert.ok(F.sameFits({preset:'normale',material:'PLA',nozzle:.4,sliding:.25},F.defaultFits()));
});

test('coupon values and command',()=>{
  assert.deepEqual(F.couponValues(F.defaultFits(),'sliding'),[.15,.2,.25,.3,.35]);
  assert.deepEqual(F.couponValues(F.defaultFits(),'press'),[0,.05,.1,.15,.2]);
  const c=F.couponCommand('track',F.defaultFits(),'car');
  assert.equal(c.kind,'fit_coupon');assert.equal(c.kit,'track');assert.equal(c.family,'car');assert.equal(c.bed,180);
});

test('guided commands carry the fits (own or project default)',()=>{
  const d={...G.trackGuideDefaults('train'),items:[{piece:'straight',options:{}}]};
  const proj={preset:'largo',material:'PLA',nozzle:.4};
  const a=G.trackGuideCommands(d,proj);assert.deepEqual(a.layout.fits,proj);assert.deepEqual(a.vehicle.fits,proj);
  const b=G.trackGuideCommands({...d,fits:{preset:'stretto',material:'PLA',nozzle:.4}},proj);assert.equal(b.layout.fits.preset,'stretto');
  assert.equal(G.trackGuideCommands(d).layout.fits.preset,'normale');
});
