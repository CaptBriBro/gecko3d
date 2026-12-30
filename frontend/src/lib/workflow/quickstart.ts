import type {CadObject,CircuitResult,Project} from '../models/project';
export type Shape='box'|'cylinder';
export interface Dimensions {width:number|undefined;depth:number|undefined;height:number|undefined;diameter:number|undefined}
export function dimensionError(shape:Shape,d:Dimensions):string|null{
 const entries=shape==='box'?[['Larghezza',d.width],['Profondità',d.depth],['Altezza',d.height]]:[['Diametro',d.diameter],['Altezza',d.height]];
 for(const [label,n] of entries)if(typeof n!=='number'||!Number.isFinite(n)||n<.1||n>1000)return `${label}: inserisci una misura tra 0,1 e 1.000 mm.`;
 return null;
}
export function makeSolid(shape:Shape,d:Dimensions,id:string):CadObject{
 const error=dimensionError(shape,d);if(error)throw Error(error);if(!id)throw Error('Identificativo mancante.');
 const params:CadObject['params']=shape==='box'?{width:d.width!,depth:d.depth!,height:d.height!}:{radius:d.diameter!/2,height:d.height!};
 return {id,name:shape==='box'?'Blocco rettangolare':'Cilindro',type:shape,params,position:[0,0,d.height!/2],rotation:[0,0,0],scale:[1,1,1],color:'#83b2d8',visible:true,cuts:[]};
}
export function cadFingerprint(shape:Shape,d:Dimensions){return JSON.stringify([shape,...(shape==='box'?[d.width,d.depth,d.height]:[d.diameter,d.height])]);}
export function electricalSummary(project:Project,result:CircuitResult){
 const unverified=project.instances.filter(i=>!project.components.find(c=>c.id===i.component_id)?.verified).map(i=>i.label);
 return {errors:result.warnings.filter(w=>w.severity==='error'),warnings:result.warnings.filter(w=>w.severity!=='error'),unverified,empty:project.instances.length===0||project.nets.length===0};
}
export function importError(file:{name:string;size:number}|null,scale:number|undefined,confirmed:boolean):string|null{
 if(!file)return 'Scegli un file GLB dal dispositivo.';
 if(!/\.glb$/i.test(file.name)||file.size<20||file.size>64*1024*1024)return 'Scegli un file GLB non vuoto, di massimo 64 MiB.';
 if(typeof scale!=='number'||!Number.isFinite(scale)||scale<=0||scale>1e6)return 'Inserisci quanti millimetri corrispondono a una unità del file.';
 if(!confirmed)return 'Conferma di aver verificato la scala e di voler importare il file localmente.';
 return null;
}
export function isCurrent(expected:string,current:string){return expected===current;}
