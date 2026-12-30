// Run after npm run test:workflow from frontend. Uses the exact quickstart recipes.
const fs=require('node:fs');const path=require('node:path');const q=require('../../frontend/.test-build-graph/workflow/quickstart.js');
const dims={width:40,depth:30,height:10,diameter:30};fs.writeFileSync(path.join(__dirname,'recipes.json'),JSON.stringify(['box','cylinder'].map(kind=>q.makeSolid(kind,dims,'quick-'+kind)),null,2)+'\n');
