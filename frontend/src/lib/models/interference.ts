export interface InterferenceIssue {first:string;second:string;first_name:string;second_name:string;status:'intersection'|'possible'|'clearance';volume_mm3:number|null;distance_mm?:number|null;message:string}
export interface InterferenceReport {issues:InterferenceIssue[];complete:boolean;tested_pairs:number;skipped:string[];minimum_clearance_mm?:number}

export interface SweepReport {samples:{travel:number;report:InterferenceReport;error?:string|null}[];unit?:'mm'|'deg';continuous:false;complete:boolean}
