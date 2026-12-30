export interface FootprintPad {number:string;kind:'thru_hole'|'smd'|'connect'|'np_thru_hole';shape:string;x:number;y:number;width:number;length:number;rotation:number;drill:number[];layers:string[]}
export interface Footprint {name:string;filename:string;width:number;length:number;origin:number[];pads:FootprintPad[];warnings:string[];provisional?:boolean}
export interface StepReference {asset_id:string;filename:string;width:number;length:number;height:number;rotation:0|90|180|270;solids:number}
export interface Collision {first:string;second:string;status:'intersection'|'clear'|'possible'|'unavailable';method:'BRep'|'envelope';volume_mm3:number|null;message:string}
