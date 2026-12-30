// Run after npm run test:workflow from frontend. Exports the actual guided templates.
const fs=require('node:fs');const path=require('node:path');const {TEMPLATES,template}=require('../../frontend/.test-build-graph/workflow/guide.js');
fs.writeFileSync(path.join(__dirname,'templates.json'),JSON.stringify(Object.fromEntries(TEMPLATES.filter(t=>t.id!=='grid').map(t=>[t.id,template(t.id)])),null,2)+'\n');
