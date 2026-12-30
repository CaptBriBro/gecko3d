import type {WorkflowPlan,WorkflowStep,UnifiedKind} from '../models/unified';

export const KINDS: readonly UnifiedKind[]=['project_patch','segment','shell','cavity','surface_grid','surface_opening','lattice','organic_enclosure','bent_tube','reducer','open_channel','manufacturing_analysis','print_job'];
export const LABELS:Record<UnifiedKind,string>={project_patch:'Modifica CAD/ECAD',segment:'Segmentazione',shell:'Guscio',cavity:'Cavità',surface_grid:'Griglia superficiale',surface_opening:'Foro o finestra',lattice:'Reticolo TPMS',organic_enclosure:'Vano ECAD',bent_tube:'Tubazione curva',reducer:'Riduttore',open_channel:'Condotto passante',manufacturing_analysis:'Analisi produzione',print_job:'Preparazione stampa'};
const MESH=new Set<UnifiedKind>(['segment','shell','cavity','surface_grid','surface_opening','lattice','organic_enclosure','open_channel']);
export const needsMesh=(kind:UnifiedKind)=>MESH.has(kind)||kind==='manufacturing_analysis'||kind==='print_job';
const idPattern=/^[a-z][a-z0-9_-]{0,31}$/;
const clone=<T>(v:T):T=>JSON.parse(JSON.stringify(v));
function isObject(v:unknown):v is Record<string,unknown>{return !!v&&typeof v==='object'&&!Array.isArray(v)}
/** Client structural checks only; Pydantic remains authoritative for all actions. */
export function graphErrors(value:unknown):string[]{
 if(!isObject(value)||!Array.isArray(value.steps))return ['Il piano deve contenere steps (array).'];
 const errors:string[]=[];const prior=new Map<string,UnifiedKind>();
 if(typeof value.message!=='string'||!value.message.trim()||value.message.length>5000)errors.push('Messaggio del piano non valido.');
 const questions=value.questions??[],warnings=value.warnings??[];
 for(const a of [questions,warnings])if(!Array.isArray(a)||a.length>20||a.some(x=>typeof x!=='string'||x.length>2000))errors.push('Domande o avvertenze non valide.');
 if(Array.isArray(questions)&&Boolean(value.steps.length)===Boolean(questions.length))errors.push('Fornire nodi oppure domande, non entrambi.');
 if(value.steps.length>8)errors.push('Massimo otto nodi.');
 for(const [i,s] of value.steps.entries()){
  const at=`Nodo ${i+1}`;
  if(!isObject(s)||typeof s.id!=='string'||!idPattern.test(s.id)||s.id==='root'||prior.has(s.id)){errors.push(`${at}: ID non valido o duplicato.`);continue;}
  if(typeof s.title!=='string'||!s.title.trim()||s.title.length>200)errors.push(`${at}: titolo non valido.`);
  if(!isObject(s.action)||!KINDS.includes(s.action.kind as UnifiedKind)){errors.push(`${at}: azione sconosciuta.`);continue;}
  const k=s.action.kind as UnifiedKind,project=s.project_from===undefined?'root':s.project_from,asset=s.asset_from??null,after=s.after===undefined?[]:s.after;
  if(project!=='root'&&(typeof project!=='string'||prior.get(project)!=='project_patch'))errors.push(`${at}: ingresso progetto non valido.`);
  if(needsMesh(k)?asset!=='root'&&(typeof asset!=='string'||!MESH.has(prior.get(asset)!)):asset!==null)errors.push(`${at}: ingresso mesh non valido.`);
  if(!Array.isArray(after)||new Set(after).size!==after.length||after.some(x=>typeof x!=='string'||!prior.has(x)))errors.push(`${at}: dipendenza di ordine non precedente o duplicata.`);
  if(s.surface_required!==undefined&&(typeof s.surface_required!=='boolean'||(s.surface_required&&!['surface_grid','surface_opening'].includes(k))))errors.push(`${at}: selezione superficie non valida.`);
  if(s.surface_source!=null&&(!isObject(s.surface_source)||!['surface_grid','surface_opening'].includes(k)||typeof s.surface_source.sha256!=='string'||! /^[0-9a-f]{64}$/.test(s.surface_source.sha256)||typeof s.surface_source.mm_per_unit!=='number'||!Number.isFinite(s.surface_source.mm_per_unit)||s.surface_source.mm_per_unit<=0||s.surface_source.mm_per_unit>1000000))errors.push(`${at}: riferimento superficie non valido.`);
  prior.set(s.id,k);
 }
 return errors;
}
export function parseGraph(raw:string):{plan:WorkflowPlan|null;errors:string[]}{try{const p=JSON.parse(raw);const errors=graphErrors(p);return {plan:errors.length?null:p,errors};}catch{return {plan:null,errors:['JSON non valido. Correggere il piano testuale.']}}}
export function inputChoices(plan:WorkflowPlan,id:string){const prior=plan.steps.slice(0,plan.steps.findIndex(n=>n.id===id));return {project:['root',...prior.filter(n=>n.action.kind==='project_patch').map(n=>n.id)],asset:['root',...prior.filter(n=>MESH.has(n.action.kind)).map(n=>n.id)],after:prior.map(n=>n.id)}}
export type Edit={type:'update';id:string;patch:Partial<Pick<WorkflowStep,'title'|'project_from'|'asset_from'|'after'|'action'|'surface_source'>>}|{type:'move';id:string;delta:-1|1}|{type:'remove';id:string}|{type:'add';kind:UnifiedKind;title?:string}|{type:'rename';id:string;newId:string};
export function editGraph(plan:WorkflowPlan,edit:Edit):WorkflowPlan{
 const initial=graphErrors(plan);if(initial.length)throw Error(initial.join(' '));const p=clone(plan);
 if(edit.type==='add'){
  if(p.steps.length>=8)throw Error('Massimo otto nodi.');
  if(p.questions?.length)throw Error('Risolvere prima le domande nel piano JSON.');
  let i=1;while(p.steps.some(n=>n.id===`step_${i}`))i++;
  const k=edit.kind,action={kind:k,...(k==='organic_enclosure'?{recipe:{},placement:{}}:{options:{}})};
  p.steps.push({id:`step_${i}`,title:edit.title??LABELS[k],project_from:'root',asset_from:needsMesh(k)?'root':null,after:[],action});
 }else{
  const i=p.steps.findIndex(n=>n.id===edit.id);if(i<0)throw Error('Nodo non trovato.');const n=p.steps[i];
  if(edit.type==='move'){const j=i+edit.delta;if(j<0||j>=p.steps.length)throw Error('Posizione non disponibile.');[p.steps[i],p.steps[j]]=[p.steps[j],p.steps[i]];}
  else if(edit.type==='remove'){if(p.steps.some(s=>s.project_from===n.id||s.asset_from===n.id||s.after?.includes(n.id)))throw Error('Nodo ancora utilizzato: scollegare prima le dipendenze.');if(p.steps.length===1)throw Error('Il piano deve contenere almeno un nodo.');p.steps.splice(i,1);}
  else if(edit.type==='rename'){if(!idPattern.test(edit.newId)||edit.newId==='root'||p.steps.some(s=>s.id===edit.newId&&s.id!==n.id))throw Error('Nuovo ID non valido.');const old=n.id;n.id=edit.newId;for(const s of p.steps){if(s.project_from===old)s.project_from=n.id;if(s.asset_from===old)s.asset_from=n.id;if(s.after)s.after=s.after.map(x=>x===old?n.id:x);}}
  else {Object.assign(n,clone(edit.patch));}
 }
 const errors=graphErrors(p);if(errors.length)throw Error(errors.join(' '));return p;
}
export type EdgeKind='project'|'asset'|'after';
export interface GraphEdge {from:string;to:string;kind:EdgeKind}
export function graphEdges(p:WorkflowPlan):GraphEdge[]{return p.steps.flatMap(n=>[{from:n.project_from??'root',to:n.id,kind:'project' as const},...(n.asset_from?[{from:n.asset_from,to:n.id,kind:'asset' as const}]:[]),...(n.after??[]).map(from=>({from,to:n.id,kind:'after' as const}))]);}
export function descendants(p:WorkflowPlan,id:string):string[]{const found=new Set<string>([id]);for(const n of p.steps){if(graphEdges({ ...p,steps:[n]}).some(e=>found.has(e.from)))found.add(n.id);}return p.steps.filter(n=>n.id!==id&&found.has(n.id)).map(n=>n.id);}

