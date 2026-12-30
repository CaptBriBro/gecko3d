const {test}=require('node:test');const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');const path=require('node:path');
const F=require('../.test-build-graph/editor/sceneryFields.js');const S=require('../.test-build-graph/editor/surfaceSnap.js');const M=require('../.test-build-graph/editor/studioMenu.js');
const backend=path.join(__dirname,'../../backend');
const py=(code)=>JSON.parse(execFileSync(path.join(backend,'.venv/bin/python'),['-c',code],{cwd:backend,maxBuffer:1e7}).toString());
const cat=py('import json;from forma.cad.scenery import catalog;print(json.dumps(catalog()))');
const ELEMENTS=['hill','cave','tree','paving','bench','lamp','fountain','village','sample','prop'];
const fieldsOf=(e)=>F.sceneryPanel(cat,e,F.firstDesign(cat,e).prop.piece).flatMap(s=>s.fields);

test('every control reads a value the backend knows, inside its range',()=>{
  for(const e of ELEMENTS){
    const c=F.firstDesign(cat,e);assert.equal(c.element,e);
    for(const f of fieldsOf(e)){
      const v=F.readPath(c,f.path);assert.notEqual(v,undefined,f.path);
      if(f.type==='slider'){assert.equal(typeof v,'number',f.path);assert.ok(v>=f.min&&v<=f.max,`${e} ${f.path} ${v}`);}
      else if(f.type==='pick')assert.ok(f.options.some(o=>o.id===String(v)),`${e} ${f.path} ${v}`);
      else assert.equal(typeof v,'boolean',f.path);
    }
  }
});
test('the limits of every control are accepted by the backend',()=>{
  const tries=[];
  for(const e of ELEMENTS)for(const f of fieldsOf(e)){
    const base=F.firstDesign(cat,e);
    const values=f.type==='slider'?[f.min,f.max]:f.type==='pick'?f.options.map(o=>typeof F.readPath(base,f.path)==='number'?Number(o.id):o.id):[true,false];
    for(const v of values)tries.push(F.settle(cat,base,F.writePath(base,f.path,v)));
  }
  const input=JSON.stringify(tries);
  const out=JSON.parse(execFileSync(path.join(backend,'.venv/bin/python'),['-c',`import json,sys
from pydantic import ValidationError
from forma.domain.scenery import ScenerySettings
bad=[]
for c in json.load(sys.stdin):
    try: ScenerySettings.model_validate(c)
    except ValidationError as e: bad.append([c['element'],str(e)[:300]])
print(json.dumps(bad))`],{cwd:backend,input,maxBuffer:1e7}).toString());
  assert.deepEqual(out,[]);
});
test('writing a value leaves the original alone and compatible choices follow',()=>{
  const c=F.firstDesign(cat,'hill');const n=F.writePath(c,'hill.path.width',33);
  assert.equal(n.hill.path.width,33);assert.notEqual(c.hill.path.width,33);assert.equal(F.writePath(c,'clearance',.3).clearance,.3);
  const spiky=F.writePath(F.firstDesign(cat,'cave'),'cave.stalagmites',5);
  assert.equal(F.settle(cat,spiky,F.writePath(spiky,'cave.smooth',true)).cave.stalagmites,0);
  const roads=F.writePath(F.firstDesign(cat,'village'),'village.roads',3);
  assert.equal(F.settle(cat,roads,F.writePath(roads,'village.plaza','round')).village.roads,0);
  const tree=F.firstDesign(cat,'tree');assert.equal(F.settle(cat,tree,F.writePath(tree,'tree.kind','bush')).tree.height,25);
  assert.equal(F.settle(cat,tree,F.writePath(tree,'tree.kind','palm')).tree.height,tree.tree.height);
  assert.deepEqual(F.toggleKind(['palm'],'palm'),['palm']);assert.deepEqual(F.toggleKind(['palm'],'bush'),['palm','bush']);
});
test('trunk and branches by numbers start from the natural ones and are never lost',()=>{
  const tree=F.firstDesign(cat,'tree');assert.equal(tree.tree.custom,false);assert.equal(tree.tree.leaves,'one');
  const woods=(k)=>cat.trees.find(t=>t.id===k).woods;const set=(c,p,v)=>F.settle(cat,c,F.writePath(c,p,v));
  const own=set(set(tree,'tree.kind','conifer'),'tree.custom',true);assert.deepEqual(own.tree.wood,woods('conifer').one);
  const tufts=set(own,'tree.leaves','tufts');assert.deepEqual(tufts.tree.wood,woods('conifer').tufts);
  const mine=set(tufts,'tree.wood.angle',61);assert.equal(mine.tree.wood.angle,61);
  assert.equal(set(mine,'tree.leaves','none').tree.wood.angle,61);assert.equal(set(mine,'tree.kind','broadleaf').tree.wood.angle,61);
  assert.equal(set(mine,'tree.seed',9).tree.wood.angle,61);
});
test('only the controls that change something are shown',()=>{
  const shown=(c)=>F.sceneryPanel(cat,c.element).filter(s=>!s.when||s.when(c)).flatMap(s=>s.fields).filter(f=>!f.when||f.when(c));
  const paths=(c)=>shown(c).map(f=>f.path);const w=(c,...v)=>v.reduce((c,[p,x])=>F.writePath(c,p,x),c);
  const tree=F.firstDesign(cat,'tree');
  assert.ok(!paths(tree).some(p=>p.startsWith('tree.wood')));
  const own=w(tree,['tree.custom',true]);assert.ok(paths(own).includes('tree.wood.bend')&&!paths(own).includes('tree.wood.forks'));
  assert.ok(paths(w(own,['tree.leaves','none'])).includes('tree.wood.forks'));
  assert.ok(!paths(w(own,['tree.leaves','none'],['tree.wood.levels',0])).includes('tree.wood.forks'));
  for(const kind of ['palm','cypress'])assert.ok(!shown(w(tree,['tree.kind',kind])).find(f=>f.path==='tree.leaves').options.some(o=>o.id==='tufts'));
  for(const c of [tree,own,w(own,['tree.leaves','tufts']),w(tree,['tree.kind','bare']),F.firstDesign(cat,'village'),F.firstDesign(cat,'hill')]){const p=paths(c);assert.equal(new Set(p).size,p.length);}
});
test('menu entries, and a group reopens in its own tool',()=>{
  for(const [tool,element] of Object.entries(M.SCENERY_TOOLS)){assert.ok(M.TOOL_META[tool]);assert.equal(M.builderToolForRecipe({kind:'scenery',element}),tool);}
  assert.equal(M.builderToolForRecipe({kind:'scenery',element:'sample'}),'scenery-hill');
  const o={...M.createPrimitiveObject('box','x'),type:'track_part',track_recipe:{command:{kind:'scenery'},index:0}};
  assert.ok(M.validateCadPatch(o,{scale:[2,1,1]}));assert.equal(M.validateCadPatch(o,{position:[1,2,3]}),null);
});
test('flat places of a hill and slopes hold other pieces',()=>{
  const hill={...M.createPrimitiveObject('box','h'),position:[10,0,5],snap_faces:[{face:'+Z',label:'A',inset:0,area:[-5,5,-4,4],level:20},{face:'+Z',label:'B',inset:0,area:[20,30,0,8],level:12}],ground:true};
  const box={min:[-90,-90,5],max:[110,90,60]};
  const s=S.sceneSurfaces([hill],new Map([['h',box]]));
  assert.equal(s.length,2);assert.notEqual(s[0].id,s[1].id);assert.deepEqual(s[0].ranges,[[5,15],[-4,4]]);assert.equal(s[0].plane,25);assert.equal(s[1].plane,17);
  assert.equal(S.snapToSurface({min:[0,0,0],max:[2,2,2]},s[1],['center','center']).delta[2],17);
  assert.equal(S.snapTargets({cad_objects:[hill],electronics:[]}).length,1);
  // slope z = x / 2 over a 100 x 100 square: a 10 x 10 block touches with its uphill edge
  const ground=[{id:'g',color:'',vertices:[[0,0,0],[100,0,50],[100,100,50],[0,100,0]],triangles:[[0,1,2],[0,2,3]]}];
  const block=[];for(const x of [40,50])for(const y of [40,50])for(const z of [80,90])block.push([x,y,z]);
  assert.ok(Math.abs(S.dropOnGround(block,ground)+55)<1e-9);
  assert.equal(S.dropOnGround(block.map(([x,y,z])=>[x+500,y,z]),ground),null);
});

test('designs start with the size of the printer of the user',()=>{
  const mine=F.forPrinter(cat,'180x170x160');
  for(const c of [mine.defaults,...mine.presets.map(p=>p.command),F.firstDesign(mine,'prop')])assert.deepEqual([c.bed_x,c.bed_y,c.bed_z],[180,170,160]);
  assert.equal(cat.defaults.bed_z,250);                       // the catalogue itself is not changed
  assert.equal(F.forPrinter(cat,'non valido'),cat);
  assert.equal(F.forPrinter(cat,'50x2000x250').defaults.bed_x,60);
  const paths=(e)=>F.sceneryPanel(cat,e,'rocks').flatMap(s=>s.fields).map(f=>f.path);
  for(const e of ['prop','tree','bench','lamp','hill'])for(const p of ['split','bed_x','bed_y','bed_z'])assert.ok(paths(e).includes(p),`${e} ${p}`);
  assert.ok(!paths('sample').includes('split'));
});
