// Run after npm run test:workflow from frontend. Uses actual form and storage helpers.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const D=require('../../frontend/.test-build-graph/workflow/guidedDraft.js'),E=require('../../frontend/.test-build-graph/workflow/easyEnclosure.js');
const before=JSON.parse(fs.readFileSync(path.join(__dirname,'../guided-case-access-demo/request.json'),'utf8'));
const p=before.project, map=new Map(),storage={getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k)};
const data={kind:'electronics-case',dims:E.caseDefaults(p),accesses:before.accesses};
D.writeDraft(storage,p.id,p.revision,data,null,'2026-01-01T00:00:00.000Z'); // fixed illustrative timestamp, no claim of actual browser use
const restored=D.readDraft(storage,p.id,data.kind);const candidate={project:E.caseDraft(p,restored.data.dims),accesses:E.accessPayload(restored.data.accesses)};
assert.deepEqual(candidate.accesses,before.accesses);assert.deepEqual(candidate.project.enclosure,before.project.enclosure);
const write=(name,v)=>fs.writeFileSync(path.join(__dirname,name),JSON.stringify(v,null,2)+'\n');
write('saved-draft.json',restored);write('restored-request.json',candidate);
const incomplete={...data,accesses:[...data.accesses,E.newAccess()]};const key=D.draftKey(p.id,data.kind);D.writeDraft(storage,p.id,p.revision,incomplete,storage.getItem(key),'2026-01-01T00:00:01.000Z');const record=D.readDraft(storage,p.id,data.kind);assert.ok(E.accessError(record.data.accesses));write('incomplete-draft.json',record);
