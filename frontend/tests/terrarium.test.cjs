const {test}=require('node:test');const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');const path=require('node:path');
const P=require('../.test-build-graph/editor/terrariumPlan.js');const S=require('../.test-build-graph/editor/surfaceSnap.js');

// the real catalogue of the backend, not a copy of it
const backend=path.join(__dirname,'../../backend');
const catalog=JSON.parse(execFileSync(path.join(backend,'.venv/bin/python'),['-c','import json;from forma.cad.terrarium import catalog;print(json.dumps(catalog()))'],{cwd:backend,maxBuffer:1e7}).toString());
const stack=(...kinds)=>kinds.reduce((ms,k)=>P.addModule(catalog,ms,k,P.topModule(ms)?.id??null),[]);
const order=(ms)=>{const out=[];let m=ms.find(x=>!x.on);while(m){out.push(m.kind);m=P.childrenOf(ms,m.id)[0];}return out;};
const supported=(ms)=>ms.every((m,i)=>!m.on||ms.slice(0,i).some(x=>x.id===m.on));

test('pieces are stacked on the top one and take its footprint',()=>{
  let ms=stack('drawers');ms=[{...ms[0],width:640,depth:380}];
  ms=P.addModule(catalog,ms,'habitat','m1');
  assert.deepEqual([ms[1].on,ms[1].width,ms[1].depth],['m1',640,380]);
  assert.equal(P.addModule(catalog,ms,'habitat',null)[2].on,null);
  assert.deepEqual(order(stack('drawers','habitat','electronics','lid')),['drawers','habitat','electronics','lid']);
});
test('moving up and down swaps two neighbours and keeps the tower whole',()=>{
  const ms=stack('drawers','habitat','electronics','lid');
  const up=P.moveModule(ms,'m2',1);
  assert.deepEqual(order(up),['drawers','electronics','habitat','lid']);assert.ok(supported(up));
  assert.deepEqual(order(P.moveModule(up,'m2',-1)),['drawers','habitat','electronics','lid']);
  assert.equal(P.moveModule(ms,'m1',-1),ms);assert.equal(P.moveModule(ms,'m4',1),ms);
});
test('removing a piece lowers what stood on it; the last one stays',()=>{
  const ms=P.removeModule(stack('drawers','habitat','lid'),'m2');
  assert.deepEqual(order(ms),['drawers','lid']);
  const base=P.removeModule(ms,'m1');assert.equal(base[0].on,null);assert.equal(P.removeModule(base,base[0].id),base);
});
test('duplicates go above with a new id and do not share data',()=>{
  const ms=stack('drawers','habitat');const d=P.duplicateModule(ms,'m2');
  assert.deepEqual([d[2].id,d[2].on],['m3','m2']);
  d[2].drawers.columns=5;assert.notEqual(ms[1].drawers.columns,5);
  assert.equal(P.nextModuleId([{id:'m2'}]),'m3');
});
test('a module cannot stand on what it carries',()=>{
  const ms=stack('drawers','habitat','lid');
  assert.deepEqual(P.possibleSupports(ms,'m1'),[]);
  assert.equal(P.setSupport(ms,'m1','m3'),ms);
  assert.equal(P.setSupport(ms,'m3',null).find(m=>m.id==='m3').on,null);
  assert.ok(supported(P.setSupport(ms,'m2',null)));
});
test('devices only go where something can hold them',()=>{
  const m=stack('habitat')[0];
  const wood={...m,sides:Object.fromEntries(Object.entries(m.sides).map(([k,s])=>[k,{...s,fill:'open'}])),shelves:[]};
  for(const d of catalog.devices){
    const e=P.newDevice(catalog,m,d,40);if(e)assert.ok(P.availableMounts(m,d).includes(e.mount),d.id);
    for(const mount of P.availableMounts(wood,d))assert.equal(mount,'ceiling',d.id);
  }
  const long=catalog.devices.find(d=>!d.spot&&d.size[0]>400&&d.mounts[0]==='ceiling');
  assert.equal(P.newDevice(catalog,{...m,width:320},long,40).length,230);
});
test('joints follow the material',()=>{
  for(const m of catalog.materials)for(const j of catalog.joints)assert.ok(m.joints.includes(P.jointFor(catalog,m.id,j.id)));
});

