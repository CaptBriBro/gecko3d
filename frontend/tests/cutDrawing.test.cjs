const {test}=require('node:test');const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');const path=require('node:path');
const C=require('../.test-build-graph/editor/cutDrawing.js');

// a real list from the backend, not a copy of its shape
const backend=path.join(__dirname,'../../backend');
const W=JSON.parse(execFileSync(path.join(backend,'.venv/bin/python'),['-c',"import json;from forma.cad import terrarium as T;c=T.catalog();print(json.dumps(T.workshop(dict(kind='terrarium',modules=next(p for p in c['presets'] if p['id']=='classic')['modules']))))"],{cwd:backend,maxBuffer:3e7}).toString());
const all=W.cut_list.flatMap(r=>r.variants.map(v=>({r,v})));

test('numbers beside a drawing never overlap and stay in order',()=>{
  const at=C.spread([0,2,3,50,99,100],11,0,110);
  for(let i=1;i<at.length;i++)assert.ok(at[i]-at[i-1]>=11-1e-9);
  assert.ok(at[0]>=0&&at.at(-1)<=110);assert.equal(C.spread([0,50,100],11,0,100)[1],50);
});
test('every face of every piece is drawn with all its marks and letters',()=>{
  for(const {v} of all)for(const view of v.views){
    const svg=C.viewSvg(view);
    assert.ok(!/NaN|undefined|Infinity/.test(svg));
    for(const m of view.marks.flat())assert.ok(svg.includes(`>${C.mm(m)}</text>`),`manca ${m}`);
    for(const i of view.items)if(!i.hidden)assert.ok(svg.includes(`class="tag"`)&&svg.includes(`>${i.letter}</text>`));
  }
});
test('a thin part is drawn thicker, a panel and the ends keep their shape',()=>{
  const post=all.find(x=>x.r.name==='Montante').v,end=post.views.find(C.isEnd),face=post.views.find(x=>!C.isEnd(x));
  assert.ok(C.viewScale(face).stretched&&!C.viewScale(end).stretched);
  const s=C.viewScale({face:'1',width:700,height:400});assert.equal(s.x,s.y);
});
test('a part of the scene finds its own drawing, by name and module',()=>{
  const {v}=all.find(x=>x.v.parts.length>1),p=v.parts[1];
  const at=C.findPart(W.cut_list,p.name,p.module);
  assert.ok(W.cut_list[at.row].variants[at.variant].parts.some(q=>q.name===p.name&&q.module===p.module));
  assert.ok(C.findPart(W.cut_list,p.name,'altro'));assert.equal(C.findPart(W.cut_list,'niente'),null);
});
test('CSV and paper carry the measures of the joints',()=>{
  const csv=C.cutListCsv(W.cut_list,W.hardware),html=C.workshopHtml('Prova <b>',W);
  assert.match(csv,/Mortasa .*profondità/);assert.match(csv,/Tenone .*lunghezza/);
  assert.equal(csv.split('\r\n').length,1+all.length+W.hardware.length);
  assert.equal(html.split('<section>').length-1,all.length);assert.ok(html.includes('Prova &lt;b&gt;')&&!html.includes('Prova <b>'));
  assert.equal(C.cutListCsv(W.cut_list.map(({variants,...r})=>r),[]).split('\r\n').length,1+W.cut_list.length);
});

test('a printed part divided for the printer leads to its own drawing',()=>{
  const rows=[{variants:[{parts:[{name:'Montante davanti',module:'m1'}]}]}];
  for(const n of ['Montante davanti','Montante davanti · pezzo 1/2','Montante davanti · spina Ø5 × 19 mm','Montante davanti · chiave a farfalla'])assert.deepEqual(C.findPart(rows,n,'m1'),{row:0,variant:0},n);
});
