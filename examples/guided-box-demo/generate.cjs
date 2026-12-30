// Run after npm run test:workflow from frontend.
const fs=require('node:fs');const path=require('node:path');const Q=require('../../frontend/.test-build-graph/workflow/easykit.js');
const recipes=Q.closures.map(c=>Q.boxCommand(c.id,{...Q.boxDefaults(),radius:c.id==='recess'?4:0}));fs.writeFileSync(path.join(__dirname,'recipes.json'),JSON.stringify(recipes,null,2)+'\n');
