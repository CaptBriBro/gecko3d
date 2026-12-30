import type {Project,PackagePose} from './project';
import type {LayoutReport} from './layout';
export interface PlacementSettings {objective:'compact'|'wiring'|'ports';gap:number;allow_rotate:boolean;allow_stack?:boolean;vertical_gap?:number;max_height?:number|null;max_width:number|null;max_length:number|null}
export interface PlacementMetrics {width:number;length:number;area:number;height:number;volume:number;levels:number;cable_mm:number;port_gap_mm:number;blocked_ports:number;errors:number;unrouted:number;fits:boolean}
export interface PlacementCandidate {name:string;project:Project;metrics:PlacementMetrics;layout:LayoutReport;warnings:string[]}
export interface PlacementResult {base_hash:string;before:PlacementMetrics;candidates:PlacementCandidate[];note:string}

export interface SpatialOptimizeSettings {gap:number;max_width:number;max_length:number;max_height:number;allow_vertical:boolean;allow_stack:boolean}
export interface SpatialCablePath {name:string;points:[number,number,number][];diameter:number;clearance:number;min_bend_radius?:number}
export interface SpatialCaseSettings {seal_width?:number;seal_inset?:number;seal_depth?:number;seal_clearance?:number;corner_radius?:number;inner_corner_radius?:number;clearance:number;wall:number;floor:number;lid:number;floor_supports?:boolean;support_width?:number;vertical_guides?:boolean;guide_clearance?:number;guide_height?:number;port_openings?:boolean;port_clearance?:number;check_extraction?:boolean;cable_saddles?:boolean;saddle_width?:number;saddle_wall?:number;cable_paths?:SpatialCablePath[]}
export interface SpatialMetrics {width:number;length:number;height:number;volume:number;footprint:number}
export interface SpatialOptimizeResult {project:Project;before:SpatialMetrics;after:SpatialMetrics;evaluated:number;locked:string[];warnings:string[]}
export interface SpatialCaseResult {project:Project;outer_dimensions:number[];printable_ids:string[];warnings:string[];mounting?:{supports:string[];guides:string[];cable_saddles?:string[];openings:string[];extraction:{unit:string;clear:boolean;obstacles:string[]}[];cables:{name:string;length_mm:number;clear:boolean;obstacles:string[]}[]}}

export interface PortRef {instance_id:string;name:string}
export interface SpatialMateSettings {fixed:PortRef;moving:PortRef;compatibility_confirmed:boolean;gap:number}
export interface SpatialRouteSettings {name:string;start:[number,number,number];end:[number,number,number];diameter:number;clearance:number;min_bend_radius?:number;margin:number;replace?:boolean}
export interface SpatialMateResult {project:Project;gap:number;warnings:string[]}
export interface SpatialRouteResult {project:Project;path:SpatialCablePath;report:{length_mm:number;clear:boolean;obstacles:string[]};expanded:number;warnings:string[]}

export interface CableTerminal {port:PortRef;offset:number}
export interface LinkedCable {name:string;start:CableTerminal;end:CableTerminal;diameter?:number;clearance?:number;min_bend_radius?:number;margin?:number}
export interface SpatialDependencyPlan {mates:SpatialMateSettings[];cables:LinkedCable[];case:SpatialCaseSettings|null}
export interface SpatialDependencyState {plan:SpatialDependencyPlan;fingerprint:string;case_hashes:Record<string,string>}
export interface SpatialDependencySettings {plan?:SpatialDependencyPlan|null;poses?:Record<string,PackagePose>}
export interface SpatialDependencyResult {project:Project;stages:string[];edges:string[][];case:Omit<SpatialCaseResult,'project'>|null;warnings:string[]}
