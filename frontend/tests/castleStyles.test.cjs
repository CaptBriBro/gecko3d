const {test}=require('node:test');const assert=require('node:assert/strict');
const S=require('../.test-build-graph/editor/castleStyles.js');

// catalogue entries as served by backend cad/castle/styles.py (subset)
const RAW=[
 {id:'fiabesco',label:'Fiabesco',description:'d',masonry:{style:'ashlar',joint:.6,joint_depth:.5,bevel:.8,roughness:.45,size_variation:.4},modifier_preset:'fiabesco',roof:'peaked',roof_slope:58,crenellation:'guelfa',arch:'round',window:'arch',slit:'cross',decor:'banners',
  colors:{stone:'#dcc193',stone_dark:'#b99c6e',roof:'#b0402c',wood:'#9a6234',cloth:'#2f5d9b',metal:'#3d3a38'},options:{arch:'round',window:'arch',merlon_style:'guelfa',roof_slope:58,slit:'cross',flag:true},roofs:{round_tower:'cone',square_tower:'pyramid'},preview:['#dcc193','#b99c6e','#b0402c','#2f5d9b']},
 {id:'gotico',label:'Gotico',description:'d',masonry:{style:'ashlar',joint:.5,joint_depth:.5,bevel:.4,roughness:.3,size_variation:.3},modifier_preset:'squadrato',roof:'peaked',roof_slope:70,crenellation:'ghibellina',arch:'pointed',window:'pointed',slit:'cross',decor:'flags',
  colors:{stone:'#c2bdb2',stone_dark:'#99948b',roof:'#4a5562',wood:'#5a4030',cloth:'#3b2a5c',metal:'#3d3a38'},options:{arch:'pointed',window:'pointed',merlon_style:'ghibellina',roof_slope:70,slit:'cross',flag:true},roofs:{round_tower:'cone',square_tower:'pyramid'},preview:['#c2bdb2','#99948b','#4a5562','#3b2a5c']},
 {id:'classico',label:'Classico',description:'d',masonry:{style:'ashlar',joint:.5,joint_depth:.5,bevel:.5,roughness:.4,size_variation:.25},modifier_preset:'squadrato',roof:'flat',roof_slope:58,crenellation:'guelfa',arch:'round',window:'arch',slit:'cross',decor:'flags',
  colors:{stone:'#aaa69e',stone_dark:'#8a8680',roof:'#5d5a56',wood:'#6e5236',cloth:'#7a1c1c',metal:'#3d3a38'},options:{arch:'round',window:'arch',merlon_style:'guelfa',roof_slope:58,slit:'cross',flag:true},roofs:{round_tower:'none',square_tower:'none'},preview:['#aaa69e','#8a8680','#5d5a56','#7a1c1c']},
 {nope:true}
];
const STY=S.normalizeCastleStyles(RAW);const [FIAB,GOT,CLA]=STY;

test('normalizes the catalogue styles and drops broken entries',()=>{
  assert.deepEqual(STY.map(s=>s.id),['fiabesco','gotico','classico']);
  assert.equal(GOT.crenellation,'ghibellina');assert.equal(CLA.roofs.round_tower,'none');assert.equal(FIAB.preview.length,4);
  assert.deepEqual(S.normalizeCastleStyles(null),[]);
});

test('modifier signature matches the backend format',()=>{
  assert.equal(S.modifierSignature([{kind:'erode',amount:1.51,count:3},{kind:'warp',amount:.5472,count:3},{kind:'pits',amount:10}]),'erode:1.51:3|warp:0.547:3|pits:10:3');
});

test('restyle keeps plan, sizes, fits and user changes; look values follow the new style',()=>{
  const tower={kind:'castle_structure',structure:'round_tower',radius:24,height:16,clearance:.3,fits:{default:.25},style:'fiabesco',roof:'cone',
    masonry:{style:'ashlar',module:8,course:6,joint:.6,bevel:.8,roughness:.95},options:{sides:'E',arch:'round',window:'bifora',merlon_style:'guelfa'}};
  const drop=S.restyleCommand(tower,GOT,FIAB,{mode:'drop'});
  assert.equal(drop.style,'gotico');assert.equal(drop.radius,24);assert.equal(drop.clearance,.3);assert.deepEqual(drop.fits,{default:.25});
  assert.equal(drop.masonry.roughness,.95,'user-changed roughness kept');assert.equal(drop.masonry.module,8);
  assert.ok(!('bevel' in drop.masonry)&&!('roof' in drop)&&!('arch' in drop.options)&&!('merlon_style' in drop.options),'style values dropped for the backend to fill');
  assert.equal(drop.options.window,'bifora');assert.equal(drop.options.sides,'E');
  const fill=S.restyleCommand(tower,GOT,FIAB,{mode:'fill'});
  assert.equal(fill.roof,'cone');assert.equal(fill.options.arch,'pointed');assert.equal(fill.options.merlon_style,'ghibellina');assert.equal(fill.masonry.bevel,.4);assert.equal(fill.masonry.roughness,.95);
  assert.equal(tower.style,'fiabesco','input untouched');
  // no previous style: every look value is replaced (old castles)
  const flat=S.restyleCommand({...tower,style:null},CLA,null,{mode:'fill'});
  assert.equal(flat.roof,'none');assert.equal(flat.masonry.roughness,.4);assert.equal(flat.options.window,'arch');
  // decor keeps its own look
  const dec=S.restyleCommand({kind:'castle_structure',structure:'decor_banner',options:{end:'swallow'}},GOT,null,{mode:'fill'});
  assert.deepEqual(dec.options,{end:'swallow'});
});

