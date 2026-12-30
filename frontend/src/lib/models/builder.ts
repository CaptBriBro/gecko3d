export interface DatasheetAsset {sha256:string;filename:string;pages:number;size:number}
export interface Keepout {name:string;kind:'antenna'|'mechanical'|'other';x:number;y:number;width:number;length:number;bottom:number;height:number}
export interface PackageBlock {name:string;kind:'box'|'cylinder';x:number;y:number;bottom:number;width:number;length:number;height:number}
export interface PackageRecipe {blocks:PackageBlock[];port_depth:number;include_ports:boolean}
export interface PadArray {pattern:'single'|'dual'|'grid';count:number;columns:number;pitch:number;row_spacing:number;kind:'thru_hole'|'smd';shape:'circle'|'rect';width:number;length:number;drill:number;side:'front'|'back'}
