const {test}=require('node:test');const assert=require('node:assert/strict');const B=require('../.test-build-graph/models/printBed.js');const G=require('../.test-build-graph/workflow/guidedBuild.js');

test('parseBed follows the backend rules: cube or XxYxZ, 50–2000 mm',()=>{
  assert.deepEqual(B.parseBed('220x220x250'),[220,220,250]);
  assert.deepEqual(B.parseBed('256×256×256'),[256,256,256]);
  assert.deepEqual(B.parseBed('180'),[180,180,180]);
  assert.deepEqual(B.parseBed(300),[300,300,300]);
  for(const bad of ['',null,'40x220x250','220x220','220x220x2500','axbxc','220xx250']) assert.equal(B.parseBed(bad),null,String(bad));
  assert.equal(B.formatBed([220,220,250]),'220x220x250');
  assert.equal(B.bedLabel('220x220x250'),'220 × 220 × 250 mm');
  assert.equal(B.bedError('220x220x250'),'');
  assert.match(B.bedError('20x220x250'),/50 a 2000 mm/);
});

test('presets: the four common printers, default 220×220×250, custom otherwise',()=>{
  assert.deepEqual(B.BED_PRESETS.map(p=>p.id),['180x180x180','220x220x250','256x256x256','350x350x350']);
  assert.equal(B.DEFAULT_BED,'220x220x250');
  assert.equal(B.bedPresetId('256×256×256'),'256x256x256');
  assert.equal(B.bedPresetId('300x300x400'),'custom');
  assert.deepEqual(B.defaultPrintBed(),{fit:false,bed:'220x220x250'});
  assert.deepEqual(B.sanitizePrintBed({fit:true,bed:'10x10x10'}),{fit:true,bed:'220x220x250'});
  assert.deepEqual(B.sanitizePrintBed('junk'),{fit:false,bed:'220x220x250'});
});

test('withPrintBed always sends fit_bed and a valid bed, keeps other options',()=>{
  assert.deepEqual(B.withPrintBed({build:'sections'},{fit:true,bed:'256×256×256'}),{build:'sections',fit_bed:true,bed:'256x256x256'});
  assert.deepEqual(B.withPrintBed({bed:'old'},{fit:false,bed:'nope'}),{fit_bed:false});
  assert.deepEqual(B.printBedFromOptions({fit_bed:'true',bed:'350x350x350'}),{fit:true,bed:'350x350x350'});
  assert.equal(B.printBedFromOptions({build:'sections'}),null);
});

test('habitat castle splits by default until the user touches the box',()=>{
  const pb={fit:false,bed:'220x220x250'};
  assert.equal(B.effectivePrintBed(pb,false,true).fit,true);
  assert.equal(B.effectivePrintBed(pb,true,true).fit,false);
  assert.equal(B.effectivePrintBed(pb,false,false).fit,false);
  assert.equal(B.bedSplitApplies('round_tower'),true);
  for(const id of ['moat_straight','decor_tree','habitat_tube']) assert.equal(B.bedSplitApplies(id),false);
});

test('bed notes are told apart from the other generator notes',()=>{
  const notes=[
    'Mastio livello 1: diviso in 4 tessere (2×2) per il piano di stampa; 6 chiavi a farfalla a cavallo dei giunti (entrano dall\'alto nelle sedi dei muri, gioco 0.20 mm).',
    'Torre: 3 sezioni da 12 corsi (72 mm) con perni di centraggio Ø4.0 mm.',
    '⚠ 2 pezzi non entrano nel piano di stampa 220×220×250 mm (options «bed» per il tuo): «Tetto» 300×300×120 mm.',
    'Distinta: 120 mattoni'
  ];
  const s=B.splitBedNotes(notes);
  assert.equal(s.bed.length,3);
  assert.deepEqual(s.other,['Distinta: 120 mattoni']);
});

test('castleGuideCommand passes the print volume in the layout options',()=>{
  const MASONRY={style:'ashlar',module:8,course:6,joint:.6,joint_depth:.5,bevel:.6,roughness:.5,size_variation:.35,seed:1};
  const base={kind:'castle_layout',preset:'custom',size:300,items:[],masonry:MASONRY,moat:false,moat_settings:null,layout:'assembly',style:null,options:{},fits:null,quick:null};
  const d=G.castleGuideDefaults('fiabesco','small',base,'round_tower');
  const c=G.castleGuideCommand(d,null,{fit:true,bed:'256x256x256'});
  assert.equal(c.options.fit_bed,true);assert.equal(c.options.bed,'256x256x256');assert.equal(c.options.build,d.build);
  const plain=G.castleGuideCommand(d);
  assert.equal('fit_bed' in plain.options,false);
});

test('tracks: bed only when ticked and valid, reopened commands follow their bed',()=>{
  assert.equal(B.trackBed({fit:true,bed:'256×256×256'}),'256x256x256');
  assert.equal(B.trackBed({fit:false,bed:'256x256x256'}),null);
  assert.equal(B.trackBed({fit:true,bed:'10x10x10'}),null);
  assert.deepEqual(B.printBedFromTrack('180x180x180',{fit:false,bed:'220x220x250'}),{fit:true,bed:'180x180x180'});
  assert.deepEqual(B.printBedFromTrack(null,{fit:true,bed:'350x350x350'}),{fit:false,bed:'350x350x350'});
  assert.equal(B.trackFamilySplitsItself('aquatic'),true);
  assert.equal(B.trackFamilySplitsItself('coaster'),false);
  const notes=['Stampa: «Giro della morte» diviso in 3 tratti per il piatto 256×256×256 mm, 2 giunti interni con 4 spine Ø3 mm (incastro a pressione +0.10 mm); incolla le facce di taglio: il piano di corsa resta continuo.','Stampa: 2 pezzi superano un piatto da 256 mm: «Elica» 300×300×120 mm.','Circuito chiuso.'];
  assert.deepEqual(B.splitBedNotes(notes).other,['Circuito chiuso.']);
});

test('filament pins (role reference) are flagged as not printed',()=>{
  const out=B.markSpoolReferences([{id:'a',mechanical_role:'track'},{id:'b',mechanical_role:'pin'},{id:'c',mechanical_role:'reference'}]);
  assert.deepEqual(out.map(o=>!!o.manufacturing_reference),[false,false,true]);
});

test('trackGuideCommands sends bed on the layout only when given',()=>{
  const d={...G.trackGuideDefaults('train'),items:[{piece:'straight',options:{}}]};
  assert.equal(G.trackGuideCommands(d,null,'256x256x256').layout.bed,'256x256x256');
  assert.equal('bed' in G.trackGuideCommands(d).layout,false);
});