test('bricks: shape kept, preset stacks follow the style, tuned stacks kept unless asked, locked never',()=>{
  const brick={kind:'castle_brick',shape:'custom',outline:[[0,0],[16,0],[16,8],[0,8]],variants:5,interlock:'studs',fits:{pin:.2},style:'fiabesco',
    masonry:{style:'ashlar',module:8,course:6},modifiers:[{kind:'erode',amount:1.2,count:0}],options:{modifier_preset:'fiabesco',modifier_sig:'erode:1.2:0',braccio:3}};
  const r=S.restyleCommand(brick,GOT,FIAB);
  assert.equal(r.modifiers,null);assert.ok(!('modifier_preset' in r.options)&&!('modifier_sig' in r.options));
  assert.deepEqual(r.outline,brick.outline);assert.equal(r.variants,5);assert.equal(r.interlock,'studs');assert.deepEqual(r.fits,{pin:.2});assert.equal(r.options.braccio,3);
  const tuned={...brick,modifiers:[{kind:'crack',amount:.4,count:2}]};
  assert.equal(S.tunedBricks(tuned),1);
  assert.deepEqual(S.restyleCommand(tuned,GOT,FIAB).modifiers,tuned.modifiers);
  assert.equal(S.restyleCommand(tuned,GOT,FIAB,{replaceModifiers:true}).modifiers,null);
  const locked={...tuned,options:{...tuned.options,lock_modifiers:true}};
  assert.equal(S.tunedBricks(locked),0);
  assert.deepEqual(S.restyleCommand(locked,GOT,FIAB,{replaceModifiers:true}).modifiers,tuned.modifiers);
  // a stack equal to a catalogue preset counts as a preset
  assert.ok(S.modifiersArePreset(tuned,[{id:'x',label:'x',description:'',modifiers:[{kind:'crack',amount:.4,count:2}]}]));
  // plain modifier preset
  const p=S.withModifierPreset(tuned,'bugnato');assert.equal(p.modifiers,null);assert.equal(p.options.modifier_preset,'bugnato');
});

test('castles: items and the quick-build brick restyled, recipe from the explicit fields',()=>{
  const lay={kind:'castle_layout',preset:'quick',style:'fiabesco',masonry:{module:8,roughness:.45},quick:{perimeter:[[0,0],[200,0],[200,150]],brick:{kind:'castle_brick',shape:'custom',modifiers:null,options:{}}},
    items:[{x:10,y:20,rotation:90,structure:{structure:'square_tower',style:'fiabesco',roof:'pyramid',options:{z:12}}}]};
  const r=S.restyleCommand(lay,CLA,FIAB,{mode:'fill'});
  assert.equal(r.masonry.roughness,.4);assert.deepEqual(r.quick.perimeter,lay.quick.perimeter);
  assert.equal(r.items[0].structure.roof,'none');assert.equal(r.items[0].structure.options.z,12);assert.equal(r.items[0].x,10);assert.ok(!('style' in r.items[0].structure));
  assert.equal(S.castleBricksOf(r).length,1);
  const obj={mechanical_recipe:{kind:'castle_layout',size:240},track_recipe:{command:{kind:'castle_layout',size:240,style:'gotico'},explicit:{style:'gotico',preset:'quick'}}};
  assert.deepEqual(S.restyleRecipe(obj),{style:'gotico',preset:'quick',kind:'castle_layout'});
  assert.equal(S.restyleRecipe({mechanical_recipe:{kind:'iris'}}),null);
  assert.equal(S.styleById(STY,'gotico'),GOT);assert.equal(S.styledMasonry({module:8,bevel:.6},GOT,null).bevel,.4);
});

test('new finishes: loose stones, inserts, plaster, arch ring and slab roof follow the style',()=>{
  const plain={inserts:0,insert_kind:'brick',plaster:0,plaster_depth:.8};
  const fiab={...RAW[0],masonry:{...RAW[0].masonry,...plain},options:{...RAW[0].options,arch_trim:'none',roof_cover:'tiles'}};
  const scro={...RAW[0],id:'scrostato',masonry:{...plain,style:'fieldstone',joint:.6,joint_depth:.7,bevel:.8,roughness:.6,size_variation:.55,plaster:.65},options:{...RAW[0].options,arch_trim:'brick',roof_cover:'slabs'}};
  const [A,B]=S.normalizeCastleStyles([fiab,scro]);
  assert.equal(B.colors.brick,'#a9573c');assert.equal(B.colors.plaster,'#e6dccb');
  const wall={kind:'castle_structure',structure:'wall_arch',style:'fiabesco',masonry:{...fiab.masonry,module:8},options:{arch_trim:'none',door_width:40,ruin:.3}};
  const r=S.restyleCommand(wall,B,A,{mode:'fill'});
  assert.equal(r.masonry.style,'fieldstone');assert.equal(r.masonry.plaster,.65);assert.equal(r.options.arch_trim,'brick');assert.equal(r.options.door_width,40);assert.equal(r.options.ruin,.3);
  const back=S.restyleCommand(r,A,B,{mode:'fill'});assert.equal(back.masonry.plaster,0);assert.equal(back.options.arch_trim,'none');
  const mine=S.restyleCommand({...wall,masonry:{...wall.masonry,inserts:.2}},B,A,{mode:'fill'});assert.equal(mine.masonry.inserts,.2,'user inserts kept');
});
