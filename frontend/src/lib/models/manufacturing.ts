import type {Project} from './project';
import type {LayoutIssue,PhysicalConnection} from './layout';
export interface BOMItem {component_id:string;name:string;quantity:number;references:string[];source:string;verified:boolean}
export interface MaterialItem {description:string;quantity:number;unit:string;note:string}
export interface ManufacturingReport {project_name:string;revision:number;method:Project['method'];bom:BOMItem[];materials:MaterialItem[];connections:PhysicalConnection[];issues:LayoutIssue[];steps:{title:string;instruction:string}[];planned_connections:number;unresolved_connections:number;total_wire_mm:number;ready_for_review:boolean;production_ready:boolean}
