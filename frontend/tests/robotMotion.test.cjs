const {test}=require('node:test');const assert=require('node:assert/strict');
const {execFile}=require('node:child_process');const path=require('node:path');
const R=require('../.test-build-graph/editor/robotMotion.js');
const backend=path.join(__dirname,'../../backend');
const run=(command,keys='',seconds=9)=>new Promise((ok,no)=>execFile(path.join(backend,'.venv/bin/python'),[path.join(__dirname,'robotRun.py'),JSON.stringify(command),keys,String(seconds)],{cwd:backend,maxBuffer:1e9,env:{...process.env,PYTHONPATH:backend}},(e,out,err)=>e?no(new Error(err||e)):ok(JSON.parse(out))));
const near=(a,b,d,m)=>assert.ok(Math.abs(a-b)<=d,`${m??''} ${a} is not ${b} ± ${d}`);
/** The robot after its program: where the body went, how much it leaned, how far it turned. */
function play(r){
  const [robot]=R.buildRobots(r.project);let states={...r.first},t=1,lean=0,fell=0,slip=0;robot.step(states,1);
  const path=[];
  for(const f of r.frames){states={...states,...f.devices};robot.step(states,f.t_ms-t);t=f.t_ms;
    if(t>1200){lean=Math.max(lean,Math.acos(Math.min(1,robot.body.r[8]))*180/Math.PI);if(!robot.steady)fell++;path.push([t,robot.body.t[0],robot.body.t[1],Math.atan2(robot.body.r[3],robot.body.r[0])*180/Math.PI,robot.body.t[2]]);}}
  return {robot,path,lean,fell,slip};
}
test('rigid motions compose, invert and follow the scene convention',()=>{
  const p=R.poseOf({position:[3,4,5],rotation:[.35,-.6,2.3]}),q=R.at(p,[1,2,3]);
  R.at(R.inverse(p),q).forEach((v,i)=>near(v,[1,2,3][i],1e-9));
  R.at(R.poseOf({position:[0,0,0],rotation:[Math.PI/2,0,Math.PI/2]}),[1,0,0]).forEach((v,i)=>near(v,[0,1,0][i],1e-9));
  R.at(R.about([1,0,0],[0,0,1],90),[2,0,7]).forEach((v,i)=>near(v,[1,1,7][i],1e-9));
});
test('a weight rests on the three points around it, tilted when a foot is short, and falls outside',()=>{
  const sq=[[0,0,0],[10,0,0],[10,10,0],[0,10,0]];
  let r=R.rest(sq,[5,5,8]);assert.ok(r.steady&&r.on.length===4);near(r.normal[2],1,1e-9);
  r=R.rest([[0,0,0],[10,0,0],[10,10,2],[0,10,0]],[3,3,8]);assert.deepEqual(r.on,[0,1,3]);
  r=R.rest([[0,0,0],[10,0,0],[10,10,2],[0,10,0]],[8,8,5]);assert.ok(r.on.includes(2)&&r.normal[2]<.99&&r.steady);
  assert.equal(R.rest(sq,[14,5,8]).steady,false);assert.equal(R.rest(sq.slice(0,2),[5,0,0]),null);
});
test('feet that stay put tell how the body moved',()=>{
  const f=R.flatFit([[0,0,0],[10,0,0]],[[5,5,0],[5,15,0]]);near(f.turn,90,1e-6);near(f.shift[0],5,1e-9);near(f.shift[1],5,1e-9);
});
const kinds=[['hexapod',{model:'walker'},2],['quadruped',{model:'walker',walker:{legs:4}},3],['eight legs',{model:'walker',walker:{legs:8}},2]];
test('robots with legs walk where the program sends them',async()=>{
  const got=await Promise.all(kinds.flatMap(([,c])=>[run(c,'w'),run(c,'d'),run(c,'')]));
  kinds.forEach(([name,,lean],i)=>{
    const [go,right,stop]=got.slice(3*i,3*i+3).map(play);
    const src=got[3*i].project.firmware.files[0].content,num=(k)=>Number(src.match(new RegExp(`${k} = ([\\d.]+)`))[1]);
    // while on the ground a foot pushes back by PASSO: that is how much the body advances in that part of the cycle
    const air=num('ARIA')/num('GRUPPI'),speed=num('PASSO')/(1-air)/num('DURATA');
    const a=go.path[0],b=go.path.at(-1),far=b[1]-a[1];
    near(far,speed*(b[0]-a[0]),.15*speed*(b[0]-a[0])+(num('GRUPPI')===4?15:3),name);near(b[2],a[2],num('GRUPPI')===4?20:.04*far,name+' side');near(b[3],a[3],4,name+' straight');
    assert.ok(go.lean<lean&&go.fell===0,name);
    assert.ok(right.path.at(-1)[3]-right.path[0][3]<-20,name+' turns right');
    assert.ok((stop.path.at(-1)?.[0]??0)<3000,name+' waits for a command');       // no motor moves
  });
});
test('two servos per leg: it goes on, rocking',async()=>{
  const r=play(await run({model:'walker',walker:{legs:4,joints:2}},'w'));
  assert.ok(r.path.at(-1)[1]-r.path[0][1]>40&&r.lean<25);
});
test('arm, turntable and drone move only their joints',async()=>{
  const [arm,table,drone]=(await Promise.all([run({model:'arm'},'',6),run({model:'turntable'},'',4),run({model:'drone'},'',14)])).map(play);
  for(const r of [arm,table,drone])assert.deepEqual(r.robot.body.t,[0,0,0]);
  assert.ok(Math.abs(arm.robot.angles.get('base'))>5&&Math.abs(table.robot.angles.get('base'))>5);
  assert.ok([1,2,3,4].every(k=>drone.robot.angles.get('elica '+k)!==0));
});
test('links: free joints are listed, a lost motor leaves its joint free, a reversed one turns the other way',async()=>{
  const r=await run({model:'turntable',parts:{motor:{model:'mg996r'}}},'',2);
  assert.deepEqual(R.sceneRobots(r.project)[0].free,[]);
  const left=R.withoutRobotMotors(r.project);assert.equal(left.instances.length,r.project.instances.length-1);assert.ok(left.nets.every(n=>n.endpoints.length>1&&n.endpoints.every(e=>left.instances.some(i=>i.id===e.instance_id))));
 assert.deepEqual(R.sceneRobots({...r.project,instances:[]})[0].free,['base']);
  assert.deepEqual(R.sceneRobots({...r.project,cad_objects:r.project.cad_objects.map(({robot_rig,...o})=>o)}),[]);
  const id=Object.keys(r.project.firmware.devices).find(k=>r.project.firmware.devices[k].drives);const [a]=R.buildRobots(r.project);
  r.project.firmware.devices[id].drives.reverse=true;const [b]=R.buildRobots(r.project);
  for(const x of [a,b])x.step({[id]:{kind:'servo',angle:120}},20);near(a.angles.get('base'),30,1e-9);near(b.angles.get('base'),-30,1e-9);
});

