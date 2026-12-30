const {test}=require('node:test');const assert=require('node:assert/strict');const G=require('../.test-build-graph/workflow/guidedBuild.js');const M=require('../.test-build-graph/editor/studioMenu.js');

const MASONRY={style:'ashlar',module:8,course:6,joint:.6,joint_depth:.5,bevel:.6,roughness:.5,size_variation:.35,seed:1};
const SERVICES={interior:false,floors:0,stairs:'none',roof_access:false,cable_shaft:false,raceway:false,cable_diameter:4,min_bend_radius:10,lights:'none',led_diameter:5,light_pipes:false,water:false,tube_diameter:6,electronics_bay:false,bay_size:[60,40,20],battery:'none',usb_port:false};
const MOAT={width:40,depth:12,floor:2.4,bank:'stone',seal:'groove',tube_diameter:6,flow:'loop'};
const baseLayout=()=>({kind:'castle_layout',preset:'custom',size:240,quick:null,items:[],masonry:{...MASONRY},services:{...SERVICES},moat:false,moat_settings:{...MOAT},options:{},layout:'assembly'});
const trackCtx=(o={})=>({families:['coaster','train','waterslide','car'],heightStep:20,minElevation:0,hasVehicles:true,closed:true,...o});
const item=(piece)=>({piece,options:{}});

test('every path has steps and dedicated menu tools reachable from the kit menus',()=>{
  assert.deepEqual(G.GUIDED_PATH_IDS,['track','castle','brick','terrarium']);
  assert.deepEqual(G.GUIDED_PATHS.terrarium.steps.map(s=>s.id),['model','frame','modules','sides','equipment','finish']);
  assert.deepEqual(G.GUIDED_PATHS.track.steps.map(s=>s.id),['family','shape','heights','vehicle','preview','advanced','finish']);
  assert.deepEqual(G.GUIDED_PATHS.castle.steps.map(s=>s.id),['style','perimeter','towers','brick','services','decor','advanced','print']);
  assert.deepEqual(G.GUIDED_PATHS.brick.steps.map(s=>s.id),['shape','modifiers','variants','advanced','print']);
  for(const id of ['guide-track','guide-castle','guide-brick','guide-terrarium']){assert.ok(M.TOOL_META[id]);assert.ok(M.GUIDE_TOOLS.has(id));}
  const tools=(menu)=>M.STUDIO_MENUS.find(m=>m.id===menu).items.filter(i=>i.kind==='tool').map(i=>i.id);
  assert.equal(tools('tracks')[0],'guide-track');
  assert.equal(tools('habitats')[0],'guide-terrarium');
  assert.equal(tools('castles')[0],'guide-castle');assert.ok(tools('castles').includes('guide-brick'));
});

test('navigation clamps, blocks Avanti on issues and only jumps up to the first problem',()=>{
  assert.equal(G.nextIndex('track',0,null),1);
  assert.equal(G.nextIndex('track',1,'manca'),1);
  assert.equal(G.nextIndex('track',6,null),6);
  assert.equal(G.prevIndex('track',0),0);
  assert.equal(G.prevIndex('castle',3),2);
  const st=G.stepState('brick',99);assert.equal(st.index,4);assert.ok(st.last);assert.equal(st.progress,1);
  assert.equal(G.stepState('brick',NaN).index,0);
  assert.equal(G.reachableIndex('castle',5,[null,'x',null,null,null,null,null]),1);
  assert.equal(G.reachableIndex('castle',5,[null,null,null,null,null,null,null]),5);
});

test('track shapes map to the presets the catalogue can build',()=>{
  const o=G.trackShapeOptions(['circle','oval','long-oval','explorer']);
  const by=Object.fromEntries(o.map(s=>[s.id,s]));
  assert.equal(by.oval.preset,'oval');assert.ok(by.oval.available);
  assert.equal(by.eight.available,false);
  assert.equal(by.levels.preset,'explorer');
  assert.equal(by.free.available,true);
  assert.equal(G.trackShapeOptions([]).find(s=>s.id==='free').available,true);
});

test('track shapes prefer curated examples by tag (Otto enabled when an example has it)',()=>{
  const curated=[{id:'family_oval',tags:['ovale','chiuso']},{id:'eight_x',tags:['otto','incrocio']},{id:'helix_tower',tags:['elica','più livelli']}];
  const by=Object.fromEntries(G.trackShapeOptions([...curated,'oval','explorer']).map(s=>[s.id,s]));
  assert.equal(by.oval.preset,'family_oval');
  assert.equal(by.eight.preset,'eight_x');assert.ok(by.eight.available);
  assert.equal(by.levels.preset,'helix_tower');
  assert.equal(by.free.preset,'explorer');
  const open=Object.fromEntries(G.trackShapeOptions([{id:'drop',tags:['aperto']}]).map(s=>[s.id,s]));
  assert.equal(open.free.preset,'drop');assert.equal(open.oval.available,false);
  const d=G.trackGuideDefaults('waterslide');
  assert.match(G.trackClosureNote({...d,shape:'levels',expectOpen:true},false),/aperto/);
  assert.match(G.trackClosureNote({...d,shape:'levels'},false),/non si chiude/);
});

