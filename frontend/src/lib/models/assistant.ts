import type {TemplateCommand} from './templates';
import type {MechanicalCommand} from './mechanical';
import type {Project,MeshResult,Settings,PackagePose} from './project';
import type {AssemblyResult,DatasheetFile,DocumentSummary} from './design';
import type {SpatialOptimizeSettings,SpatialCaseSettings,SpatialMateSettings,SpatialRouteSettings} from './placement';
export interface ChatTurn {role:'user'|'assistant';text:string}
export interface AssistantHistoryEntry {id:string;timestamp:string;instruction:string;message:string;model:string;changes:string[];before:string;after_hash:string}
export type AssistantOperation =
 | {kind:"mate_spatial_ports";settings:SpatialMateSettings}
 | {kind:"route_spatial_cable";settings:SpatialRouteSettings}
 | {kind:"optimize_spatial_package";settings?:SpatialOptimizeSettings}
 | {kind:"generate_spatial_case";settings?:SpatialCaseSettings}
 | {kind:"set_package_pose";unit:string;pose:PackagePose|null}
 | {kind:'template';command:TemplateCommand}
 | {kind:'mechanical';command:MechanicalCommand}
 | {kind:'move_instance';instance_id:string;x:number;y:number;rotation:0|90|180|270;elevation?:number|null}
 | {kind:'add_instance';component_id:string;alias:string;label:string;x:number;y:number;rotation?:0|90|180|270}
 | {kind:'remove_instance';instance_id:string}
 | {kind:'set_net';net_id?:string|null;name:string;endpoints:{instance_id:string;pin:string}[]}
 | {kind:'remove_net';net_id:string}
 | {kind:'set_method';method:Project['method']}
 | {kind:'set_enclosure';changes:Partial<Settings>;clear_cable_opening?:boolean}
 | {kind:'generate_enclosure'}
 | {kind:'set_package_mode';enabled:boolean}
 | {kind:'assign_carrier';instance_id:string;carrier:string|null;carrier_method:'pcb'|'perfboard';cable_pins:string[];internal_ports:string[];placement_locked:boolean}
 | {kind:'optimize_placement';objective:'compact'|'wiring'|'ports';gap?:number;allow_rotate?:boolean;allow_stack?:boolean;vertical_gap?:number;max_height?:number|null;max_width?:number|null;max_length?:number|null}
 | {kind:'rename_project';name:string};
export interface AssistantDraft {message:string;operations:AssistantOperation[];questions:string[];warnings:string[]}
export interface AssistantInput {project:Project;instruction:string;conversation:ChatTurn[];vision:boolean;profile_id:string;files:DatasheetFile[]}
export interface AssistantPackage {system:string;user:string;images:string[];documents:DocumentSummary[];base_hash:string}
export interface AssistantProposal {draft:AssistantDraft;base_hash:string;instruction:string;model:string}
export interface AssistantPreview {result_hash:string;changes:string[];warnings:string[];blockers:string[];assembly:AssemblyResult;cad:MeshResult}
