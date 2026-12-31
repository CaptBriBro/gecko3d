const {test}=require('node:test');const assert=require('node:assert/strict');
const S=require('../.test-build-graph/editor/schematicSymbols.js');
const R=require('../.test-build-graph/editor/schematicRoute.js');

const pin=(number,name,kind='passive',x=0,y=0)=>({number,name,kind,voltage:null,x,y,evidence:null});
const comp=(id,name,pins)=>({id,name,width:5,length:5,height:5,pcb_thickness:1,source:'',verified:false,pins,ports:[]});
const board=comp('b','ESP32',[pin('3V3','3V3','power_out',-7,5),pin('GND','GND','ground',-7,2.5),pin('GPIO5','GPIO5','bidirectional',7,5),pin('GPIO6','GPIO6','bidirectional',7,2.5)]);
const led=comp('l','LED',[pin('A','A'),pin('K','K')]);
const onGrid=(s)=>s.pins.every(p=>p.x%10===0&&p.y%10===0);

test('symbols are chosen from the simulator kind and keep every pin on the grid',()=>{
  assert.equal(S.symbolKind(led,'led','led_red'),'led');
  assert.equal(S.symbolKind(comp('r','Resistenza',[pin('1','1'),pin('2','2')]),'part','resistor'),'resistor');
  assert.equal(S.symbolKind(comp('m','MOSFET',[pin('G','G'),pin('S','S'),pin('D','D')]),'part','mosfet'),'mosfet');
  const q=S.buildSymbol(comp('m','MOSFET',[pin('G','Gate (comando)'),pin('S','Source (GND)'),pin('D','Drain')]),'mosfet');
  assert.deepEqual(q.pins.map(p=>p.tag),['D','G','S']);
  assert.equal(S.buildSymbol(comp('m','MOSFET',[pin('1','x'),pin('2','y'),pin('3','z')]),'mosfet').kind,'box');
  assert.equal(S.symbolKind(comp('x','LED RGB',[pin('R','R'),pin('K','K'),pin('B','B'),pin('G','G')]),'rgb','led_rgb'),'box');
  assert.equal(S.symbolKind(comp('y','Resistenza',[pin('1','1'),pin('2','2')]),null,null),'resistor');
  for(const [c,k] of [[board,'board'],[led,'led'],[comp('m','MT3608',[pin('IN+','IN+','power_in'),pin('IN-','IN-','ground'),pin('OUT+','OUT+','power_out'),pin('OUT-','OUT-','ground')]),'box']]){
    const s=S.buildSymbol(c,k);assert.ok(onGrid(s),k);assert.equal(s.pins.length,c.pins.length);
  }
});

test('board pins sit in two columns in the order of the real board; module inputs left, outputs right',()=>{
  const s=S.buildSymbol(board,'board');
  assert.deepEqual(s.pins.filter(p=>p.dir==='l').map(p=>p.name),['3V3','GND']);
  assert.deepEqual(s.pins.filter(p=>p.dir==='r').map(p=>p.name),['GPIO5','GPIO6']);
  const m=S.buildSymbol(comp('m','MT3608',[pin('IN+','IN+','power_in'),pin('IN-','IN-','ground'),pin('OUT+','OUT+','power_out'),pin('OUT-','OUT-','ground')]),'box');
  assert.deepEqual(m.pins.filter(p=>p.dir==='r').map(p=>p.name),['OUT+','OUT-']);
});

test('turning a symbol turns its pins and their directions',()=>{
  const s=S.buildSymbol(led,'led');
  const [a]=S.pinsAt(s,{x:100,y:50,rotation:90},'l');
  assert.deepEqual([a.x,a.y,a.dir],[130,50,'r']);
  const [b]=S.pinsAt(s,{x:0,y:0,rotation:180},'l');
  assert.deepEqual([b.x,b.y,b.dir],[0,30,'d']);
});

