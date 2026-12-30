const {test}=require('node:test');const assert=require('node:assert/strict');const T=require('../.test-build-graph/editor/trackSim.js');

const q0=[0,0,0,1];const qz=(deg)=>{const h=deg*Math.PI/360;return[0,0,Math.sin(h),Math.cos(h)]};
const step=(s,t,x,q=q0)=>({s,t,v:100,g:1,gl:0,cars:[[x,0,0,...q]],cpl:[[s/10,0,0,0]]});
const issue=(o)=>({kind:'aggancio',key:'c1',severity:'warning',value:1,limit:1,s_from:0,s_to:0,track_s_from:0,track_s_to:0,track_s:0,piece_index:0,piece_label:'Rettilineo',step:0,message:'x',...o});

test('locateStep and time <-> s are monotone inverses',()=>{
  const st=[step(0,0,0),step(10,1,10),step(30,1.5,30)];
  assert.deepEqual(T.locateStep(st,-5),{i:0,f:0});
  assert.deepEqual(T.locateStep(st,99),{i:2,f:0});
  const l=T.locateStep(st,20);assert.equal(l.i,1);assert.equal(l.f,.5);
  assert.equal(T.sAtTime(st,.5),5);assert.equal(T.sAtTime(st,1.25),20);assert.equal(T.sAtTime(st,9),30);
  assert.equal(T.timeAtS(st,20),1.25);
});

test('slerp: unit result, halfway angle, shortest arc',()=>{
  const q=T.slerp(qz(0),qz(90),.5);
  assert.ok(Math.abs(Math.hypot(...q)-1)<1e-9);
  assert.ok(Math.abs(2*Math.atan2(q[2],q[3])*180/Math.PI-45)<1e-6);
  const neg=qz(90).map(x=>-x);       // same rotation, opposite sign
  const r=T.slerp(qz(0),neg,.5);
  assert.ok(Math.abs(Math.abs(2*Math.atan2(r[2],r[3])*180/Math.PI)-45)<1e-6);
});

test('frameAt interpolates positions, rotations and coupler readings',()=>{
  const st=[step(0,0,0,qz(0)),step(10,1,10,qz(20))];
  const f=T.frameAt(st,5);
  assert.equal(f.cars[0].p[0],5);assert.equal(f.v,100);assert.equal(f.cpl[0][0],.5);
  assert.ok(Math.abs(2*Math.atan2(f.cars[0].q[2],f.cars[0].q[3])*180/Math.PI-10)<1e-6);
  assert.equal(T.frameAt([],3),null);
});

test('issue segments: min length, merge keeping worst severity, wrap, infos skipped',()=>{
  const segs=T.issueSegments([
    issue({track_s_from:100,track_s_to:100}),
    issue({severity:'error',kind:'ingombro',track_s_from:104,track_s_to:130}),
    issue({severity:'info',track_s_from:500,track_s_to:600}),
    issue({track_s_from:990,track_s_to:20}),
  ],1000,true,12);
  assert.equal(segs.length,3);
  assert.deepEqual([segs[0].from,segs[0].to],[0,20]);
  assert.equal(segs[1].from,94);assert.equal(segs[1].to,130);assert.equal(segs[1].severity,'error');
  assert.deepEqual(segs[1].kinds,['aggancio','ingombro']);
  assert.deepEqual([segs[2].from,segs[2].to],[990,1000]);
  assert.equal(T.severityAt(segs,110),'error');assert.equal(T.severityAt(segs,400),null);
});

test('issue sorting, counting and active issues',()=>{
  const list=[issue({s_from:50,s_to:60}),issue({severity:'error',s_from:80,s_to:90}),issue({severity:'info',s_from:0,s_to:5})];
  assert.deepEqual(T.sortIssues(list).map(i=>i.severity),['error','warning','info']);
  assert.deepEqual(T.countBySeverity(list),{error:1,warning:1,info:1});
  assert.equal(T.activeIssues(list,55).length,1);assert.equal(T.activeIssues(list,200).length,0);
});

test('polyline lengths and point at length (closed wraps)',()=>{
  const pts=[[0,0,0],[10,0,0],[10,10,0]];const L=T.polylineLengths(pts);
  assert.deepEqual(L,[0,10,20]);
  assert.deepEqual(T.pointAtLength(pts,L,15,false),[10,5,0]);
  assert.deepEqual(T.pointAtLength(pts,L,25,true),[5,0,0]);
  assert.deepEqual(T.pointAtLength(pts,L,25,false),[10,10,0]);
});

