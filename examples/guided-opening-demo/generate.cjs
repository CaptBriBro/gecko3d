const fs=require('node:fs');const path=require('node:path');const G=require('../../frontend/.test-build-graph/workflow/graph.js'),W=require('../../frontend/.test-build-graph/workflow/guide.js'),I=require('../../frontend/.test-build-graph/workflow/inspector.js');
const t=W.template('opening');const shell=W.template('shell').plan.steps[0];shell.action.options.pitch_mm=.6;
const initial={message:'Aperture sul guscio',steps:[shell,...t.plan.steps]};const p=G.connectPort(initial,'shell','opening','asset');
const pick={point:[1,1,2],normal:[0,0,1],x_dir:[1,0,0]};let a=I.applyGridPick(p.steps[1].action,pick,20);a={...a,options:{...a.options,voxel_mm:.6,border_mm:2}};
const result=G.editGraph(p,{type:'update',id:'opening',patch:{action:a}});fs.writeFileSync(path.join(__dirname,'plan-unbound.json'),JSON.stringify(result,null,2));fs.writeFileSync(path.join(__dirname,'pick.json'),JSON.stringify({pick,mm_per_unit:20,simulated:true},null,2));
