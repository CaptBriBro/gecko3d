import type {CadObject,Vec3} from './project';
export type JsonValue=number|string|boolean|null|JsonValue[]|{[key:string]:JsonValue};
export type AssemblyValue=number|string|boolean|null|JsonValue[];
export type AssemblyValues=Record<string,AssemblyValue>;
export type AnchorPoint=[number|string,number|string,number|string];
export interface PointMate {own:string;target:string;offset:Vec3}
export interface NestMate {axis:'x'|'y'}
export interface ModuleMate {mode:'rail'|'key'|'vertical';axis:'x'|'y'|'z';lower_index:number;upper_index:number;adapter?:Record<string,unknown>|null;offset:Vec3;signature:string;adapter_offset?:Vec3|null;key_parts?:Record<string,[Vec3,Vec3]>}
export interface CompositeChild {id:string;template_id:string;values?:AssemblyValues;expressions?:Record<string,string>;location?:{point:AnchorPoint}}
export interface AssemblyDefinition {id:string;name:string;version:1|2;predecessor_id?:string|null;source:'snapshot'|'generator'|'composite';parameters?:AssemblyValues;children?:CompositeChild[];members:CadObject[];recipe:Record<string,AssemblyValue>;bindings:Record<string,string[]>;formulas?:Record<string,string>;anchors?:Record<string,{point:AnchorPoint}>}
export interface SliderConstraint {axis:Vec3;origin:Vec3;minimum:number;maximum:number;travel:number}
export interface RevoluteConstraint {axis?:Vec3;pivot:Vec3;origin:Vec3;minimum:number;maximum:number;angle:number}
export interface GearCoupling {driver:string;driver_teeth:number;driven_teeth:number;internal:boolean;driver_zero:number;driven_zero:number}
export interface ParameterSource {source_instance:string;source_parameter:string}
export interface AffineParameterLink extends ParameterSource {scale:number;offset:number}
export type ElectronicDimension='width'|'length'|'height'|'pcb_thickness';
export interface ElectronicParameterSource {electronic_instance:string;dimension:ElectronicDimension;captured_value?:number;component_id?:string|null}
export type FormulaSource=ParameterSource|ElectronicParameterSource;
export interface FormulaParameterLink {expression:string;sources:Record<string,FormulaSource>}
export type ParameterLink=AffineParameterLink|FormulaParameterLink;
export interface AssemblyInstance {id:string;template_id:string;name:string;values:AssemblyValues;location:Vec3;members:string[];fingerprint:string;parent:string|null;slider?:SliderConstraint|null;revolute?:RevoluteConstraint|null;gear_coupling?:GearCoupling|null;mate?:PointMate|NestMate|ModuleMate|null;parameter_links?:Record<string,ParameterLink>}
export type AssemblyCommand=
 | {kind:'assembly_revise';template:string;name:string;changes:Record<string,unknown>}
 | {kind:'assembly_migrate';instance:string;template:string;values:AssemblyValues}
 | {kind:'assembly_define';name:string;object_ids:string[];bindings?:Record<string,string[]>|null;use_generator?:boolean;formulas?:Record<string,string>}
 | {kind:'assembly_composite';name:string;parameters:AssemblyValues;children:CompositeChild[];formulas?:Record<string,string>}
 | {kind:'assembly_generator';name:string;recipe:Record<string,AssemblyValue>;formulas?:Record<string,string>}
 | {kind:'assembly_instantiate';template:string;values:AssemblyValues;name?:string|null;location?:Vec3}
 | {kind:'assembly_parameter_link';instance:string;parameter:string;link:ParameterLink}
 | {kind:'assembly_parameter_unlink';instance:string;parameter:string}
 | {kind:'assembly_electronic_refresh'}
 | {kind:'assembly_transaction';updates?:{instance:string;values:AssemblyValues}[];refresh_electronics?:boolean;spatial?:Record<string,unknown>|null}
 | {kind:'assembly_update';instance:string;values:AssemblyValues;location?:Vec3|null}
 | {kind:'assembly_copy';instance:string;values:AssemblyValues;name?:string|null;location?:Vec3|null}
 | {kind:'assembly_attach';instance:string;parent?:string|null;offset?:Vec3|null}
 | {kind:'assembly_slider_define';instance:string;parent:string;axis:Vec3;minimum:number;maximum:number;travel:number;origin?:Vec3|null}
 | {kind:'assembly_slider_set';instance:string;travel:number}
 | {kind:'assembly_slider_release';instance:string}
 | {kind:'assembly_revolute_define';instance:string;parent:string;pivot?:Vec3|null;axis?:Vec3;minimum:number;maximum:number}
 | {kind:'assembly_revolute_set';instance:string;angle:number}
 | {kind:'assembly_revolute_release'|'assembly_gear_uncouple';instance:string}
 | {kind:'assembly_gear_couple';instance:string;driver:string;driver_teeth:number;driven_teeth:number;internal:boolean}
 | {kind:'assembly_detach'|'assembly_delete';instance:string}
 | {kind:'assembly_anchor_define';template:string;name:string;point:AnchorPoint}
 | {kind:'assembly_anchor_mate';instance:string;parent:string;own:string;target:string;offset:Vec3}
 | {kind:'assembly_nest_mate';instance:string;parent:string;axis:'x'|'y'}
 | {kind:'assembly_module_mate';instance:string;parent:string;mode:'rail'|'key'|'vertical';axis:'x'|'y'|'z';adapter?:Record<string,unknown>;lower_index?:number;upper_index?:number}
 | {kind:'assembly_anchor_release';instance:string}
 | {kind:'assembly_import';definition:AssemblyDefinition};
