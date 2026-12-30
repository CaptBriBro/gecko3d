import type {MechanicalCommand,MechanicalResult} from '../models/mechanical';
import type {CadObject,Project,Endpoint,CircuitResult} from '../models/project';
export type Closure='recess'|'slide'|'snap'|'hinge';
export interface BoxDimensions {width:number|undefined;length:number|undefined;height:number|undefined;wall:number|undefined;floor:number|undefined;lid:number|undefined;clearance:number|undefined;radius:number|undefined}
export const boxDefaults=():BoxDimensions=>({width:60,length:44,height:24,wall:2.4,floor:2,lid:2.4,clearance:.25,radius:0});
export const closures=[{id:'recess',label:'Coperchio appoggiato',help:'Si solleva dall’alto. Non ha un fermo.'},{id:'slide',label:'Coperchio scorrevole',help:'Entra dal davanti; non ha un blocco anti-sfilamento.'},{id:'snap',label:'Coperchio a scatto',help:'Due linguette flessibili. Serve una prova di stampa e di apertura.'},{id:'hinge',label:'Coperchio con cerniera',help:'Tre pezzi, incluso un perno senza fermo. Verificare la ritenzione.'}] as const;
export function boxError(style:Closure,d:BoxDimensions):string|null{
 if(!closures.some(c=>c.id===style))return 'Scegli un tipo di coperchio.';
 const limits:[keyof BoxDimensions,string,number,number][]=[['width','Larghezza',25,300],['length','Profondità',25,300],['height','Altezza corpo',10,200],['wall','Parete',1.6,10],['floor','Fondo',1,10],['lid','Coperchio',1.2,10],['clearance','Gioco',.1,1],['radius','Raggio angoli',0,100]];
 for(const [k,l,min,max] of limits){const n=d[k];if(typeof n!=='number'||!Number.isFinite(n)||n<min||n>max)return `${l}: inserisci una misura tra ${min} e ${max} mm.`;}
 const {width:w,length:l,height:h,wall:t,floor:f,lid,clearance:g,radius:r}=d as RequiredBox;
 if(Math.min(w,l)-2*t<8||h-f<3)return 'Aumenta le dimensioni esterne o riduci gli spessori: il vano interno è troppo piccolo.';
 if(r>=Math.min(w,l)/2)return 'Riduci il raggio degli angoli: deve essere minore di metà del lato più corto.';
 if(style==='recess'&&(t/2-g<.5||h-f-lid-g<1))return 'Per appoggiare il coperchio aumenta parete o altezza, oppure riduci il gioco.';
 if(style==='slide'&&t/2-g<.5)return 'Aumenta la parete o riduci il gioco per ottenere guide sufficienti.';
 if(style==='snap'&&(h-f-12<1||t-.8-g<.7))return 'Per le linguette a scatto aumenta l’altezza o la parete.';
 return null;
}
type RequiredBox={ [K in keyof BoxDimensions]:number };
export function boxCommand(style:Closure,d:BoxDimensions):Extract<MechanicalCommand,{kind:'box_closure'}>{const e=boxError(style,d);if(e)throw Error(e);const v=d as RequiredBox;return {kind:'box_closure',style,width:v.width,length:v.length,height:v.height,wall:v.wall,floor:v.floor,lid:v.lid,clearance:v.clearance,corner_radius:v.radius,inner_corner_radius:-1,beam_length:12,beam_thickness:1.5,beam_width:10,hook_depth:.8,pin_diameter:3,layout:'print',replace_group:null};}
export function boxStamp(style:Closure,d:BoxDimensions){return JSON.stringify([style,d.width,d.length,d.height,d.wall,d.floor,d.lid,d.clearance,d.radius]);}
export function cavityDimensions(d:BoxDimensions){return {width:d.width!-2*d.wall!,length:d.length!-2*d.wall!,height:d.height!-d.floor!};}
/** Independent CAD kit: never carry existing project objects or dependencies to export. */
export function isolatedProject(p:Project):Project{return {id:p.id,name:'Contenitore indipendente',revision:0,method:'jumper',components:[],instances:[],nets:[],enclosure:p.enclosure,cad_objects:[]};}
export function kitParts(r:MechanicalResult,style:Closure){const count=style==='hinge'?3:2;const ids=new Set(r.printable_ids);if(ids.size!==count||r.printable_ids.length!==count||r.objects.length!==count||r.objects.some(o=>!ids.has(o.id)||!o.assembly_pose||!o.timeline||o.manufacturing_reference)||new Set(r.objects.map(o=>o.mechanical_role)).size!==count||!r.objects.some(o=>o.mechanical_role==='body')||!r.objects.some(o=>o.mechanical_role==='lid')||(style==='hinge'&&!r.objects.some(o=>o.mechanical_role==='pin')))throw Error('Il generatore non ha restituito tutti i pezzi attesi.');return r.objects;}
export function assembled(parts:CadObject[]):CadObject[]{return parts.map(o=>({...o,position:[...o.assembly_pose!.position],rotation:[...o.assembly_pose!.rotation]}));}
export const projectStamp=(p:Project)=>JSON.stringify(p);
export function wiringRestriction(p:Project):string|null{return p.package_mode||p.spatial_dependencies||p.spatial_cables?.length?'Questo progetto ha collegamenti o dipendenze spaziali. Usa l’editor elettronico completo per non alterare il layout.':null;}
export function freePins(p:Project,instanceId:string){const i=p.instances.find(i=>i.id===instanceId),c=p.components.find(c=>c.id===i?.component_id);return (c?.pins??[]).filter(pin=>!p.nets.some(n=>n.endpoints.some(e=>e.instance_id===instanceId&&e.pin===pin.number)));}
export function connectionDraft(p:Project,a:Endpoint,b:Endpoint,id:string):Project{
 const restriction=wiringRestriction(p);if(restriction)throw Error(restriction);if(!id||p.nets.some(n=>n.id===id)||p.nets.length>=200)throw Error('Non è possibile aggiungere un’altra rete.');if(a.instance_id===b.instance_id&&a.pin===b.pin)throw Error('Scegli due contatti differenti.');for(const e of [a,b])if(!freePins(p,e.instance_id).some(x=>x.number===e.pin))throw Error('Il contatto non esiste oppure è già collegato. Usa l’editor completo per estendere una rete.');
 let i=1;while(p.nets.some(n=>n.name.trim().toLowerCase()===`collegamento ${i}`))i++;
 return {...p,nets:[...p.nets,{id,name:`Collegamento ${i}`,color:'#68bda8',endpoints:[{...a},{...b}]}]};
}
export function canApplyConnection(expected:string,current:Project,result:CircuitResult|null,confirmed:boolean){return confirmed&&projectStamp(current)===expected&&!!result&&!result.warnings.some(w=>w.severity==='error')&&!wiringRestriction(current);}
