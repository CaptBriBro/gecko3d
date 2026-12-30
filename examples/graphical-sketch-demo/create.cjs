// Run after npm run test:sketch in frontend, from project root:
// node examples/graphical-sketch-demo/create.cjs
const fs=require('node:fs');const path=require('node:path');
const m=require('../../frontend/.test-build/sketch/mixedDraft.js');
let p={kind:'mixed',entities:[],constraints:[]};
for(const [kind,id,pts] of [ ['segment','bottom',[[-5,0],[5,0]]],['arc','right',[[5,0],[10,5],[5,10]]],['segment','top',[[5,10],[-5,10]]],['arc','left',[[-5,10],[-10,5],[-5,0]]] ])p=m.appendEntity(p,0,m.fromClicks(kind,id,pts));
p=m.addHole(p);p=m.appendEntity(p,1,m.fromClicks('circle','hole',[[0,5],[2,5]]));
for(const [a,b] of [['bottom','right'],['right','top'],['top','left'],['left','bottom']])p=m.addConstraint(p,{kind:'tangent',a,b});
for(const c of [{kind:'fix',a:{entity:'bottom',point:'start'},point:[-5,0]},{kind:'horizontal',a:'bottom'},{kind:'length',a:'bottom',value:10},{kind:'radius',a:'right',value:5},{kind:'radius',a:'left',value:5},{kind:'fix',a:{entity:'hole',point:'center'},point:[0,5]},{kind:'radius',a:'hole',value:2}])p=m.addConstraint(p,c);
fs.writeFileSync(path.join(__dirname,'profile.json'),JSON.stringify(p,null,2)+'\n');