/** Click-to-connect ports use the same validated graph edit as the inspector. */
export function canConnectPort(p:WorkflowPlan,from:string,to:string,kind:EdgeKind):boolean{const n=p.steps.find(s=>s.id===to);if(!n||!outputPorts(p,from).includes(kind)||!inputChoices(p,to)[kind].includes(from))return false;return kind==='asset'?needsMesh(n.action.kind)&&n.asset_from!==from:kind==='project'?(n.project_from??'root')!==from:!(n.after??[]).includes(from);}
export function connectPort(p:WorkflowPlan,from:string,to:string,kind:EdgeKind):WorkflowPlan{
 const n=p.steps.find(s=>s.id===to);if(!n||!canConnectPort(p,from,to,kind))throw Error('Collegamento non compatibile: scegli una lavorazione precedente con il risultato richiesto.');
 if(kind==='after'&&(n.after??[]).includes(from))throw Error('Collegamento già presente.');
 const patch:Partial<WorkflowStep>=kind==='after'?{after:[...(n.after??[]),from]}:kind==='project'?{project_from:from}:{asset_from:from};
 // Keep provenance on changed inputs: the backend must reject stale coordinates.
 return editGraph(p,{type:'update',id:to,patch});
}
export function outputPorts(p:WorkflowPlan,id:string):EdgeKind[]{if(id==='root')return ['project','asset'];const s=p.steps.find(n=>n.id===id);if(!s)return [];return [...(s.action.kind==='project_patch'?['project' as const]:MESH.has(s.action.kind)?['asset' as const]:[]),'after'];}
