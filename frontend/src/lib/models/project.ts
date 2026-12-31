import type {Fits} from './fits';
import type {SpatialCablePath,SpatialDependencyState} from './placement';
import type {FacePartRecipe} from './face';
import type {JointSettings} from './joints';
import type {InterferenceReport} from './interference';
import type {AssemblyDefinition,AssemblyInstance} from './assemblyClasses';
import type {TemplateDefinition} from './templates';
import type {SplitPieceRecipe,MechanicalCommand} from './mechanical';
import type {Keepout,PackageRecipe} from './builder';
import type {RegionBox} from './design';
import type {AssistantHistoryEntry} from './assistant';
import type {BodyTimeline} from './parametric';
import type {Footprint,StepReference} from './assets';
import type {LayoutSettings} from './layout';
import type {TrackRecipe} from './track';
import type {FirmwareProject} from './firmware';
export type Kind='power_in'|'power_out'|'ground'|'input'|'output'|'bidirectional'|'passive'|'unknown';
export interface Evidence {page:number;excerpt:string;confirmed:boolean;document?:string|null;sha256?:string|null;box?:RegionBox|null}
export interface Pin {number:string;name:string;kind:Kind;voltage:number|null;x:number;y:number;evidence:Evidence|null;pad_evidence?:Evidence|null}
export interface Port {name:string;side:'front'|'back'|'left'|'right';offset:number;width:number;height:number;bottom:number;confirmed:boolean;evidence?:Evidence|null}
export interface Component {id:string;name:string;width:number;length:number;height:number;pcb_thickness:number;source:string;verified:boolean;evidence?:Evidence[];pins:Pin[];ports:Port[];footprint?:Footprint|null;step_model?:StepReference|null;datasheet_ids?:string[];keepouts?:Keepout[];package_recipe?:PackageRecipe|null}
export interface Instance {id:string;component_id:string;label:string;x:number;y:number;rotation:0|90|180|270;carrier?:string|null;carrier_method?:'pcb'|'perfboard';cable_pins?:string[];internal_ports?:string[];placement_locked?:boolean;elevation?:number}
export interface Endpoint {instance_id:string;pin:string}
export interface Net {id:string;name:string;color:string;endpoints:Endpoint[]}
export interface CableOpening {side:'front'|'back'|'left'|'right';offset:number;width:number;height:number;bottom:number}
export interface Settings {seal_width?:number;seal_inset?:number;seal_depth?:number;seal_clearance?:number;lid_countersink_diameter?:number;lid_countersink_depth?:number;corner_radius?:number;inner_corner_radius?:number;clearance:number;wall:number;floor:number;headroom:number;support:number;retention?:boolean;retention_clearance?:number;retention_width?:number;lid:number;lid_style?:'flat'|'lip'|'screws'|'snap'|'hinge'|'recess'|'slide';lip_height?:number;lid_clearance?:number;screw_diameter?:number;snap_beam_length?:number;snap_beam_thickness?:number;snap_beam_width?:number;snap_hook_depth?:number;hinge_pin_diameter?:number;cable_opening?:CableOpening|null}
export type Vec3=[number,number,number];
export interface CadObject {id:string;name:string;type:string;position:Vec3;rotation:Vec3;scale:Vec3;params:Record<string,number|number[][]>;color:string;visible:boolean;cuts:string[];template_id?:string;assembly_instance_id?:string;reference_kind?:'electronics';manufacturing_reference?:boolean;split_recipe?:SplitPieceRecipe;face_part_recipe?:FacePartRecipe;coupling_pin?:string;mechanical_group?:string;mechanical_role?:string;assembly_pose?:{position:Vec3;rotation:Vec3};mechanical_recipe?:MechanicalCommand;timeline?:BodyTimeline;joint_recipes?:Record<string,JointSettings>;spatial_managed_case?:boolean;generated_group?:'enclosure'|'hybrid_enclosure';generated_role?:'body'|'lid'|'pin'|'gasket';track_recipe?:TrackRecipe;track_piece?:string;castle_brick?:string;castle_variant?:number;castle_role?:string;print_segment?:{index:number;of:number;bed:number[]};print_frame?:Vec3;snap_faces?:{face:'+X'|'-X'|'+Y'|'-Y'|'+Z'|'-Z';label:string;inset:number;depth?:number;area?:number[];level?:number}[];ground?:boolean;see_through?:number;recipe_position?:Vec3;robot_rig?:RobotRig;robot_role?:string;terrarium_role?:string;terrarium_module?:string}
/** How a part of a robot moves, in its own frame. mass: grams and centre; touch: points that may rest on the ground, with their radius. */
export interface RobotRig {mass:number[];joints:{id:string;pivot:Vec3;axis:Vec3;angle:number;centre:number}[];touch?:number[][]}
export interface PackagePose {pivot:Vec3;rotation:Vec3;translation:Vec3}
export interface OrganicPlacement {id:string;asset_id:string;name:string;location:[number,number,number];rotation:[number,number,number];visible:boolean}
export interface Project {id:string;name:string;revision:number;method:'pcb'|'perfboard'|'jumper';package_mode?:boolean;package_poses?:Record<string,PackagePose>;spatial_cables?:SpatialCablePath[];spatial_dependencies?:SpatialDependencyState|null;components:Component[];instances:Instance[];nets:Net[];enclosure:Settings;cad_objects:CadObject[];cad_templates?:TemplateDefinition[];cad_assembly_templates?:AssemblyDefinition[];cad_assembly_instances?:AssemblyInstance[];layout?:LayoutSettings;assistant_history?:AssistantHistoryEntry[];organic_placements?:OrganicPlacement[];fits?:Fits|null;firmware?:FirmwareProject|null;schematic?:Record<string,{x:number;y:number;rotation:0|90|180|270}>}
export interface Mesh {id:string;color:string;opacity?:number;vertices?:number[][];triangles?:number[][];line?:number[][];radius?:number}
export interface MeshResult {meshes:Mesh[];errors:string[];interference?:InterferenceReport|null}
export interface Analysis {filename:string;page_count:number;pages:{page:number;text:string}[];pin_candidates:Evidence[];dimension_candidates:{values_mm:number[];evidence:Evidence}[];warnings:string[]}
export interface CircuitResult {warnings:{severity:string;message:string}[];wires:{net:string;color:string;points:number[][];estimated_length_mm:number}[];method:string;note:string}
export interface EnclosureResult {objects:CadObject[];printable_ids:string[];dimensions_mm:number[];warnings:string[]}
export const uid=()=>crypto.randomUUID();
export const newComponent=():Component=>({id:uid(),name:'Nuovo componente',width:18,length:22,height:5,pcb_thickness:1,source:'',verified:false,pins:[],ports:[]});
export const newPin=():Pin=>({number:'',name:'',kind:'unknown',voltage:null,x:0,y:0,evidence:null});
