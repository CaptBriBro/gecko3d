// Run after npm run test:workflow from frontend. Actual frontend helpers, simulated click.
const fs=require('node:fs'),path=require('node:path');const G=require('../../frontend/.test-build-graph/workflow/guide.js'),I=require('../../frontend/.test-build-graph/workflow/inspector.js'),C=require('../../frontend/.test-build-graph/workflow/easyEnclosure.js');
const p=JSON.parse(fs.readFileSync(path.join(__dirname,'../guided-electronics-demo/final.json'),'utf8'));const write=(name,x)=>fs.writeFileSync(path.join(__dirname,name),JSON.stringify(x,null,2)+'\n');
for(const style of ['flat','lip'])write('case-'+style+'.json',C.caseDraft(p,{...C.caseDefaults(p),style,clearance:2,headroom:5}));
const t=G.template('grid'),pick={point:[1,1,2],normal:[0,0,1],x_dir:[1,0,0]};write('template.json',t);write('pick.json',{simulation:true,scale:20,pick,action:I.applyGridPick(t.plan.steps[1].action,pick,20)});