test('wires form a tree with right angles and a dot where three wires meet',()=>{
  const pts=[{instance:'a',number:'1',x:0,y:0,dir:'r'},{instance:'b',number:'1',x:50,y:20,dir:'l'},{instance:'c',number:'1',x:0,y:40,dir:'r'}];
  const r=R.route(pts);
  assert.equal(r.paths.length,2);
  assert.ok(r.paths.every(p=>/^M[-\d.]+ [-\d.]+ (L|H|V)/.test(p)));
  assert.equal(R.route(pts.slice(0,1)).paths.length,0);
  const four=[...pts,{instance:'d',number:'1',x:0,y:20,dir:'r'}];
  assert.ok(R.route(four).dots.length>=1);
});

test('ground and busy supply nets become symbols and labels instead of wires',()=>{
  const kind=()=> 'ground';
  assert.equal(R.netStyle({id:'g',name:'GND',color:'',endpoints:[{instance_id:'a',pin:'1'},{instance_id:'b',pin:'1'}]},()=>'passive'),'ground');
  assert.equal(R.netStyle({id:'n',name:'NET_1',color:'',endpoints:[{instance_id:'a',pin:'1'},{instance_id:'b',pin:'1'}]},kind),'ground');
  const three=[{instance_id:'a',pin:'1'},{instance_id:'b',pin:'1'},{instance_id:'c',pin:'1'}];
  assert.equal(R.netStyle({id:'p',name:'5V',color:'',endpoints:three},()=>'power_in'),'power');
  assert.equal(R.netStyle({id:'p',name:'5V',color:'',endpoints:three.slice(0,2)},()=>'power_in'),'wire');
  assert.equal(R.netStyle({id:'s',name:'NET_2',color:'',endpoints:three},()=>'input',true),'power');
});

test('auto placement keeps saved positions, puts parts beside the pins they use and never overlaps them',()=>{
  const items=[{id:'b',sym:S.buildSymbol(board,'board')},{id:'l1',sym:S.buildSymbol(led,'led')},{id:'l2',sym:S.buildSymbol(led,'led')},{id:'z',sym:S.buildSymbol(led,'led')}];
  const nets=[{id:'n1',name:'NET_1',color:'',endpoints:[{instance_id:'b',pin:'GPIO5'},{instance_id:'l1',pin:'A'}]},{id:'n2',name:'NET_2',color:'',endpoints:[{instance_id:'b',pin:'GPIO6'},{instance_id:'l2',pin:'A'}]}];
  const at=R.autoPlace(items,nets,{gone:{x:0,y:0,rotation:0}});
  assert.equal(at.gone,undefined);
  assert.deepEqual(at.b,{x:0,y:0,rotation:0});
  const boardRight=S.boundsAt(items[0].sym,at.b)[2];
  assert.ok(at.l1.x>boardRight&&at.l2.x>boardRight);
  const boxes=items.map(i=>S.boundsAt(i.sym,at[i.id]));
  for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){const [a,b]=[boxes[i],boxes[j]];assert.ok(!(a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1]),`${items[i].id}/${items[j].id}`)}
  assert.ok(Object.values(at).every(p=>p.x%10===0&&p.y%10===0));
  const kept=R.autoPlace(items,nets,{l1:{x:-300,y:200,rotation:90}});
  assert.deepEqual(kept.l1,{x:-300,y:200,rotation:90});
});

test('a wire that cannot go straight walks around the parts in its way',()=>{
  const body=[[20,-40,80,40]];
  const a={instance:'a',number:'1',x:0,y:0,dir:'r'},b={instance:'b',number:'1',x:100,y:0,dir:'l'};
  const d=R.wire(a,b,body);
  const pts=[...d.matchAll(/[ML](-?[\d.]+) (-?[\d.]+)/g)].map(m=>[+m[1],+m[2]]);
  assert.deepEqual(pts[0],[0,0]);assert.deepEqual(pts.at(-1),[100,0]);
  for(let i=1;i<pts.length;i++){const [p,q]=[pts[i-1],pts[i]];assert.ok(p[0]===q[0]||p[1]===q[1],'right angles only');
    const [x0,x1,y0,y1]=[Math.min(p[0],q[0]),Math.max(p[0],q[0]),Math.min(p[1],q[1]),Math.max(p[1],q[1])];
    assert.ok(!(x0<79&&x1>21&&y0<39&&y1>-39),`segment ${p}→${q} crosses the part`)}
  assert.equal(R.wire(a,b,[]),'M0 0 L100 0');
});