test('track defaults + Avanti on every step produce valid layout and vehicle commands',()=>{
  const d={...G.trackGuideDefaults('train'),items:[item('straight'),item('curve')]};
  for(const s of G.GUIDED_PATHS.track.steps)assert.equal(G.trackStepIssue(s.id,d,trackCtx()),null,s.id);
  const {layout,vehicle}=G.trackGuideCommands(d);
  assert.equal(layout.kind,'track_layout');assert.equal(layout.family,'train');assert.equal(layout.vehicle,false);assert.equal(layout.layout,'print');assert.equal(layout.items.length,2);
  assert.notEqual(layout.items[0],d.items[0]);
  assert.equal(vehicle.kind,'track_vehicle');assert.equal(vehicle.modules,2);
  assert.equal(G.trackGuideCommands({...d,vehicle:false}).vehicle,null);
});

test('track step issues: empty circuit, floor, height step, vehicles',()=>{
  const d=G.trackGuideDefaults('coaster');
  assert.ok(G.trackStepIssue('shape',d,trackCtx()));
  assert.ok(G.trackStepIssue('family',d,trackCtx({families:['train']})));
  assert.match(G.trackStepIssue('heights',{...d,elevation:20},trackCtx({minElevation:40})),/40 mm/);
  assert.match(G.trackStepIssue('heights',{...d,elevation:30},trackCtx()),/multiplo di 20/);
  assert.ok(G.trackStepIssue('vehicle',d,trackCtx({hasVehicles:false})));
  assert.equal(G.trackStepIssue('vehicle',{...d,vehicle:false},trackCtx({hasVehicles:false})),null);
  assert.ok(G.trackStepIssue('vehicle',{...d,modules:13},trackCtx()));
  assert.match(G.trackClosureNote(d,true),/si chiude/);
  assert.match(G.trackClosureNote({...d,shape:'free'},false),/aperto/);
  assert.match(G.trackClosureNote(d,null),/controllando/);
});

test('castle defaults for every style and size pass every step and match the backend limits',()=>{
  for(const st of G.CASTLE_STYLES)for(const sz of G.CASTLE_SIZES){
    const d=G.castleGuideDefaults(st.id,sz.id,baseLayout(),'round_tower');
    for(const s of G.GUIDED_PATHS.castle.steps)assert.equal(G.castleStepIssue(s.id,d),null,`${st.id}/${sz.id}/${s.id}`);
    const q=d.layout.quick;
    assert.equal(q.perimeter.length,4);
    for(const [x,y] of q.perimeter){assert.ok(x%8===0&&y%8===0);}
    assert.ok(q.tower_radius>=8&&q.tower_radius<=400);
    assert.ok(q.wall_height>=2&&q.wall_height<=200);
    assert.ok(q.long_wall_tower_every>=0&&q.long_wall_tower_every<=2000);
    assert.ok(d.layout.size>=60&&d.layout.size<=2000);
    const c=G.castleGuideCommand(d);
    assert.equal(c.kind,'castle_layout');assert.equal(c.preset,'quick');assert.equal(c.options.build,d.build);
  }
});

test('habitat 120x50 castle: right footprint, intermediate towers, sections, habitat decor',()=>{
  const d=G.castleGuideDefaults('habitat','habitat',baseLayout(),'round_tower');
  const xs=d.layout.quick.perimeter.map(p=>p[0]),ys=d.layout.quick.perimeter.map(p=>p[1]);
  assert.equal(Math.max(...xs)-Math.min(...xs),1200);
  assert.equal(Math.max(...ys)-Math.min(...ys),496);
  assert.ok(d.layout.quick.long_wall_tower_every>0);
  assert.equal(d.build,'sections');
  assert.ok(d.decor.includes('habitat'));
  assert.equal(d.layout.services.interior,true);
  const small=G.castleGuideDefaults('classico','small',baseLayout(),'square_tower');
  assert.equal(small.build,'monolithic');assert.equal(small.layout.moat,true);assert.equal(small.layout.masonry.style,'rubble');
});

test('castle perimeter issues: too few points, short wall, crossing walls, lost gate',()=>{
  const d=G.castleGuideDefaults('fiabesco','small',baseLayout(),'round_tower');
  const withQ=(q)=>({...d,layout:{...d.layout,quick:{...d.layout.quick,...q}}});
  assert.ok(G.castleStepIssue('perimeter',withQ({perimeter:[[0,0]]})));
  assert.ok(G.castleStepIssue('perimeter',withQ({perimeter:[[0,0],[80,0]],closed:true})));
  assert.equal(G.castleStepIssue('perimeter',withQ({perimeter:[[0,0],[80,0]],closed:false})),null);
  assert.match(G.castleStepIssue('perimeter',withQ({perimeter:[[0,0],[4,0],[80,80]]})),/più corto/);
  assert.match(G.castleStepIssue('perimeter',withQ({perimeter:[[0,0],[80,80],[80,0],[0,80]]})),/incrociano/);
  assert.ok(G.castleStepIssue('towers',withQ({gate_edge:4})));
  assert.equal(G.castleStepIssue('towers',withQ({gate_edge:-1})),null);
});

