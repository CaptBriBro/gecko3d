import type {InterferenceReport} from './interference';
import type {AssemblyCommand} from './assemblyClasses';
import type {CadObject,Vec3,Project} from './project';
export interface TemplateDefinition {id:string;name:string;version:1;body:Omit<CadObject,'id'|'name'|'position'>;bindings:Record<string,string[]>;formulas?:Record<string,string>}
export type TemplateValues=Record<string,number>;
export type TemplateCommand=
 | AssemblyCommand
 | {kind:'define';object_id:string;name:string;bindings?:Record<string,string[]>|null;formulas?:Record<string,string>}
 | {kind:'instantiate';template:string;values:TemplateValues;name?:string|null;location?:Vec3;rotation?:Vec3|null}
 | {kind:'modify';object_id:string;values:TemplateValues}
 | {kind:'copy';object_id:string;values:TemplateValues;name?:string|null;location?:Vec3|null}
 | {kind:'detach';object_id:string}
 | {kind:'import';definition:TemplateDefinition};
export interface TemplateResult {project:Project;selected:string;interference?:InterferenceReport|null}
// Read the backend's explicit binding paths; this is display-only, never geometry generation.
export function readBinding(body:unknown,path:string):number|undefined {
 let node:unknown=body;const keys=path.split('.');
 for(const key of keys){if(Array.isArray(node)){node=node.find(x=>x?.id===key)}else if(node&&typeof node==='object'){node=(node as Record<string,unknown>)[key]}else return undefined;}
 return typeof node==='number'?node:undefined;
}