const C=require('../.test-build-graph/editor/robotCommands.js');
const table=(more={})=>({group:'g',serial:true,wifi:'off',hold:true,commands:[['avanti','Avanti','w'],['fermo','Fermo','x'],['saluta','Saluta','ciao']].map(([action,label,word])=>({action,label,word,button:null})),...more});
test('commands: ways that reach the program, keys, names of new functions and mistakes explained',async()=>{
  const t=table();assert.deepEqual(C.waysOf(t),['serial']);assert.deepEqual(C.waysOf(table({serial:false,wifi:'ap'})),['wifi']);
  t.commands[0].button='b';assert.deepEqual(C.waysOf(t),['serial','button']);assert.equal(C.reaches(t.commands[1],'button'),false);
  assert.equal(C.commandOfKey(t,'ArrowUp').action,'avanti');assert.equal(C.commandOfKey(t,'W').action,'avanti');assert.equal(C.commandOfKey(t,'c'),null);
  assert.equal(C.actionName('Alza la zampa è!',[]),'alza_la_zampa_e');assert.equal(C.actionName('1°',['comando']),'comando_2');
  assert.equal(C.controlsProblem(t),'');assert.match(C.controlsProblem(table({serial:false})),/nessun comando/);
  for(const [k,v] of [['word','X'],['word','due parole'],['label',''],['label','a"b']]){const q=table();q.commands[0][k]=v;assert.notEqual(C.controlsProblem(q),'',k+v);}
  const p=(await run({model:'walker'},'',1)).project;assert.equal(C.commandedRobot(p),'g');assert.equal(C.readsCommands(p),true);
  p.firmware.files[0].content='// #include "comandi.h" leggiComandi()';assert.equal(C.readsCommands(p),false);
});