const surface={id:'a|+Z',label:'fondo',objectId:'a',axis:2,sign:1,axes:[0,1],ranges:[[10,110],[20,70]],plane:30};
const box=(min,max)=>({min,max});
test('snap: contact, nine points, offset and gap',()=>{
  const b=box([-5,-5,100],[15,5,140]);
  assert.deepEqual(S.snapToSurface(b,surface,['center','center']),{delta:[55,45,-70],excess:[0,0]});
  assert.deepEqual(S.snapToSurface(b,surface,['start','end']).delta,[15,65,-70]);
  assert.deepEqual(S.snapToSurface(b,surface,['start','start'],[3,4],2).delta,[18,29,-68]);
});
test('snap: a surface facing down or sideways is touched from its own side',()=>{
  const b=box([0,0,0],[10,10,10]);
  assert.equal(S.snapToSurface(b,{...surface,sign:-1},['keep','keep']).delta[2],20);
  const wall={...surface,axis:0,axes:[1,2],sign:-1,plane:200};
  assert.equal(S.snapToSurface(b,wall,['center','start']).delta[0],190);
});
test('snap: keep stays inside the surface and too large parts are reported',()=>{
  assert.deepEqual(S.snapToSurface(box([50,30,0],[60,40,5]),surface,['keep','keep']).delta,[0,0,30]);
  assert.equal(S.snapToSurface(box([500,30,0],[510,40,5]),surface,['keep','keep']).delta[0],-400);
  assert.deepEqual(S.snapToSurface(box([0,0,0],[130,10,5]),surface,['center','center']).excess,[30,0]);
});
const obj=(id,o={})=>({id,name:id,type:'box',visible:true,position:[0,0,0],rotation:[0,0,0],...o});
test('surfaces come from visible, unrotated parts; kits are not offered as pieces to lay',()=>{
  const face=[{face:'+Z',label:'fondo',inset:2}];
  const objects=[obj('a',{snap_faces:face}),obj('b',{snap_faces:face,rotation:[0,0,90]}),obj('c',{snap_faces:face,visible:false}),obj('d')];
  const boxes=S.meshBoxes([{id:'a::1',vertices:[[0,0,0],[100,50,18]]},{id:'b',vertices:[[0,0,0]]},{id:'c',vertices:[[0,0,0]]}]);
  const found=S.sceneSurfaces(objects,boxes);
  assert.deepEqual(found.map(s=>[s.objectId,s.plane,s.ranges]),[['a',18,[[2,98],[2,48]]]]);
  const top=(id,sign)=>({...found[0],objectId:id,id:id+sign,sign});
  assert.equal(S.mainSurface([top('legs',-1),top('legs',1),top('floor',1)]).objectId,'floor');
  assert.equal(S.mainSurface([]),undefined);
  const project={cad_objects:objects};
  assert.deepEqual(S.snapTargets(project).map(t=>t.id),['d']);
  const moved=S.moveTarget(project,S.snapTargets(project)[0],[1,2,3]);
  assert.deepEqual(moved.cad_objects.map(o=>o.position),[[0,0,0],[0,0,0],[0,0,0],[1,2,3]]);
});
test('a new piece is inserted under what already stood there',()=>{
  const ms=P.addModule(catalog,stack('drawers','habitat','lid'),'electronics','m2');
  assert.deepEqual(order(ms),['drawers','habitat','electronics','lid']);assert.ok(supported(ms));
  assert.deepEqual(order(P.duplicateModule(stack('drawers','habitat','lid'),'m2')),['drawers','habitat','habitat','lid']);
});
test('swapped pieces take the footprint of their new place',()=>{
  let ms=stack('drawers','habitat','electronics');ms=ms.map(m=>m.id==='m3'?{...m,width:500,align_x:'left'}:m);
  const by=Object.fromEntries(P.moveModule(ms,'m3',-1).map(m=>[m.id,m]));
  assert.deepEqual([by.m3.width,by.m2.width,by.m2.align_x],[ms[1].width,500,'left']);
});
test('devices never start on top of each other',()=>{
  const apart=(a,b)=>{const [al,aw]=P.deviceSize(catalog,a),[bl,bw]=P.deviceSize(catalog,b);return Math.abs(a.x-b.x)>=(al+bl)/2||Math.abs(a.y-b.y)>=(aw+bw)/2;};
  for(const d of catalog.devices){
    const m={...stack('habitat')[0],width:1600};
    for(let i=0;i<3;i++){const e=P.newDevice(catalog,m,d,40);if(!e)break;m.equipment.push(e);}
    for(let i=0;i<m.equipment.length;i++)for(let j=0;j<i;j++)assert.ok(apart(m.equipment[i],m.equipment[j]),d.id);
  }
  const base={...stack('drawers')[0],width:420};
  const bay=P.addModule(catalog,[base],'electronics',base.id)[1];
  for(const e of bay.equipment)assert.ok(Math.abs(e.x)+P.deviceSize(catalog,e)[0]/2<=420/2-40);
});
test('dragging locks only onto surfaces the piece is in front of',()=>{
  const near=S.dragToSurfaces(box([50,30,38],[60,40,48]),[surface],12);
  assert.deepEqual([near.delta,near.hits[2]?.id],[[0,0,-8],'a|+Z']);
  assert.equal(S.dragToSurfaces(box([50,30,22],[60,40,32]),[surface],12).delta[2],8);
  assert.equal(S.dragToSurfaces(box([500,30,38],[510,40,48]),[surface],12).hits[2],null);
  assert.equal(S.dragToSurfaces(box([50,30,60],[60,40,70]),[surface],12).hits[2],null);
});
test('a second group goes beside the first, a free place is kept',()=>{
  const parts=[obj('p',{position:[1,2,3],recipe_position:[1,2,3]})];
  const at=S.besideScene(parts,box([0,0,0],[100,50,50]),box([-20,0,0],[300,50,50]));
  assert.deepEqual([at[0].position,at[0].recipe_position],[[351,2,3],[1,2,3]]);
  assert.equal(S.besideScene(parts,box([0,0,0],[10,10,10]),box([20,0,0],[30,10,10])),parts);
});
test('designs saved before the new options open with them off',()=>{
  const old=P.emptyCommand(catalog,stack('legs','habitat'));
  for(const m of old.modules){for(const k of ['tub','low_shelf','feet','feet_height'])delete m[k];for(const s of Object.values(m.sides))for(const k of ['band','band_fill','band_height','leaf_panel','fittings','slat_width'])delete s[k];}
  const now=P.completeCommand(catalog,old);
  assert.deepEqual([now.modules[1].tub,now.modules[0].low_shelf,now.modules[0].feet,now.modules[1].sides.front.band,now.modules[1].sides.front.fittings],[null,0,'none','none',false]);
  assert.equal(now.modules[1].sides.front.fill,old.modules[1].sides.front.fill);assert.equal(old.modules[0].feet,undefined);
});
test('the low shelf of a stand and the strip of a divided side hold devices',()=>{
  const [legs]=stack('legs');const tank=catalog.devices.find(d=>d.id==='water_tank');const port=catalog.devices.find(d=>d.port);
  assert.equal(P.newDevice(catalog,legs,tank,30),null);
  assert.equal(P.newDevice(catalog,{...legs,low_shelf:130},tank,30).mount,'floor');
  const [h]=stack('habitat');const door={...h,sides:{...h.sides,back:{...h.sides.back,fill:'door',band:'above',band_fill:'wood'}}};
  assert.ok(P.availableMounts(door,port).includes('back'));
  assert.equal(P.deviceSize(catalog,P.newDevice(catalog,h,port,30))[0],port.size[1]+port.rim);
});
test('snap: a tub is filled from its floor, not from its rim',()=>{
  const found=S.sceneSurfaces([obj('t',{snap_faces:[{face:'+Z',label:'Fondo vaschetta',inset:18,depth:147}]})],S.meshBoxes([{id:'t',vertices:[[0,0,40],[500,300,190]]}]));
  assert.deepEqual([found[0].plane,found[0].ranges],[43,[[18,482],[18,282]]]);
});
test('a sliding tub works at the first click, on any side of the usual module',()=>{
  const [h]=stack('habitat');const tries=[P.withTub(catalog,h)];
  assert.match(tries[0].said,/davanti .*frontalino/);assert.equal(h.sides.front.fill,'sliding');
  for(const pull of ['front','left','right','back'])for(const fill of ['glass','sliding','acrylic','wood','mesh']){
    tries.push(P.withTub(catalog,{...h,sides:{...h.sides,[pull]:{...h.sides[pull],fill,band:'below'}}},{pull}));
    tries.push(P.withTub(catalog,h,{pull,guides:'floor',width:300,depth:200,height:90}));
  }
  const open={...h,lip_height:0,sides:{...h.sides,front:{...h.sides.front,fill:'open'}}};
  assert.equal(P.withTub(catalog,open).said,'');assert.equal(P.withTub(catalog,open).patch.sides,undefined);
  const commands=tries.map(t=>P.emptyCommand(catalog,[{...h,...t.patch}]));
  const out=execFileSync(path.join(backend,'.venv/bin/python'),['-c',`import json,sys
from forma.cad.terrarium import plan
bad=[]
for c in json.load(sys.stdin):
    try: plan(c)
    except ValueError as e: bad.append(str(e))
print(json.dumps(bad))`],{cwd:backend,input:JSON.stringify(commands),maxBuffer:1e7}).toString();
  assert.deepEqual(JSON.parse(out),[]);
});
