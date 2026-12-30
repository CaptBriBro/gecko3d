const {test}=require('node:test');const assert=require('node:assert/strict');const C=require('../.test-build-graph/editor/meshCodec.js');

const b64=(arr,Type)=>Buffer.from(new Type(arr).buffer).toString('base64');   // little-endian hosts

test('decodeMesh turns base64 float32/uint32 into vertex and triangle triples',()=>{
  const m=C.decodeMesh({id:'a',color:'#fff',vertices_b64:b64([0,1.5,-2,10,20,30],Float32Array),triangles_b64:b64([0,1,1,1,0,0],Uint32Array)});
  assert.deepEqual(m.vertices,[[0,1.5,-2],[10,20,30]]);
  assert.deepEqual(m.triangles,[[0,1,1],[1,0,0]]);
  assert.equal(m.vertices_b64,undefined);assert.equal(m.triangles_b64,undefined);assert.equal(m.id,'a');
});

test('decodeMesh leaves JSON meshes and lines untouched; rejects truncated data',()=>{
  const j={id:'b',color:'#000',vertices:[[1,2,3]],triangles:[[0,0,0]]};
  assert.equal(C.decodeMesh(j),j);
  const l={id:'c',color:'#000',line:[[0,0,0],[1,1,1]]};
  assert.equal(C.decodeMesh(l),l);
  assert.throws(()=>C.decodeVertices(Buffer.from([1,2,3,4,5]).toString('base64')));
});
