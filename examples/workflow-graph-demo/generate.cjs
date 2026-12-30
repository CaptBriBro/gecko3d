// Run after npm run test:workflow from frontend. No remote provider.
const fs=require('node:fs');const path=require('node:path');const root=__dirname;
const {editGraph,graphEdges,descendants,graphErrors}=require('../../frontend/.test-build-graph/workflow/graph.js');
const original=JSON.parse(fs.readFileSync(path.join(root,'../unified-workflow-demo/plan.json'),'utf8'));
const updated=editGraph(original,{type:'rename',id:'lattice',newId:'reinforced_lattice'});
if(graphErrors(updated).length)throw Error('Invalid graph');
fs.writeFileSync(path.join(root,'plan-before.json'),JSON.stringify(original,null,2));
fs.writeFileSync(path.join(root,'plan-after.json'),JSON.stringify(updated,null,2));
fs.writeFileSync(path.join(root,'graph-report.json'),JSON.stringify({nodes:updated.steps.length,edges:graphEdges(updated),descendants:descendants(updated,'reinforced_lattice'),approvals:[],note:'Client graph transformation; geometry not regenerated. Backend re-review required.'},null,2));
