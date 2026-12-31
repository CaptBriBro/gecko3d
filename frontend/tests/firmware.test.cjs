const {test}=require('node:test');const assert=require('node:assert/strict');
const F=require('../.test-build-graph/editor/firmwarePlan.js');
const M=require('../.test-build-graph/editor/studioMenu.js');

const state=(p={})=>({kind:'led',on:true,brightness:1,color:'#ff0000',pixels:null,angle:null,rpm:null,value:'',current_ma:5,volts:2,damaged:false,display:null,...p});
const comp=(id,pins)=>({id,name:id,width:5,length:5,height:8,pcb_thickness:1,source:'',verified:false,pins,ports:[]});
const def=(model,kind,pins=[])=>({model,label:model,category:'Luci',hint:'',component:comp('dev-'+model,[]),params:[{id:'color',label:'',unit:'',kind:'color',default:'#ff0000',min:null,max:null,step:null,options:null,live:false}],pins,visual:{kind,color:'#ff0000',size:[5,5,8]},sources:[],notes:''});
const library={devices:[def('led','led'),{...def('esp32c3','board'),category:'Schede'},{...def('lampada','lamp'),notes:'Umidità'}],examples:[],boards:['esp32c3']};
const project=(patch={})=>({id:'p',name:'P',revision:1,method:'jumper',components:[comp('dev-esp32c3',[{number:'5',name:'GPIO5',kind:'bidirectional'},{number:'1',name:'GND',kind:'ground'},{number:'6',name:'GPIO6',kind:'bidirectional'}]),comp('dev-led',[]),comp('dev-lampada',[])],
 instances:[{id:'b',component_id:'dev-esp32c3',label:'ESP32',x:0,y:0,rotation:0},{id:'l',component_id:'dev-led',label:'LED 1',x:20,y:0,rotation:0}],
 nets:[{id:'n',name:'N',color:'#fff',endpoints:[{instance_id:'b',pin:'5'},{instance_id:'l',pin:'1'}]}],cad_objects:[],enclosure:{},...patch});

