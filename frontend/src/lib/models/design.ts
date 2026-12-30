import type {Collision} from './assets';
import type {LayoutReport} from './layout';
import type {Project,Mesh,CircuitResult,PackagePose,Vec3} from './project';
export interface ProviderProfile {id:string;label:string;model:string;vision:boolean;ready:boolean}
export interface RegionBox {x0:number;y0:number;x1:number;y1:number}
export interface PageRegion extends RegionBox {page:number;kind:"pinout"|"dimensions"|"electrical"|"other"}
export interface PagePreview {filename:string;sha256:string;page:number;page_count:number;width:number;height:number;image:string;text:string;tables:{box:RegionBox;rows:string[][];truncated:boolean}[];warnings:string[]}
export interface DocumentSummary {id:string;filename:string;page_count:number;selected_pages:number[];sha256?:string|null;regions?:PageRegion[]}
export interface SourceRef {document:string;page:number;excerpt:string;box?:RegionBox|null}
export interface DraftPad {kind:"smd"|"thru_hole";shape:"circle"|"rect";width:number;length:number;drill?:number|null;rotation?:number;side:"front"|"back"|"both";source:SourceRef}
export interface DraftPin {number:string;name:string;kind:string;voltage:number|null;x:number|null;y:number|null;source:SourceRef|null;pad?:DraftPad|null}
export interface DraftPort {name:string;side:string;offset:number|null;width:number|null;height:number|null;bottom:number|null;source:SourceRef|null}
export interface DraftComponent {key:string;name:string;document:string;width:number|null;length:number|null;height:number|null;pcb_thickness:number|null;sources:SourceRef[];pins:DraftPin[];ports:DraftPort[]}
export interface DesignDraft {name:string;summary:string;components:DraftComponent[];instances:{key:string;component:string;label:string;x:number;y:number;rotation:number}[];nets:{name:string;endpoints:{instance:string;pin:string}[];rationale:string}[];questions:string[];warnings:string[]}
export interface DesignProposal {draft:DesignDraft;documents:DocumentSummary[];method:Project['method'];model:string}
export interface PromptPackage {system:string;user:string;documents:DocumentSummary[];method:Project['method'];images:string[]}
export interface SpatialStudy {bounds:number[]|null;electronics_bounds:number[]|null;units:{id:string;pose:PackagePose;bounds:number[];instance_ids:string[]}[];ports:{instance_id:string;name:string;center:Vec3;normal:Vec3;up?:Vec3;width:number;height:number;confirmed:boolean}[];unrouted_nets:string[];complete:boolean;tested_pairs:number;dependencies?:{stale:boolean;mates:number;cables:number;managed_case:boolean};cables?:{name:string;clear:boolean;complete:boolean;length_mm:number|null;obstacles:string[];error?:string}[]}
export interface AssemblyResult {spatial?:SpatialStudy;meshes:Mesh[];errors:string[];warnings:string[];circuit:CircuitResult;wires:{net:string;points:number[][];color:string}[];method:Project['method'];layout:LayoutReport;collisions?:Collision[];step_instances?:string[]}
export interface DesignResult {project:Project;assembly:AssemblyResult;base_hash:string;result_hash:string}
export interface DatasheetFile {file:File;pages:string;regions?:PageRegion[]}
export interface DesignInput {files:DatasheetFile[];instructions:string;method:Project['method'];vision:boolean;profile_id:string}
