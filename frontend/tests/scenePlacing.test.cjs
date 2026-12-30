const {test}=require('node:test');const assert=require('node:assert/strict');
const P=require('../.test-build-graph/editor/scenePlacing.js');const L=require('../.test-build-graph/editor/scenarioLayout.js');
const near=(a,b,e=1e-6)=>a.forEach((v,i)=>assert.ok(Math.abs(v-b[i])<e,`${a} ~ ${b}`));
const box=(w,d,h=50)=>({min:[-w/2,-d/2,0],max:[w/2,d/2,h]});
const run=(...pieces)=>({group:'t',family:'train',half:30,ground:0,pieces});
const straight=(x)=>({straight:true,points:Array.from({length:11},(_,i)=>[x,i*40,0])});
const bend={straight:false,points:Array.from({length:21},(_,i)=>{const a=i*Math.PI/40;return [100-100*Math.cos(a),400+100*Math.sin(a),0];})};

test('a group is moved and turned as one body, and back',()=>{
  const parts=[{id:'a',position:[10,0,5],rotation:[0,0,0],assembly_pose:{position:[10,0,5],rotation:[0,0,0]}},{id:'b',position:[0,20,0],rotation:[.2,0,1]}];
  const moved=P.placeParts(parts,[0,0,0],[100,50,3],90);
  near(moved[0].position,[100,60,8]);near(moved[1].position,[80,50,3]);near(moved[0].assembly_pose.position,moved[0].position);
  const back=P.placeParts(moved,[100,50,3],[0,0,0],-90);
  parts.forEach((p,i)=>{near(back[i].position,p.position);near(back[i].rotation,p.rotation);});
});
test('a regenerated group goes back where the old one was turned to',()=>{
  const made=[{id:'n',position:[5,0,0],rotation:[0,0,0],recipe_position:[5,0,0]},{id:'m',position:[25,0,0],rotation:[0,0,0]}];
  const old={...made[0],position:[200,100,0],rotation:[0,0,Math.PI/2]};
  const out=P.followGroup(made,old);near(out[0].position,[200,100,0]);near(out[1].position,[200,120,0]);
});
test('a gate jumps on the track with its passage along it',()=>{
  const runs=[run(straight(0))];
  const t=P.targetAt({box:box(140,30,120),from:[0,0,0],gate:true,pegs:false},[22,205,0],0,{runs,busy:[],step:5});
  assert.equal(t.state,'ok');assert.ok(t.run);near(t.to,[0,205,0]);assert.ok([0,180].includes(P.norm(t.turn)));
  const level=[run({straight:true,points:straight(0).points.map(([x,y,z])=>[y,x,z])})];
  const u=P.targetAt({box:box(140,30,120),from:[0,0,0],gate:true,pegs:false},[205,10,0],0,{runs:level,busy:[],step:5});
  assert.ok([90,270].includes(Math.round(P.norm(u.turn))));
  assert.equal(P.targetAt({box:box(140,60,120),from:[0,0,0],gate:true,pegs:false},[30,470,0],0,{runs:[run(bend)],busy:[],step:0}).state,'bad');
});
test('a piece may stand beside the track, never on it, and touching others is only said',()=>{
  const a={runs:[run(straight(0))],busy:[{x:200,y:100,w:40,d:40,turn:0,bottom:0,top:60,group:'g',label:'Torre · base'}],step:0},h={box:box(40,40),from:[0,0,0],gate:false,pegs:false};
  assert.equal(P.targetAt(h,[40,100,0],0,a).state,'bad');assert.equal(P.targetAt(h,[60,100,0],0,a).state,'ok');
  const t=P.targetAt(h,[180,100,0],0,a);assert.equal(t.state,'near');assert.match(t.note,/Torre/);
});
test('turned rectangles meet as they really are',()=>{
  const r=(x,turn)=>({x,y:0,w:100,d:10,turn});
  assert.ok(P.plotsMeet(r(0,0),r(90,0)));assert.ok(!P.plotsMeet(r(0,90),r(20,90)));assert.ok(P.plotsMeet(r(0,90),r(20,90),15));
});
test('a scenario keeps clear of track and pieces and is the same for the same number',()=>{
  const runs=[run(straight(0),bend,straight(300))],area=L.scenarioArea(runs,220,600,400);
  const wants=[{role:'gate',gap:4,box:box(140,30,120)},{role:'hero',gap:10,box:box(150,150,120)},...Array.from({length:5},()=>({role:'near',gap:5,box:box(40,30)})),...Array.from({length:8},()=>({role:'scatter',gap:5,box:box(50,50)}))];
  for(const seed of [1,2,3,4]){
    const s=L.scenarioLayout(wants,runs,[],area,seed);
    assert.deepEqual(s,L.scenarioLayout(wants,runs,[],area,seed));
    assert.ok(s.filter(Boolean).length>=wants.length-2,`semina ${seed}: ${s.filter(Boolean).length}`);
    const plots=s.map((p,i)=>p&&P.plotOf(wants[i].box,[0,0,0],p.to,p.turn));
    plots.forEach((p,i)=>{if(!p)return;if(wants[i].role==='gate')assert.ok(P.gateFree(p,runs));else assert.equal(P.trackAcross(p,runs),null);
      for(let j=0;j<i;j++)if(plots[j])assert.ok(!P.plotsMeet(p,plots[j]));});
  }
  assert.notDeepEqual(L.scenarioLayout(wants,runs,[],area,1),L.scenarioLayout(wants,runs,[],area,2));
});