test('names of files are checked and those from disk are cleaned',()=>{
  const files=[{name:'blink.ino',content:''}];
  assert.equal(F.fileNameProblem('config.h',files),'');
  assert.ok(F.fileNameProblem('../x.ino',files));assert.ok(F.fileNameProblem('BLINK.ino',files));assert.equal(F.fileNameProblem('blink.ino',files,'blink.ino'),'');
  assert.equal(F.cleanFileName('Luce città (2).INO'),'Luce_citta_2_.ino');assert.equal(F.cleanFileName('.txt').endsWith('.ino'),true);
  assert.equal(F.fileNameProblem(F.cleanFileName('-- è un file --.cpp'),[]),'');
  assert.deepEqual(F.putFile(files,'BLINK.ino','x').map(f=>[f.name,f.content]),[['blink.ino','x']]);
});
test('program, wiring and fixed values ask for a restart; the place in the scene and names do not',()=>{
  const p=F.withFirmware(project(),{files:[{name:'a.ino',content:'1'}]});const s=F.runSignature(p);
  const pose=F.poseFromHit({point:[1,2,3],normal:[0,0,1]});
  assert.equal(F.runSignature(F.patchDevice(p,'l',{pose})),F.runSignature(F.patchDevice(p,'l',{pose:null})));
  assert.equal(F.runSignature({...p,name:'altro',revision:9}),s);
  assert.notEqual(F.runSignature(F.withFirmware(p,{files:[{name:'a.ino',content:'2'}]})),s);
  assert.notEqual(F.runSignature({...p,nets:[]}),s);
  assert.notEqual(F.runSignature(F.patchDevice(p,'l',{params:{color:'#00ff00'}})),s);
});
test('device definitions follow the library component or the chosen model',()=>{
  const p=project();
  assert.deepEqual(F.projectDevices(library,p).map(d=>d.def?.model),['esp32c3','led']);
  assert.equal(F.deviceDef(library,F.patchDevice(p,'l',{model:'lampada'}),'l').model,'lampada');
  assert.equal(F.paramValue(F.projectDevices(library,p)[1],'color'),'#ff0000');
  assert.deepEqual(F.gpioChoices(p,library).map(c=>[c.value,c.label,c.used]),[['5','GPIO5',true],['6','GPIO6',false]]);
  const pins=(...roles)=>roles.map(r=>({number:r,name:r,role:r}));
  assert.deepEqual(F.signalPins(pins('vcc33','gnd','adc','pwm','free','sda','scl')).map(p=>p.number),['adc','pwm']);
  assert.deepEqual(F.signalPins(pins('load+','load-')).map(p=>[p.number,p.name]),[['signal','Comando']]);
  assert.deepEqual(F.signalPins(pins('free','gnd')),[]);
});
test('a sensor that measures the environment hides its own sliders',()=>{
  const p=[{id:'follow',kind:'bool',live:true},{id:'temperature',kind:'number',live:true},{id:'fault',kind:'bool',live:true},{id:'count',kind:'number',live:false}];
  assert.deepEqual(F.liveParams(p,()=>true).map(x=>x.id),['follow','fault']);
  assert.deepEqual(F.liveParams(p,()=>false).map(x=>x.id),['follow','temperature','fault']);
  assert.deepEqual(F.liveParams([p[1]],()=>true).map(x=>x.id),['temperature']);
});
test('search ignores accents and keeps the categories',()=>{
  assert.deepEqual(F.libraryGroups(library.devices).map(g=>[g.category,g.devices.length]),[['Luci',2],['Schede',1]]);
  assert.deepEqual(F.libraryGroups(library.devices,'umidita luci').flatMap(g=>g.devices.map(d=>d.model)),['lampada']);
  assert.deepEqual(F.libraryGroups(library.devices,'zzz'),[]);
});
test('removing a part from the circuit removes its simulated side too',()=>{
  const p=F.withFirmware(F.patchDevice(project(),'l',{params:{color:'#0000ff'}}),{board:'b'});
  const q=M.removeElectronicInstance(p,'l');assert.deepEqual(q.firmware.devices,{});assert.equal(q.firmware.board,'b');assert.ok(p.firmware.devices.l);
  assert.equal(M.removeElectronicInstance(p,'b').firmware.board,null);
  assert.equal('firmware' in M.removeElectronicInstance(project(),'l'),false);
});
test('clearing every simulated part leaves the rest of the project alone',()=>{
  const p=F.patchDevice(F.patchDevice(project(),'l',{}),'b',{}),q=['l','b'].reduce(M.removeElectronicInstance,p);
  assert.equal(q.instances.some(i=>i.id==='l'||i.id==='b'),false);assert.deepEqual(q.firmware.devices,{});
  assert.equal(q.nets.some(n=>n.endpoints.some(e=>e.instance_id==='l'||e.instance_id==='b')),false);assert.deepEqual(q.cad_objects,p.cad_objects);
});
test('poses: contact point, clean normal, turn, and link to a part of the scene',()=>{
  const a=F.poseFromHit({point:[1.23456,0,5],normal:[0.0002,-0.9999999,0]});
  assert.deepEqual([a.position,a.normal],[[1.235,0,5],[0,-1,0]]);
  assert.equal(F.turn(F.turn({...a,spin:170},45),0).spin,-145);
  const neon={id:'o',name:'Vano · Neon / tubo LED T5',manufacturing_reference:true,visible:true,position:[0,0,300],rotation:[0,0,0],scale:[1,1,1],params:{},cuts:[],color:'#fff',type:'track_part'};
  const p=project({cad_objects:[neon,{...neon,id:'c',name:'Clip per neon'}],instances:[...project().instances,{id:'k',component_id:'dev-lampada',label:'Lampada',x:0,y:0,rotation:0}]});
  const s=F.linkSuggestions(p,F.projectDevices(library,p));
  assert.equal(s.length,1);assert.equal(s[0].objectId,'o');
  const done=F.patchDevice(p,s[0].deviceId,{pose:F.poseOnObject(neon)});
  assert.equal(done.firmware.devices[s[0].deviceId].pose.object_id,'o');
  assert.equal(F.linkSuggestions(done,F.projectDevices(library,done)).some(x=>x.objectId==='o'),false);
});
test('the printed glass of a street lamp is offered to an LED, the post is not',()=>{
  const part=(id,name,mechanical_role)=>({id,name,mechanical_role,visible:true,position:[0,0,60],rotation:[0,0,0],scale:[1,1,1],params:{},cuts:[],color:'#fff',type:'track_part'});
  const p=project({cad_objects:[part('palo','Lampione · palo','scenery_lamp'),part('vetro','Lampione · vetro','scenery_glass')]});
  assert.deepEqual(F.linkSuggestions(p,F.projectDevices(library,p)).map(x=>[x.deviceId,x.objectId]),[['l','vetro']]);
});
test('a late backend slows the clock instead of asking for ever longer steps',()=>{
  assert.equal(F.stepLength(100,1),100);assert.equal(F.stepLength(4000,1),160);assert.equal(F.stepLength(0,10),500);assert.ok(F.stepLength(1e9,60)<=60000);
  assert.equal(F.pauseBefore(30),70);assert.equal(F.pauseBefore(500),0);
});
test('frames are played in order at the right pace and never pile up',()=>{
  const p=new F.FramePlayer();p.reset({a:state({on:false})},0);
  p.push([{t_ms:20,devices:{a:state({value:'1'})}},{t_ms:80,devices:{a:state({value:'2'}),b:state()}}],100);
  assert.equal(p.advance(.01,1),false);assert.equal(p.advance(.02,1),true);assert.equal(p.states.a.value,'1');
  p.advance(.06,1);assert.equal(p.states.a.value,'2');assert.ok(p.states.b);
  p.advance(5,1);assert.equal(p.time,100);assert.equal(p.advance(1,1),false);
  p.push([{t_ms:2000,devices:{a:state({value:'3'})}}],5000);p.advance(.001,1);assert.ok(5000-p.time<=400);assert.equal(p.states.a.value,'3');
});
test('serial text keeps whole recent lines',()=>{
  assert.equal(F.appendSerial('a\r\n','b\r\n'),'a\nb\n'.replace('a\n','a\r\n'));
  const t=F.appendSerial('x'.repeat(50)+'\n','ultima riga\n',20);assert.equal(t,'ultima riga\n');
  assert.equal(F.clockText(3725000),'1:02:05');assert.equal(F.clockText(65999),'01:05');
});
test('light: burnt or off parts are dark, the strongest win, strips give a mean colour',()=>{
  assert.equal(F.glow(state({damaged:true})),0);assert.equal(F.glow(state({on:false})),0);assert.equal(F.glow(state({brightness:3})),1);assert.equal(F.glow(undefined),0);
  assert.deepEqual(F.strongest([{id:1,power:.2},{id:2,power:0},{id:3,power:.9},{id:4,power:.2}],2).map(x=>x.id),[3,1]);
  assert.deepEqual(F.averageColor(['ff0000','000000']),{color:'#ff0000',level:.5});
  assert.deepEqual([...F.displayDots({width:16,height:2,bits:Buffer.from([0x80,0x01,0,0xff]).toString('base64')})].join(''),'1000000000000001'+'0000000011111111');
});
test('colouring never changes or injects text',()=>{
  const code='#include <Arduino.h>\n/* a < b */ int x = 0x1F; // <script>\nString s="<b>&amp;";\nvoid loop(){ if(x<3) delay(10); }';
  const html=F.highlightCpp(code);
  const back=html.replace(/<i class="[cspnkta]">|<\/i>/g,'').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
  assert.equal(back,code);assert.ok(!/<(?!i class="[cspnkta]">|\/i>)/.test(html));
  const m=F.lineMarks([{file:'a.ino',line:3,column:1,severity:'warning',message:'w'},{file:'a.ino',line:3,column:2,severity:'error',message:'e'},{file:'b.h',line:1,column:1,severity:'error',message:'x'}],'a.ino');
  assert.deepEqual([...m].map(([l,d])=>[l,d.message]),[[3,'e']]);
});

test('a battery with thickness, width and length is drawn at its own size',()=>{
  const p=(id,d)=>({id,label:id,unit:'mm',kind:'number',default:d,min:1,max:200,step:1,options:null,live:false});
  const lipo={...def('lipo_1s','battery'),params:[p('thickness',5),p('width',34),p('length',50)],visual:{kind:'battery',color:'#ccc',size:[34,50,5]}};
  assert.deepEqual(F.partSize(lipo,{}),[34,50,5]);
  assert.deepEqual(F.partSize(lipo,{thickness:8,width:30,length:60}),[30,60,8]);
  assert.deepEqual(F.partSize(lipo,{width:-3}),[34,50,5]);
  assert.deepEqual(F.partSize(def('led','led'),{width:99}),[5,5,8]);
});