test('auto decor: roofs on corners, banners off the gate wall, lanterns beside the gate',()=>{
  const d=G.castleGuideDefaults('fiabesco','small',baseLayout(),'round_tower');
  const entries=[{id:'decor_cone_roof',group:'',label:'',description:'',defaults:{}},{id:'decor_banner',group:'',label:'',description:'',defaults:{}},{id:'decor_lantern',group:'',label:'',description:'',defaults:{}}];
  const kind=(e)=>e.id.includes('roof')?'roof':e.id.includes('banner')?'heraldry':'light';
  const make=(e,x,y,rotation)=>({structure:{structure:e.id},x,y,rotation});
  const items=G.autoDecor(d.layout.quick,['roof','heraldry','light','habitat'],entries,kind,make,8);
  const count=(id)=>items.filter(i=>i.structure.structure===id).length;
  assert.equal(count('decor_cone_roof'),4);
  assert.equal(count('decor_banner'),3);
  assert.equal(count('decor_lantern'),2);
  for(const i of items){assert.ok(i.x%8===0&&i.y%8===0);}
  assert.equal(G.autoDecor({...d.layout.quick,tower:'none'},['roof'],entries,kind,make,8).length,0);
  assert.deepEqual(G.autoDecor({...d.layout.quick,perimeter:[[0,0]]},['roof'],entries,kind,make,8),[]);
});

test('brick steps: catalogue or drawn outline, variants range',()=>{
  const b={kind:'castle_brick',shape:'block',length:2,depth:1,height:1,radius:0,variants:4,outline:null,modifiers:null,interlock:'pins',clearance:.2,masonry:{...MASONRY},options:{},layout:'print'};
  for(const s of G.GUIDED_PATHS.brick.steps)assert.equal(G.brickStepIssue(s.id,b,['block']),null,s.id);
  assert.ok(G.brickStepIssue('shape',b,['other']));
  assert.ok(G.brickStepIssue('shape',{...b,shape:'custom',outline:[[0,0],[8,0]]},[]));
  assert.equal(G.brickStepIssue('shape',{...b,shape:'custom',outline:[[0,0],[8,0],[8,8]]},[]),null);
  assert.ok(G.brickStepIssue('variants',{...b,variants:0},['block']));
  assert.ok(G.brickStepIssue('variants',{...b,variants:25},['block']));
});

test('piece summary groups generated parts by name',()=>{
  const s=G.pieceSummary(['Binari · Rettilineo 1','Binari · Rettilineo 2','Binari · Curva 1','Torre']);
  assert.equal(s.total,4);
  assert.deepEqual(s.groups[0],{label:'Rettilineo',count:2});
  assert.ok(s.groups.some(g=>g.label==='Torre'));
});

test('towers thinner than the backend roof limit are blocked',()=>{
  const d=G.castleGuideDefaults('fiabesco','small',baseLayout(),'round_tower');
  assert.ok(d.layout.quick.tower_radius>=G.MIN_TOWER_RADIUS);
  const thin={...d,layout:{...d.layout,quick:{...d.layout.quick,tower_radius:24}}};
  assert.match(G.castleStepIssue('towers',thin),/sottili/);
  assert.equal(G.castleStepIssue('towers',{...thin,layout:{...thin.layout,quick:{...thin.layout.quick,tower:'none'}}}),null);
});

test('castle towers stay within one print section by default',()=>{
  for(const st of G.CASTLE_STYLES)for(const sz of G.CASTLE_SIZES){
    const q=G.castleGuideDefaults(st.id,sz.id,baseLayout(),'round_tower').layout.quick;
    assert.ok((q.wall_height+q.tower_extra_courses)*6<180,`${st.id}/${sz.id}`);
  }
});

test('brick option meta: known keys, guessed unknown keys, castle part labels',()=>{
  const C=require('../.test-build-graph/models/castle.js');const H=require('../.test-build-graph/editor/groupHelpers.js');
  assert.equal(C.brickOptionMeta('cima','smussata').type,'choice');
  assert.ok('ghibellina' in C.brickOptionMeta('cima','smussata').choices);
  assert.equal(C.brickOptionMeta('feritoia',true).type,'bool');
  assert.equal(C.brickOptionMeta('conci',9).max,41);
  for(const k of ['cima','feritoia','conci','bugna','sporto','spessore','scanalature','forma','altezza','croce','oculi','pendenza','toro','arco','braccio'])assert.ok(C.BRICK_OPTION_META[k],k);
  const g=C.brickOptionMeta('nuova_opzione',2);assert.equal(g.type,'number');assert.equal(g.label,'Nuova opzione');assert.ok(g.max>=2);
  assert.equal(C.brickOptionMeta('testo','x'),null);
  assert.equal(H.castlePartLabel({name:'Merlo 3',castle_brick:'merlon',castle_variant:2,castle_role:'Merlo'}),'Merlo · variante 3');
  assert.equal(H.castlePartLabel({name:'Cubo'}),null);
});