test('lead position <-> track position',()=>{
  const r={start_s:950,length:1000,closed:true,steps:[{s:0},{s:1000}]};
  assert.equal(T.leadToTrack(r,100),50);
  assert.equal(T.trackToLead(r,50),100);
  const open={start_s:30,length:500,closed:false,steps:[{s:0},{s:400}]};
  assert.equal(T.leadToTrack(open,10),40);assert.equal(T.trackToLead(open,10),0);assert.equal(T.trackToLead(open,480),400);
});

test('request builder: gravity families get launch/friction, others a speed; modules clamped',()=>{
  const lay={family:'coaster',items:[{piece:'station',options:{}}],elevation:0,connector:'auto',clearance:.25,ties:true,supports:true};
  const tr={style:'auto',modules:12.4,module_style:'auto',options:{}};
  const c=T.buildSimRequest(lay,tr,{speed:300,launch:250,friction:.05});
  assert.equal(c.speed,null);assert.equal(c.launch_speed,250);assert.equal(c.friction,.05);assert.equal(c.train.modules,8);assert.equal(c.collisions,true);
  const t=T.buildSimRequest({...lay,family:'train'},{...tr,modules:2},{speed:300,launch:250,collisions:false});
  assert.equal(t.speed,300);assert.equal(t.launch_speed,null);assert.equal(t.collisions,false);
});

test('formatting and summary text in Italian',()=>{
  assert.equal(T.fmtSpeed(250),'250 mm/s');assert.equal(T.fmtSpeed(1500),'1.50 m/s');
  assert.equal(T.fmtTime(12.34),'12.3 s');assert.equal(T.fmtTime(75),'1:15.0');
  assert.equal(T.fmtMm(null),'—');assert.equal(T.fmtMm(1.234,2),'1.23 mm');
  assert.equal(T.limitRatio(-30,60),.5);assert.equal(T.limitRatio(5,null),0);
  assert.match(T.summaryText({errors:2,warnings:1}),/2 problemi gravi e 1 avvisi/);
  assert.match(T.summaryText({errors:0,warnings:0}),/Tutto in regola/);
});

test('example convoy: matched by piece sequence, copied',()=>{
  const ex=[{items:[{piece:'a'},{piece:'loop'}],train:{style:'auto',modules:0,module_style:'auto',options:{}}},{items:[{piece:'a'}],train:null}];
  const t=T.exampleTrain(ex,[{piece:'a'},{piece:'loop'}]);
  assert.equal(t.modules,0);t.options.x=1;assert.equal(ex[0].train.options.x,undefined);
  assert.equal(T.exampleTrain(ex,[{piece:'a'}]),null);
  assert.equal(T.exampleTrain(undefined,[{piece:'a'}]),null);
});

test('framingFor: centre of the bounding box, whole circuit inside the field of view',()=>{
  assert.equal(T.framingFor([]),null);
  const f=T.framingFor([[0,0,0],[1000,0,0],[1000,600,80],[0,600,0]],45);
  assert.deepEqual(f.target,[500,300,40]);
  const r=Math.hypot(1000,600,80)/2;
  assert.ok(f.distance*Math.sin(22.5*Math.PI/180)>=r);   // bounding sphere fits
  assert.ok(T.framingFor([[5,5,5]]).distance>0);          // a single point still gives a usable view
});

test('fit check target: circuit pieces carry their own path and options',()=>{
  const items=[{piece:'curve',path:{turn:45,radius:200},options:{}},{piece:'straight',options:{rails:2}},{piece:'straight',options:{}}];
  const pieces=[{id:'straight',label:'Rettilineo'},{id:'curve',label:'Curva'}];
  const c=T.fitChoices(items,pieces);
  assert.deepEqual(c.circuit.map(x=>x.label),['1 · Curva (forma personalizzata)','2 · Rettilineo (forma personalizzata)','3 · Rettilineo']);
  assert.deepEqual(c.catalog.map(x=>x.value),['p:straight','p:curve']);
  assert.deepEqual(T.fitTarget('c:0',items),{piece:'curve',path:{turn:45,radius:200},options:{}});
  const o=T.fitTarget('c:1',items);o.options.rails=9;assert.equal(items[1].options.rails,2);   // copy
  assert.deepEqual(T.fitTarget('p:curve',items),{piece:'curve',path:null,options:{}});
  assert.equal(T.fitTarget('c:7',items),null);assert.equal(T.fitTarget('',items),null);
});
