import type {Shape,Dimensions} from './quickstart';
import type {Closure,BoxDimensions} from './easykit';
import type {EasyCase,AccessDraft,WallSide} from './easyEnclosure';
export type DraftData={kind:'cad';shape:Shape;dims:Dimensions}|{kind:'box';style:Closure;dims:BoxDimensions}|{kind:'electronics-case';dims:EasyCase;accesses:AccessDraft[]};
export type DraftKind=DraftData['kind'];
export interface DraftRecord {version:1;projectId:string;revision:number;updated:string;data:DraftData}
export interface DraftStorage {getItem(key:string):string|null;setItem(key:string,value:string):void;removeItem(key:string):void}
const MAX=16384;
const kinds=['cad','box','electronics-case'];
const obj=(x:unknown):Record<string,unknown>=>{if(x===null||typeof x!=='object'||Array.isArray(x))throw Error('Salvataggio non valido.');return x as Record<string,unknown>};
function keys(o:Record<string,unknown>,allowed:string[]){if(Object.keys(o).some(k=>!allowed.includes(k)))throw Error('Salvataggio con campi non riconosciuti.');}
function choice<T extends string>(x:unknown,allowed:readonly T[]):T{if(typeof x!=='string'||!allowed.includes(x as T))throw Error('Opzione salvata non riconosciuta.');return x as T;}
function number(x:unknown):number|undefined{if(x===null||x===undefined)return undefined;if(typeof x!=='number'||!Number.isFinite(x)||Math.abs(x)>1e6)throw Error('Misura salvata non valida.');return x;}
function fields<K extends string>(x:unknown,names:readonly K[]):Record<K,number|undefined>{const o=obj(x);keys(o,[...names]);return Object.fromEntries(names.map(k=>[k,number(o[k])])) as Record<K,number|undefined>;}
/** Only form values. Incomplete values stay unset, never silently defaulted. */
export function normalizeDraft(value:unknown):DraftData{
 const o=obj(value),kind=choice(o.kind,kinds as DraftKind[]);
 if(kind==='cad'){keys(o,['kind','shape','dims']);return {kind,shape:choice(o.shape,['box','cylinder'] as const),dims:fields(o.dims,['width','depth','height','diameter'] as const)};}
 if(kind==='box'){keys(o,['kind','style','dims']);return {kind,style:choice(o.style,['recess','slide','snap','hinge'] as const),dims:fields(o.dims,['width','length','height','wall','floor','lid','clearance','radius'] as const)};}
 keys(o,['kind','dims','accesses']);const d=obj(o.dims);keys(d,['style','wall','floor','headroom','clearance','lid']);const {style,...rest}=d;
 if(!Array.isArray(o.accesses)||o.accesses.length>8)throw Error('Massimo otto aperture salvate.');
 const accesses=o.accesses.map(a=>{const x=obj(a);keys(x,['side','shape','offset_mm','bottom_mm','width_mm','height_mm','margin_mm']);const {side,shape,...nums}=x;return {side:choice(side,['front','back','left','right'] as readonly WallSide[]),shape:choice(shape,['rectangle','circle'] as const),...fields(nums,['offset_mm','bottom_mm','width_mm','height_mm','margin_mm'] as const)};});
 return {kind,dims:{style:choice(style,['flat','lip'] as const),...fields(rest,['wall','floor','headroom','clearance','lid'] as const)},accesses};
}
export const draftStamp=(data:DraftData)=>JSON.stringify(normalizeDraft(data));
export function draftKey(projectId:string,kind:DraftKind){if(typeof projectId!=='string'||!projectId.trim()||projectId.length>200||!kinds.includes(kind))throw Error('Identità del progetto o attività non valida.');return `forma:guided-draft:v1:${encodeURIComponent(projectId)}:${kind}`;}
function checkRevision(n:unknown):number{if(typeof n!=='number'||!Number.isSafeInteger(n)||n<0)throw Error('Revisione del progetto non valida.');return n;}
export function decodeDraft(raw:string,projectId:string,kind:DraftKind):DraftRecord{if(raw.length>MAX)throw Error('Salvataggio troppo grande.');let o:Record<string,unknown>;try{o=obj(JSON.parse(raw))}catch{throw Error('Salvataggio danneggiato.');}keys(o,['version','projectId','revision','updated','data']);if(o.version!==1||o.projectId!==projectId)throw Error('Salvataggio di un altro progetto o versione.');const data=normalizeDraft(o.data);if(data.kind!==kind)throw Error('Attività salvata non corrispondente.');if(typeof o.updated!=='string'||!Number.isFinite(Date.parse(o.updated)))throw Error('Data del salvataggio non valida.');return {version:1,projectId,revision:checkRevision(o.revision),updated:o.updated,data};}
export function readDraft(storage:DraftStorage,projectId:string,kind:DraftKind){const raw=storage.getItem(draftKey(projectId,kind));return raw===null?null:decodeDraft(raw,projectId,kind);}
/** Compare raw slot to prevent knowingly replacing a newer draft. localStorage is not transactional across tabs. */
export function writeDraft(storage:DraftStorage,projectId:string,revision:number,data:DraftData,expected:string|null,updated=new Date().toISOString()){const normalized=normalizeDraft(data);const key=draftKey(projectId,normalized.kind);const record:DraftRecord={version:1,projectId,revision:checkRevision(revision),updated,data:normalized};const raw=JSON.stringify(record);decodeDraft(raw,projectId,normalized.kind);if(storage.getItem(key)!==expected)throw Error('Salvataggio modificato in un’altra scheda. Aggiorna prima lo stato.');storage.setItem(key,raw);return raw;}
export function removeDraft(storage:DraftStorage,projectId:string,kind:DraftKind,expected:string|null){const key=draftKey(projectId,kind);if(storage.getItem(key)!==expected)throw Error('Salvataggio modificato. Aggiorna prima lo stato.');storage.removeItem(key);}
