import type {CadObject} from './project';
export interface JointSettings {lower_id:string;upper_id:string;automatic?:boolean;count?:number;kind:'peg'|'screw'|'tongue'|'trapezoid';width:number;length:number;taper:number;angle:number;replace_joint_id?:string|null;x:number;y:number;diameter:number;depth:number;clearance:number}
export interface JointResult {objects:CadObject[];joint_id:string;assembly_offset_z:number;warnings:string[]}
