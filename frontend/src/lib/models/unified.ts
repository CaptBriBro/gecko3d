import type {Project} from './project';
import type {OrganicAsset} from './organic';
export type UnifiedKind='project_patch'|'segment'|'shell'|'cavity'|'surface_grid'|'surface_opening'|'lattice'|'organic_enclosure'|'bent_tube'|'reducer'|'open_channel'|'manufacturing_analysis'|'print_job';
// Editable JSON is validated against the authoritative discriminated schema on the backend.
export interface UnifiedDraft {message:string;questions:string[];warnings:string[];action:({kind:UnifiedKind}&Record<string,unknown>)|null}
export interface UnifiedContext {project:Project;instruction:string;asset_id:string|null}
export interface UnifiedPackage {system:string;user:string;context_hash:string;transfer_hash:string;asset:OrganicAsset|null;note:string}
export interface UnifiedProposal {draft:UnifiedDraft;context_hash:string;model:string}
export interface UnifiedReviewRequest extends UnifiedContext {proposal:UnifiedProposal}
export interface UnifiedExecuteRequest extends UnifiedReviewRequest {review_hash:string;confirmed:boolean}
export interface UnifiedReview {review_hash:string;kind:UnifiedKind;output:'project'|'asset'|'report'|'zip';report:Record<string,unknown>;warnings:string[];blockers:string[];note:string}
export type UnifiedResult={output:'project';project:Project;review:UnifiedReview}|{output:'asset';asset:OrganicAsset;review:UnifiedReview}|{output:'report';review:UnifiedReview};

export interface SurfaceSource {sha256:string;mm_per_unit:number}
export interface WorkflowStep {surface_source?:SurfaceSource|null;surface_required?:boolean;id:string;title:string;project_from?:string;asset_from?:string|null;after?:string[];action:{kind:UnifiedKind}&Record<string,unknown>}
export interface WorkflowPlan {message:string;questions?:string[];warnings?:string[];steps:WorkflowStep[]}
export interface WorkflowRequest extends UnifiedContext {plan:WorkflowPlan;approved:string[]}
export interface WorkflowNode {id:string;title:string;project_from:string;asset_from:string|null;after:string[];project_state:string;source_sha256:string|null;approval_hash:string;review:UnifiedReview;output_asset?:OrganicAsset;output_project_state?:string}
export interface WorkflowReview {plan_hash:string;approved_count:number;total:number;complete:boolean;root_project_hash?:string;root_asset?:OrganicAsset|null;completed:WorkflowNode[];next:WorkflowNode|null;note:string}
export interface WorkflowPackage {system:string;user:string;transfer_hash:string;asset:OrganicAsset|null;note:string}

export interface EvidenceSelection {kind:'image'|'pdf';pages:number[];render_pages:boolean}
export interface EvidencePackage {system:string;user:string;destination:{id:string;model:string;adapter:string;base_url:string};records:Record<string,unknown>[];images:string[];transfer_hash:string;note:string}

export interface WorkflowCheckpointSummary {id:string;name:string;revision:number;updated:string;sha256:string;approved_count:number;total:number}
export interface WorkflowCheckpoint extends WorkflowCheckpointSummary {request:WorkflowRequest;evidence:EvidenceReceipt|null}
export interface WorkflowCheckpointAction {expected_revision:number;confirmed:boolean;selected:string[]}

export interface EvidenceReceipt {version:1;context_hash:string;plan_hash:string;transfer_hash:string;records:{kind:"image"|"pdf";source_sha256:string;pages:number[];images_sha256:string[]}[]}
