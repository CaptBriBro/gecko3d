import type {Endpoint,Project} from './project';
export interface SchematicCommand {action:'connect'|'disconnect'|'rename'|'delete'|'merge'|'place';first?:Endpoint;second?:Endpoint;net_id?:string;other_net_id?:string;name?:string;places?:Record<string,{x:number;y:number;rotation:0|90|180|270}>}
export interface SchematicResult {project:Project;message:string}
export const endpointKey=(e:Endpoint)=>JSON.stringify([e.instance_id,e.pin]);

export interface ERCIssue {code:string;severity:'warning'|'error';message:string;net_id:string|null;pins:Endpoint[]}
export interface ERCReport {issues:ERCIssue[];net_count:number;pin_count:number;error_count:number;warning_count:number;note:string}
export interface PrototypeBoard {id:string;kind:'breadboard'|'perfboard'|'stripboard';rows:number;columns:number;pitch?:number;origin?:[number,number,number];split?:number|null;x_positions?:number[]|null;y_positions?:number[]|null;rotation?:0|90|180|270;margin?:number;thickness?:number;hole_diameter?:number|null;groups?:[number,number][][]|null;cuts?:[number,number][]}
export interface HoleRef {board:string;row:number;column:number}
export interface FootprintMount {instance_id:string;anchor:HoleRef;anchor_pin:string;source?:'pins'|'footprint';rotation?:0|90|180|270;side?:'top'|'bottom';tolerance?:number;lead_diameter?:number|null;standoff?:number}
export interface PrototypeRecipe {mounts?:FootprintMount[];boards:PrototypeBoard[];placements:{endpoint:Endpoint;hole:HoleRef}[];wires:{first:HoleRef;second:HoleRef;kind:'jumper'|'soldered_wire'|'solder_bridge'|'hybrid_wire'}[]}
export interface PrototypeGeometry {boards:{id:string;kind:PrototypeBoard['kind']|'terminal_block';terminals?:{column:number;position:number[];mode:'internal'|'solder'|'plug'}[];x_positions:number[];y_positions:number[];rect:number[];bounds:number[];rotation:number;origin:number[]}[];bodies:{instance_id:string;label:string;board:string;side:'top'|'bottom';rect:number[];bounds:number[];rotation:number;pins:{pin:string;row:number;column:number}[]}[];pins:(HoleRef&{instance_id:string;pin:string})[];issues:{code:string;severity:'error'|'warning';message:string}[];valid:boolean;unmodeled_instances:string[];note:string}
export interface PrototypeReport {geometry:PrototypeGeometry;boards:number;placed_pins:number;wires:{index:number;kind:string;straight_mm:number;termination_mm?:number}[];nets:{net_id:string;name:string;groups:number;missing:[string,string][];connected:boolean}[];issues:{code:string;severity:'error'|'warning';message:string}[];complete:boolean;note:string}

export interface PrototypeRoutingOptions {max_wire_length?:number;max_new_wires?:number;solder_pad_capacity?:number;prefer_solder_bridges?:boolean;suggest_strip_cuts?:boolean;allow_wired_strip_cuts?:boolean;max_new_cuts?:number;pair_budget?:number;max_bridge_span?:number}
export interface PrototypeRoutingReport {approval_token:string;status:'complete'|'partial'|'blocked';recipe:PrototypeRecipe;before:PrototypeReport;after:PrototypeReport;added:{net_id:string;wire:PrototypeRecipe['wires'][number];straight_mm:number}[];cuts_added:HoleRef[];diagnostics:{code:string;message:string;net_id?:string}[];candidate_checks:number;note:string}

export interface HybridTerminal {endpoint:Endpoint;mode:'internal'|'solder'|'plug'}
export interface HybridCarrier {id:string;kind:'pcb'|'module';instances:string[];terminals:HybridTerminal[];origin?:[number,number,number];rotation?:0|90|180|270}
export type HybridWire=PrototypeRecipe['wires'][number]&{first_terminal?:Endpoint|null;second_terminal?:Endpoint|null};
export type HybridRecipe=Omit<PrototypeRecipe,'wires'>&{carriers:HybridCarrier[];wires:HybridWire[]};
export interface HybridCarrierReport {id:string;kind:'pcb'|'module';terminals:(HybridTerminal&{column:number})[];internal_groups:number[][][];layout:import('./layout').LayoutReport|null}
export interface HybridCheck {carriers:HybridCarrierReport[];physical:PrototypeReport;erc:ERCReport;note:string}
export type HybridRoutingReport=Omit<PrototypeRoutingReport,'recipe'|'added'>&{recipe:HybridRecipe;added:{net_id:string;wire:HybridWire;straight_mm:number}[];carriers:HybridCarrierReport[];erc:ERCReport};

export interface HybridSpatialSettings {diameter?:number;clearance?:number;bend_radius?:number;max_length?:number;max_candidates?:number;max_bridge_span?:number;bridge_diameter?:number;case_clearance?:number;wall?:number;floor?:number;lid?:number;max_outer?:[number,number,number];supports?:{board:string;x:number;y:number;width?:number;length?:number;pilot_diameter?:number;pilot_depth?:number;confirmed_hole?:boolean}[];openings?:{side:'left'|'right'|'front'|'back';offset?:number;z:number;width?:number;height?:number}[];allow_unmodeled?:boolean}
export interface HybridSpatialRoute {index:number;kind:HybridWire['kind'];first:HoleRef;second:HoleRef;attempts:number;status:'routed'|'unrouted';length_mm?:number;bends?:number;centerline?:number[][];bounds?:number[];envelope_radius?:number;path?:import('./placement').SpatialCablePath}
export interface HybridSpatialReport {snapshot:string;status:'blocked'|'partial'|'routed'|'complete';physical:PrototypeReport;erc:ERCReport;carriers:HybridCarrierReport[];routes:HybridSpatialRoute[];diagnostics:{code:string;message:string}[];candidate_checks?:number;case:{outer_dimensions:number[];inner_bounds:number[];supports:{board:string;bounds:number[];pilot_diameter:number;pilot_depth:number}[];openings:NonNullable<HybridSpatialSettings['openings']>;cad_objects:import('./project').CadObject[];cad_project:Project;provisional:boolean;note:string}|null;note:string}
