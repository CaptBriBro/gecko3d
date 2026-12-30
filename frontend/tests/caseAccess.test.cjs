const {test}=require('node:test');const assert=require('node:assert/strict');const {newAccess,accessError,accessPayload,accessStamp}=require('../.test-build-graph/workflow/easyEnclosure.js');
const ready=()=>({...newAccess(),bottom_mm:7,width_mm:6});
test('no guessed dimensions for new access',()=>{assert.match(accessError([newAccess()]),/completa/);assert.equal(newAccess().width_mm,undefined);});
test('circle uses diameter for both axes',()=>{const a=ready(),r=accessPayload([a]);assert.equal(r[0].height_mm,6);assert.equal(a.height_mm,undefined)});
test('rectangle requires independent height',()=>{const a={...ready(),shape:'rectangle'};assert.ok(accessError([a]));assert.equal(accessPayload([{...a,height_mm:4}])[0].height_mm,4)});
test('invalid sizes and side rejected',()=>{for(const a of [{width_mm:0},{bottom_mm:-1},{margin_mm:.1},{offset_mm:Infinity},{side:'constructor'}])assert.throws(()=>accessPayload([{...ready(),...a}]))});
test('maximum eight, no mutation',()=>{assert.throws(()=>accessPayload(Array.from({length:9},ready)));assert.deepEqual(accessPayload([]),[])});
test('editing access or project invalidates preview',()=>{const p={id:'p'},d={},a=[ready()];assert.notEqual(accessStamp(p,d,a),accessStamp(p,d,[{...a[0],offset_mm:1}]));assert.notEqual(accessStamp(p,d,a),accessStamp({...p,id:'q'},d,a))});
