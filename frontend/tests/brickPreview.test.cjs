const {test}=require('node:test');const assert=require('node:assert/strict');const B=require('../.test-build-graph/workflow/brickPreview.js');
const MASONRY={style:'ashlar',module:8,course:6,joint:.6,joint_depth:.5,bevel:.6,roughness:.5,size_variation:.35,seed:1};
const brick=(o={})=>({kind:'castle_brick',shape:'ashlar',length:2,depth:1,height:1,radius:0,variants:6,outline:null,modifiers:null,interlock:'pins',clearance:.2,masonry:{...MASONRY},options:{cima:'guelfa'},layout:'print',replace_group:'g1',...o});
function fakeTimers(){let now=0,id=0;const q=new Map();return{t:{set:(fn,ms)=>{q.set(++id,{fn,at:now+ms});return id},clear:(h)=>q.delete(h)},advance(ms){now+=ms;for(const [k,v] of [...q].sort((a,b)=>a[1].at-b[1].at))if(v.at<=now){q.delete(k);v.fn()}},size:()=>q.size}}

test('preview command: one mounted variant, no scene fields, options copied',()=>{
  const b=brick();const c=B.brickPreviewCommand(b,0);
  assert.equal(c.variants,1);assert.equal(c.layout,'assembly');assert.equal('replace_group' in c,false);
  assert.notEqual(c.options,b.options);assert.deepEqual(c.options,{cima:'guelfa'});
  assert.equal(b.variants,6);assert.equal(b.replace_group,'g1');
  assert.equal(B.brickPreviewCommand(b,3).variants,4);
  assert.equal(B.brickPreviewCommand(b,99).variants,24);
  assert.equal(B.clampVariant(5,3),2);assert.equal(B.clampVariant(-1),0);assert.equal(B.clampVariant(NaN),0);
});

test('preview key ignores print-only fields but changes with geometry',()=>{
  assert.equal(B.brickPreviewKey(brick({variants:2,layout:'print'})),B.brickPreviewKey(brick({variants:9,layout:'assembly'})));
  assert.notEqual(B.brickPreviewKey(brick()),B.brickPreviewKey(brick({height:2})));
  assert.notEqual(B.brickPreviewKey(brick(),0),B.brickPreviewKey(brick(),1));
});

test('pick the requested variant from generated stones',()=>{
  const objs=[{id:'a',castle_variant:0},{id:'b',castle_variant:1},{id:'c',castle_variant:1}];
  assert.deepEqual(B.pickVariantObjects(objs,1).map(o=>o.id),['b','c']);
  assert.deepEqual(B.pickVariantObjects(objs,5).map(o=>o.id),['b','c']);
  assert.deepEqual(B.pickVariantObjects([{id:'x'},{id:'y'},{id:'z'}],2).map(o=>o.id),['z']);
});

test('debounce: only the last change runs, after the delay',()=>{
  const f=fakeTimers();const d=B.createDebouncer(400,f.t);let runs=[];
  d.schedule(()=>runs.push(1));f.advance(200);d.schedule(()=>runs.push(2));f.advance(399);
  assert.deepEqual(runs,[]);assert.ok(d.pending());
  f.advance(1);assert.deepEqual(runs,[2]);assert.ok(!d.pending());
  d.schedule(()=>runs.push(3));d.cancel();f.advance(1000);assert.deepEqual(runs,[2]);assert.equal(f.size(),0);
});

test('latest-wins: a new job cancels the previous one, stale answers are ignored',()=>{
  const cancelled=[];const L=B.createLatest(j=>cancelled.push(j));
  const t1=L.begin('job1');const t2=L.begin('job2');
  assert.deepEqual(cancelled,['job1']);assert.ok(!L.current(t1));assert.ok(L.current(t2));
  L.finish(t2);assert.equal(L.job,null);L.begin('job3');assert.deepEqual(cancelled,['job1']);
  L.cancel();assert.deepEqual(cancelled,['job1','job3']);assert.equal(L.job,null);
});

test('instant sketch: rectangle, custom outline, curved stone',()=>{
  const s=B.brickSketch(brick());assert.equal(s.width,16);assert.equal(s.depth,8);assert.equal(s.height,6);assert.equal(s.plan.length,4);
  const c=B.brickSketch(brick({shape:'custom',outline:[[0,0],[20,0],[10,12]]}));assert.equal(c.width,20);assert.equal(c.depth,12);
  const r=B.brickSketch(brick({shape:'curved',radius:48}));assert.equal(r.plan.length,26);assert.ok(r.depth>8&&r.width<=16.01);
});
