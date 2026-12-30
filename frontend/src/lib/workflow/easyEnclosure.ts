import type {Project,Settings,EnclosureResult,CadObject} from '../models/project';
export type EasyCase={wall:number|undefined;floor:number|undefined;headroom:number|undefined;clearance:number|undefined;lid:number|undefined;style:'flat'|'lip'};
export const caseDefaults=(p:Project):EasyCase=>({wall:p.enclosure.wall,floor:p.enclosure.floor,headroom:p.enclosure.headroom,clearance:p.enclosure.clearance,lid:p.enclosure.lid,style:p.enclosure.lid_style==='flat'?'flat':'lip'});
export function caseError(p:Project,d:EasyCase):string|null{
 if(!p.instances.length)return 'Inserisci almeno un componente.';
 if(p.instances.length>32)return 'Per più di 32 componenti usa il progettista completo.';
 if(p.enclosure.seal_width||p.enclosure.lid_countersink_diameter||p.enclosure.retention||p.package_mode||Object.keys(p.package_poses??{}).length||p.spatial_cables?.length||p.spatial_dependencies||p.instances.some(i=>i.carrier||i.elevation||i.internal_ports?.length||i.cable_pins?.length)||p.cad_objects.some(o=>o.generated_group||o.reference_kind==='electronics'||o.spatial_managed_case)||p.cad_assembly_instances?.length)return 'Il progetto ha un layout fisico avanzato o un case già generato. Usa il progettista completo.';
 const ranges:[keyof Omit<EasyCase,'style'>,string,number,number][]=[['wall','Parete',.6,20],['floor','Fondo',.6,20],['headroom','Spazio sopra',.2,100],['clearance','Spazio laterale',.1,20],['lid','Coperchio',.6,20]];
 for(const [k,l,a,b] of ranges){const v=d[k];if(typeof v!=='number'||!Number.isFinite(v)||v<a||v>b)return `${l}: inserisci una misura tra ${a} e ${b} mm.`;}
 if(d.style!=='flat'&&d.style!=='lip')return 'Scegli un coperchio.';
 return null;
}
export function caseDraft(p:Project,d:EasyCase):Project{const err=caseError(p,d);if(err)throw Error(err);const enclosure:Settings={...p.enclosure,wall:d.wall!,floor:d.floor!,headroom:d.headroom!,clearance:d.clearance!,lid:d.lid!,lid_style:d.style,seal_width:0,lid_countersink_diameter:0,retention:false};return {...JSON.parse(JSON.stringify(p)),enclosure};}
export function caseStamp(p:Project,d:EasyCase){return JSON.stringify([p,d]);}
export function caseParts(result:EnclosureResult):CadObject[]{const parts=result.objects.filter(o=>result.printable_ids.includes(o.id));if(parts.length!==2||new Set(result.printable_ids).size!==2||!parts.some(o=>o.generated_role==='body')||!parts.some(o=>o.generated_role==='lid')||result.dimensions_mm.length!==3||!result.dimensions_mm.every(n=>Number.isFinite(n)&&n>0))throw Error('Risultato contenitore incompleto.');return parts;}
/** Read-only preflight, not a physical or electrical certification. */
export function caseBlockers(layout:{issues:{severity:string;message:string}[]},circuit:{warnings:{severity:string;message:string}[]}):string[]{return [...layout.issues,...circuit.warnings].filter(x=>x.severity==='error').map(x=>x.message);}

export type WallSide='front'|'back'|'left'|'right';
export const sideLabels:Record<WallSide,string>={front:'Anteriore (−Y)',back:'Posteriore (+Y)',left:'Sinistra (−X)',right:'Destra (+X)'};
export type AccessDraft={side:WallSide;shape:'rectangle'|'circle';offset_mm:number|undefined;bottom_mm:number|undefined;width_mm:number|undefined;height_mm:number|undefined;margin_mm:number|undefined};
export type CaseAccess={side:WallSide;shape:'rectangle'|'circle';offset_mm:number;bottom_mm:number;width_mm:number;height_mm:number;margin_mm:number};
export type CasePort={component:string;name:string;side:WallSide;offset_mm:number;bottom_mm:number;width_mm:number;height_mm:number;gap_mm:number;confirmed:boolean};
export type CaseAccessResult=EnclosureResult&{ports:CasePort[];accesses:(CaseAccess&{removed_mm3:number;nominal_area_mm2:number})[]};
export function newAccess():AccessDraft{return {side:'back',shape:'circle',offset_mm:0,bottom_mm:undefined,width_mm:undefined,height_mm:undefined,margin_mm:1};}
export function accessError(rows:AccessDraft[]):string|null{if(rows.length>8)return 'Massimo otto aperture aggiuntive.';for(const [i,a] of rows.entries()){if(!Object.hasOwn(sideLabels,a.side)||!['rectangle','circle'].includes(a.shape))return `Apertura ${i+1}: scegli parete e forma.`;const checks:[number|undefined,number,number][]=[[a.offset_mm,-500,500],[a.bottom_mm,0,500],[a.width_mm,1,100],[a.margin_mm,.5,20]];if(a.shape==='rectangle')checks.push([a.height_mm,1,100]);if(checks.some(([v,lo,hi])=>typeof v!=='number'||!Number.isFinite(v)||v<lo||v>hi))return `Apertura ${i+1}: completa le misure nei limiti indicati.`;}return null;}
export function accessPayload(rows:AccessDraft[]):CaseAccess[]{const err=accessError(rows);if(err)throw Error(err);return rows.map(a=>({side:a.side,shape:a.shape,offset_mm:a.offset_mm!,bottom_mm:a.bottom_mm!,width_mm:a.width_mm!,height_mm:a.shape==='circle'?a.width_mm!:a.height_mm!,margin_mm:a.margin_mm!}));}
export function accessStamp(p:Project,d:EasyCase,rows:AccessDraft[]){return JSON.stringify([p,d,rows]);}
