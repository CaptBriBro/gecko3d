// Run after npm run test:workflow from frontend. Actual frontend draft helpers.
const fs=require('node:fs');const path=require('node:path');const Q=require('../../frontend/.test-build-graph/workflow/easyElectronics.js');const base=JSON.parse(fs.readFileSync(path.join(__dirname,'base.json'),'utf8'));
const sensor=base.components.find(c=>c.id==='i2c-demo');const pose=Q.suggestPlacement(base,sensor);const inserted=Q.insertionDraft(base,sensor,pose,'sensor2');
const good=Q.extendNetDraft(inserted,'net-GND',{instance_id:'sensor2',pin:'GND'});
const bad=Q.extendNetDraft(inserted,'net-3V3',{instance_id:'sensor2',pin:'GND'});
const final=Q.extendNetDraft(good,'net-3V3',{instance_id:'sensor2',pin:'VCC'});
for(const [name,value] of Object.entries({inserted,good,bad,final}))fs.writeFileSync(path.join(__dirname,name+'.json'),JSON.stringify(value,null,2)+'\n');
