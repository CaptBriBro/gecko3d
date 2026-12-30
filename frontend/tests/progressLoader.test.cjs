const {test}=require('node:test');const assert=require('node:assert/strict');const P=require('../.test-build-graph/workflow/progressLoader.js');
const snap=(o={})=>({id:'j',fraction:.5,label:'Torre 2 di 4',started_at:0,updated_at:0,elapsed:20,idle_seconds:1,done:false,error:null,...o});

test('ETA only after 5% and 3 s, linear extrapolation',()=>{
  assert.equal(P.etaSeconds(.04,100),null);
  assert.equal(P.etaSeconds(.5,2),null);
  assert.equal(P.etaSeconds(1,10),null);
  assert.equal(P.etaSeconds(NaN,10),null);
  assert.equal(P.etaSeconds(.25,30),90);
  assert.equal(P.etaSeconds(.5,20),20);
});

test('durations are readable',()=>{
  assert.equal(P.formatDuration(8.4),'8 s');
  assert.equal(P.formatDuration(65),'1 min 05 s');
  assert.equal(P.formatDuration(3720),'1 h 02 min');
  assert.equal(P.formatDuration(-3),'0 s');
});

test('loader state before the first snapshot uses the local timer',()=>{
  const s=P.loaderState(null,12);
  assert.equal(s.known,false);assert.equal(s.percent,0);assert.equal(s.elapsed,12);assert.equal(s.eta,null);assert.equal(s.stalled,false);
  assert.equal(P.loaderState(null,50).stalled,true);
});

test('loader state from a snapshot: percent, label, eta, stall',()=>{
  const s=P.loaderState(snap(),10);
  assert.equal(s.percent,50);assert.equal(s.label,'Torre 2 di 4');assert.equal(s.elapsed,20);assert.equal(s.eta,20);assert.equal(s.stalled,false);
  assert.equal(P.loaderState(snap({fraction:.999})).percent,99);
  assert.equal(P.loaderState(snap({fraction:2})).percent,100);
  // idle grows with the time since the last snapshot (dead connection counts too)
  const st=P.loaderState(snap({idle_seconds:40}),0,6);
  assert.equal(st.idle,46);assert.equal(st.stalled,true);assert.equal(st.elapsed,26);
  assert.equal(P.loaderState(snap({idle_seconds:100,done:true})).stalled,false);
  assert.equal(P.loaderState(snap({idle_seconds:100,error:'x'})).stalled,false);
});

test('"Continua ad aspettare" pushes the stall threshold a full period ahead',()=>{
  const next=P.extendStall(50);
  assert.equal(next,95);
  assert.equal(P.loaderState(snap({idle_seconds:60}),0,0,next).stalled,false);
  assert.equal(P.loaderState(snap({idle_seconds:96}),0,0,next).stalled,true);
  assert.equal(P.extendStall(0),P.STALL_SECONDS);
});

test('jobs: unique ids, shared signal, spans for generation + meshing',()=>{
  const a=P.startJob('castle'),b=P.startJob('castle');
  assert.notEqual(a.id,b.id);assert.match(a.id,/^castle-/);
  const c=a.call([0,.85]);assert.equal(c.progressId,a.id);assert.deepEqual(c.span,[0,.85]);assert.equal(c.signal,a.signal);
  assert.equal(a.signal.aborted,false);a.abort();assert.equal(a.signal.aborted,true);
  assert.deepEqual(P.jobSpans(1),{generate:[[0,.85]],mesh:[.85,1]});
  const two=P.jobSpans(2);assert.deepEqual(two.generate,[[0,.425],[.425,.85]]);
  assert.deepEqual(P.jobSpans(0).generate,[[0,.85]]);
});

test('cancel errors: our abort or the server 409 cancelled',()=>{
  assert.ok(P.isCancelError({name:'AbortError'}));
  assert.ok(P.isCancelError({status:409,body:{cancelled:true}}));
  assert.ok(!P.isCancelError({status:409,body:{detail:'conflitto'}}));
  assert.ok(!P.isCancelError(new Error('x')));
  assert.ok(!P.isCancelError(null));
});
