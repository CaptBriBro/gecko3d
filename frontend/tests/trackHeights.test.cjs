const {test}=require('node:test');const assert=require('node:assert/strict');const H=require('../.test-build-graph/editor/trackHeights.js');

const piece=(z0,z1)=>({start:[0,0,z0,0],end:[0,0,z1,0]});
const closed={closed:true,pieces:[piece(0,20),piece(20,20),piece(20,0),piece(0,0)]};
const open={closed:false,pieces:[piece(40,40),piece(40,0)]};

test('trackJoints lists a closed circuit start once and an open one end to end',()=>{
  const j=H.trackJoints(closed,20);
  assert.equal(j.length,4);assert.deepEqual(j.map(x=>x.levels),[0,1,1,0]);assert.equal(j[0].label,'Partenza / arrivo');
  const o=H.trackJoints(open,20);
  assert.equal(o.length,3);assert.equal(o[2].label,'Arrivo');assert.equal(o[2].z,0);
  assert.deepEqual(H.trackJoints(null,20),[]);
});

test('toggleJoint: single click selects / deselects, multi toggles sorted',()=>{
  assert.deepEqual(H.toggleJoint([],2,false),[2]);
  assert.deepEqual(H.toggleJoint([2],2,false),[]);
  assert.deepEqual(H.toggleJoint([3],1,true),[1,3]);
  assert.deepEqual(H.toggleJoint([1,3],3,true),[1]);
});

test('canLower respects floor and plinth',()=>{
  const j=H.trackJoints(closed,20);
  assert.equal(H.canLower(j,[1,2],20),true);
  assert.equal(H.canLower(j,[0],20),false);
  assert.equal(H.canLower(j,[],20),false);          // whole circuit: joint 0 is on the floor
  assert.equal(H.canLower(j,[1],20,10),false);       // plinth at 10 mm
});

test('heightsRequest builds delta / level bodies',()=>{
  const r=H.heightsRequest('train',[{piece:'a'}],0,[1],{kind:'delta',delta:1},20);
  assert.deepEqual(r,{family:'train',items:[{piece:'a'}],elevation:0,joints:[1],delta:1,level:null,base:0});
  const l=H.heightsRequest('train',[],20,[],{kind:'level',levels:2.4},20,10);
  assert.equal(l.joints,null);assert.equal(l.level,40);assert.equal(l.delta,0);assert.equal(l.base,10);
});

test('snapLevels, selectionLabel, isRaised',()=>{
  assert.equal(H.snapLevels(31,20),2);assert.equal(H.snapLevels(0,20,30),2);
  const j=H.trackJoints(closed,20);
  assert.equal(H.selectionLabel(j,[]),'tutto il circuito');assert.equal(H.selectionLabel(j,[1]),'giunto 2');assert.equal(H.selectionLabel(j,[1,2]),'2 giunti');
  assert.equal(H.isRaised(closed),true);assert.equal(H.isRaised({closed:true,pieces:[piece(0,0)]}),false);assert.equal(H.isRaised(closed,20),false);
});
