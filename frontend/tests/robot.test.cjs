const {test}=require('node:test');const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');const path=require('node:path');
const R=require('../.test-build-graph/editor/robotPlan.js');const M=require('../.test-build-graph/editor/studioMenu.js');
const backend=path.join(__dirname,'../../backend');
const cat=JSON.parse(execFileSync(path.join(backend,'.venv/bin/python'),['-c','import json;from forma.cad.robot import catalog;print(json.dumps(catalog()))'],{cwd:backend,maxBuffer:1e7}).toString());

test('every slider reads and writes a value the backend knows, inside its range',()=>{
  for(const model of ['arm','turntable','walker','drone']){
    const c=R.firstPreset(cat,model);assert.equal(c.model,model);
    for(const d of [...R.ROBOT_FIELDS[model].shape,...R.ROBOT_FIELDS[model].pose]){
      const v=R.readField(c,d);assert.equal(typeof v,'number',d.label);assert.ok(v>=d.min&&v<=d.max,d.label);
      const next={...c,...R.writeField(c,d,d.max)};assert.equal(R.readField(next,d),d.max);assert.equal(R.readField(c,d),v);
    }
  }
});
test('a measure equal to the catalogue is not kept',()=>{
  let p=R.withMeasure(cat,{model:'sg90',measures:{}},'width',12.4);assert.deepEqual(p.measures,{width:12.4});
  p=R.withMeasure(cat,p,'width',R.findPart(cat,'sg90').measures.width);assert.deepEqual(p.measures,{});
  assert.deepEqual(R.withMeasure(cat,{model:'sg90',measures:{width:13}},'width',NaN).measures,{});
});
test('every slot starts from a part of its own kind and a group reopens in its own tool',()=>{
  for(const [model,slots] of Object.entries(cat.slots))for(const s of slots)assert.ok(s.kinds.includes(R.findPart(cat,s.default).kind),model+s.id);
  for(const [tool,model] of Object.entries(M.ROBOT_TOOLS)){assert.ok(M.TOOL_META[tool]);assert.equal(M.builderToolForRecipe({kind:'robot',model}),tool);}
});
