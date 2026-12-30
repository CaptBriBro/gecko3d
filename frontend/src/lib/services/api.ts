import type {CaseAccess,CaseAccessResult} from '$lib/workflow/easyEnclosure';
import type {ProgressSnapshot,TrackedCall} from '$lib/workflow/progressLoader';
import type {WorkflowCheckpointSummary,WorkflowCheckpoint,WorkflowCheckpointAction,EvidenceReceipt} from '$lib/models/unified';
import type {EvidenceSelection,EvidencePackage} from '$lib/models/unified';
import type {WorkflowPlan,WorkflowRequest,WorkflowReview,WorkflowPackage} from '$lib/models/unified';
import type {UnifiedContext,UnifiedPackage,UnifiedProposal,UnifiedReviewRequest,UnifiedReview,UnifiedExecuteRequest,UnifiedResult} from '$lib/models/unified';
import type {PrintJobOptions,PrintJobReport,LatticeOptions,LatticeReport,LatticeResult,ManufacturingAnalysisOptions,ManufacturingAnalysisReport} from '$lib/models/organic';
import type {AccessRecipe,AccessReport} from '$lib/models/organic';
import type {OrganicPortRecipe,OrganicPortReport} from '$lib/models/organic';
import type {SealRecipe,SealReport,InsertRecipe,InsertReport} from '$lib/models/organic';
import type {AnchoredHingeRecipe,AnchoredHingeReport} from '$lib/models/organic';
import type {ClosureRecipe,ClosureReport,ClosureResult,PanelRetentionRecipe} from '$lib/models/organic';
import type {MountingRecipe,MountingReport,MountingResult} from '$lib/models/organic';
import type {OrganicEnclosureRequest,OrganicEnclosureReport,OrganicEnclosureResult} from '$lib/models/organic';
import type {BendRecipe,ReducerRecipe,OpenChannelRecipe,OpenChannelResult} from '$lib/models/organic';
import type {FluidRecipe,FluidBlock,FluidChannelResult} from '$lib/models/organic';
import type {CavityOptions,CavityResult} from '$lib/models/organic';
import type {ShellOptions,ShellResult,MeshGridOptions,MeshGridResult} from '$lib/models/organic';
import type {TripoStatus,TripoSettings,TripoPlan,TripoTask,TripoLibraryPage} from '$lib/models/tripo';
import type {OrganicPlacement} from '$lib/models/project';
import type {OrganicAsset,OrganicPart,SegmentMethod,SegmentResult,MeshTopology,CutResult,RepairResult,RigSuggestion,RigRecipe,RigInspection,RigResult} from '$lib/models/organic';
import type {ProductionRequest,ProductionReport,DCRecipe,DCReport,SpiceRecipe,SpiceReport} from '$lib/models/production';
import type {Point,SketchConstraint,SketchSolveResult,MixedProfile,MixedSolveResult} from '$lib/models/parametric';
import type {SweepReport,InterferenceReport} from '$lib/models/interference';
import type {TemplateCommand,TemplateResult} from '$lib/models/templates';
import type {MechanicalCommand,MechanicalResult} from '$lib/models/mechanical';
import type {TrackFamilyCatalog,TrackFamilyId,TrackLayoutItem,TrackPlan} from '$lib/models/track';
import type {SimRequest,SimResult,FitResult} from '$lib/editor/trackSim';
import type {CastleCatalog} from '$lib/models/castle';
import type {RobotControls,AddDeviceRequest,BoardPort,FirmwareCheck,FirmwareJob,FirmwareLibrary,FirmwareStatus,HttpAnswer,SessionResult,StepRequest,StepResult} from '$lib/models/firmware';
import type {RobotCatalog,RobotCommand,RobotPlan} from '$lib/models/robot';
import type {AdaptAnswer,AdaptRequest,SceneryCatalog,SceneryCommand,SceneryPlan} from '$lib/models/scenery';
import type {TerrariumCatalog,TerrariumCommand,TerrariumPlan,TerrariumWorkshop} from '$lib/models/terrarium';
import {decodeMesh} from '$lib/editor/meshCodec';
import type {JointSettings,JointResult} from '$lib/models/joints';
import type {PlacementSettings,PlacementResult,SpatialOptimizeSettings,SpatialOptimizeResult,SpatialCaseSettings,SpatialCaseResult,SpatialMateSettings,SpatialMateResult,SpatialRouteSettings,SpatialRouteResult,SpatialDependencySettings,SpatialDependencyResult} from '$lib/models/placement';
import type {DatasheetAsset,PadArray,PackageRecipe} from '$lib/models/builder';
import type {AssistantInput,AssistantPackage,AssistantDraft,AssistantProposal,AssistantPreview} from '$lib/models/assistant';
import type {Footprint,StepReference} from '$lib/models/assets';
import type {SchematicCommand,SchematicResult,ERCReport,PrototypeRecipe,PrototypeReport,PrototypeRoutingOptions,PrototypeRoutingReport,HybridRecipe,HybridCheck,HybridRoutingReport,HybridSpatialSettings,HybridSpatialReport} from '$lib/models/schematic';
import type {ManufacturingReport} from '$lib/models/manufacturing';
import type {LayoutReport} from '$lib/models/layout';
import type {ProviderProfile,DesignDraft,DesignProposal,DesignInput,PromptPackage,DesignResult,AssemblyResult,PagePreview,DatasheetFile} from '$lib/models/design';
import type {Project,Component,Analysis,CircuitResult,EnclosureResult,CadObject,MeshResult,PackagePose} from '$lib/models/project';
export interface PlanarFace {index:number;center_mm:[number,number,number];normal:[number,number,number];area_mm2:number}
export interface FaceMeasureResult {object_id:string;other_id:string|null;faces:PlanarFace[];other_faces:PlanarFace[]|null;angles:{first_index:number;second_index:number;normal_angle_deg:number;plane_angle_deg:number}[]}
export interface HingeDimensions {pin_diameter:number;radial_clearance:number;wall:number;central_length:number;knuckle_length:number;axial_clearance:number;leaf_length:number;leaf_thickness:number;mounting_diameter:number}
export interface HingeStudy {node:number;parent:number;origin_mm:number[];attachment_verified:boolean;motion:{clear_at_samples:boolean;samples:{position:number;interferences:{parts:string[];volume_mm3:number}[]}[]};parts:{name:string;volume_mm3:number}[];note:string}
export class ApiClient {
 private evidenceForm(c:UnifiedContext,profile_id:string,selections:EvidenceSelection[],files:File[],consent=false,transfer_hash?:string){const f=new FormData();f.append('context_json',JSON.stringify({...c,profile_id,selections,consent,transfer_hash}));for(const file of files)f.append('files',file);return f}
 evidencePrepare(c:UnifiedContext,p:string,s:EvidenceSelection[],files:File[]){return this.request<EvidencePackage>('/unified/workflow/evidence/prepare','POST',this.evidenceForm(c,p,s,files))}
 evidenceGenerateReceipt(c:UnifiedContext,p:string,s:EvidenceSelection[],files:File[],hash:string,consent:boolean){return this.request<{plan:WorkflowPlan;evidence:EvidenceReceipt}>('/unified/workflow/evidence/generate-receipt','POST',this.evidenceForm(c,p,s,files,consent,hash))}
 evidenceGenerate(c:UnifiedContext,p:string,s:EvidenceSelection[],files:File[],hash:string,consent:boolean){return this.request<WorkflowPlan>('/unified/workflow/evidence/generate','POST',this.evidenceForm(c,p,s,files,consent,hash))}
 evidenceTripoKit(project_id:string,files:File[],confirmed:boolean){const f=new FormData();f.append('project_id',project_id);f.append('confirmed',String(confirmed));for(const file of files)f.append('files',file);return this.request<Blob>('/unified/workflow/tripo-handoff','POST',f,true)}
 workflowCheckpointList(projectId:string){return this.request<WorkflowCheckpointSummary[]>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}`,'GET')}
 workflowCheckpointGet(projectId:string,id:string){return this.request<WorkflowCheckpoint>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}/${encodeURIComponent(id)}`,'GET')}
 workflowCheckpointSave(projectId:string,name:string,request:WorkflowRequest,existing?:{id:string;revision:number},evidence?:EvidenceReceipt|null){return this.request<WorkflowCheckpoint>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}${existing?'/'+encodeURIComponent(existing.id):''}`,existing?'PUT':'POST',{name,request,expected_revision:existing?.revision??null,evidence:evidence??null})}
 workflowCheckpointResume(projectId:string,id:string,revision:number){return this.request<WorkflowReview>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}/${encodeURIComponent(id)}/resume`,'POST',{expected_revision:revision,confirmed:false,selected:[]})}
 workflowCheckpointExport(projectId:string,id:string,action:WorkflowCheckpointAction){return this.request<Blob>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}/${encodeURIComponent(id)}/export`,'POST',action,true)}
 workflowCheckpointPublish(projectId:string,id:string,action:WorkflowCheckpointAction){return this.request<{asset:import('$lib/models/organic').OrganicAsset;reused:boolean;node:string}>(`/unified/workflow/checkpoints/${encodeURIComponent(projectId)}/${encodeURIComponent(id)}/publish`,'POST',action)}
 workflowPrepare(c:UnifiedContext){return this.request<WorkflowPackage>('/unified/workflow/prepare','POST',c)}
 workflowGenerate(c:UnifiedContext,profile_id:string,consent:boolean,transfer_hash:string){return this.request<WorkflowPlan>('/unified/workflow/generate','POST',{...c,profile_id,consent,transfer_hash})}
 workflowReview(c:WorkflowRequest){return this.request<WorkflowReview>('/unified/workflow/review','POST',c)}
 workflowSourcePreview(c:WorkflowRequest,target_id:string){return this.request<Blob>('/unified/workflow/source-preview','POST',{...c,target_id},true)}
 workflowPreview(c:WorkflowRequest,review_hash:string){return this.request<Blob>('/unified/workflow/preview','POST',{...c,review_hash},true)}
 workflowExport(c:WorkflowRequest,confirmed:boolean){return this.request<Blob>('/unified/workflow/export','POST',{...c,confirmed},true)}
 unifiedPrepare(c:UnifiedContext){return this.request<UnifiedPackage>('/unified/prepare','POST',c)}
 unifiedBind(c:UnifiedContext,draft:unknown){return this.request<UnifiedProposal>('/unified/bind','POST',{...c,draft})}
 unifiedGenerate(c:UnifiedContext,profile_id:string,consent:boolean,transfer_hash:string){return this.request<UnifiedProposal>('/unified/generate','POST',{...c,profile_id,consent,transfer_hash})}
 unifiedReview(c:UnifiedReviewRequest){return this.request<UnifiedReview>('/unified/review','POST',c)}
 unifiedPreviewMesh(c:UnifiedExecuteRequest){return this.request<Blob>('/unified/preview-mesh','POST',c,true)}
 unifiedExecute(c:UnifiedExecuteRequest){return this.request<UnifiedResult>('/unified/execute','POST',c)}
 unifiedExport(c:UnifiedExecuteRequest){return this.request<Blob>('/unified/execute','POST',c,true)}
 private printJobForm(project_id:string,asset_id:string,options:PrintJobOptions,action:string){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),action}))f.append(k,v);return f}
 organicPrintJobStudy(p:string,a:string,o:PrintJobOptions){return this.request<PrintJobReport>('/organic/print-job','POST',this.printJobForm(p,a,o,'study'))}
 organicPrintJobExport(p:string,a:string,o:PrintJobOptions){return this.request<Blob>('/organic/print-job','POST',this.printJobForm(p,a,o,'export'),true)}
 organicManufacturingAnalysis(project_id:string,asset_id:string,options:ManufacturingAnalysisOptions){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options)}))f.append(k,v);return this.request<ManufacturingAnalysisReport>('/organic/manufacturing-analysis','POST',f)}
 private latticeForm(project_id:string,asset_id:string,options:LatticeOptions,action:string,section_mm?:number,section_axis='z'){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),action,section_axis}))f.append(k,v);if(section_mm!==undefined)f.append('section_mm',String(section_mm));return f}
 organicLatticeStudy(project_id:string,asset_id:string,options:LatticeOptions){return this.request<LatticeReport>('/organic/lattice','POST',this.latticeForm(project_id,asset_id,options,'study'))}
 organicLatticePreview(project_id:string,asset_id:string,options:LatticeOptions,section_mm?:number,section_axis='z'){return this.request<Blob>('/organic/lattice','POST',this.latticeForm(project_id,asset_id,options,'preview',section_mm,section_axis),true)}
 organicLatticeSave(project_id:string,asset_id:string,options:LatticeOptions){return this.request<LatticeResult>('/organic/lattice','POST',this.latticeForm(project_id,asset_id,options,'save'))}
 organicLatticeExport(project_id:string,asset_id:string,options:LatticeOptions){return this.request<Blob>('/organic/lattice','POST',this.latticeForm(project_id,asset_id,options,'export'),true)}
 private portsForm(project_id:string,asset_id:string,recipe:OrganicPortRecipe,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicPortsStudy(p:string,a:string,r:OrganicPortRecipe){return this.request<OrganicPortReport>('/organic/ports','POST',this.portsForm(p,a,r,'study'))}
 organicPortsPreview(p:string,a:string,r:OrganicPortRecipe){return this.request<Blob>('/organic/ports','POST',this.portsForm(p,a,r,'preview'),true)}
 organicPortsExport(p:string,a:string,r:OrganicPortRecipe,s:string,c:boolean){return this.request<Blob>('/organic/ports','POST',this.portsForm(p,a,r,'export',s,c),true)}
 private sealInsertForm(project_id:string,asset_id:string,kind:'seal'|'insert'|'access',recipe:SealRecipe|InsertRecipe|AccessRecipe,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,kind,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicSealInsertStudy(p:string,a:string,k:'seal'|'insert'|'access',r:SealRecipe|InsertRecipe|AccessRecipe){return this.request<SealReport|InsertReport|AccessReport>('/organic/seal-insert','POST',this.sealInsertForm(p,a,k,r,'study'))}
 organicSealInsertPreview(p:string,a:string,k:'seal'|'insert'|'access',r:SealRecipe|InsertRecipe|AccessRecipe){return this.request<Blob>('/organic/seal-insert','POST',this.sealInsertForm(p,a,k,r,'preview'),true)}
 organicSealInsertExport(p:string,a:string,k:'seal'|'insert'|'access',r:SealRecipe|InsertRecipe|AccessRecipe,s:string,c:boolean){return this.request<Blob>('/organic/seal-insert','POST',this.sealInsertForm(p,a,k,r,'export',s,c),true)}
 private hingeAttachmentForm(project_id:string,asset_id:string,recipe:AnchoredHingeRecipe,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicHingeAttachmentStudy(p:string,a:string,r:AnchoredHingeRecipe){return this.request<AnchoredHingeReport>('/organic/hinge-attachment','POST',this.hingeAttachmentForm(p,a,r,'study'))}
 organicHingeAttachmentPreview(p:string,a:string,r:AnchoredHingeRecipe){return this.request<Blob>('/organic/hinge-attachment','POST',this.hingeAttachmentForm(p,a,r,'preview'),true)}
 organicHingeAttachmentExport(p:string,a:string,r:AnchoredHingeRecipe,s:string,c:boolean){return this.request<Blob>('/organic/hinge-attachment','POST',this.hingeAttachmentForm(p,a,r,'export',s,c),true)}
 private closureForm(project_id:string,asset_id:string,recipe:ClosureRecipe,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicClosureStudy(p:string,a:string,r:ClosureRecipe){return this.request<ClosureReport>('/organic/closure','POST',this.closureForm(p,a,r,'study'))}
 organicClosurePreview(p:string,a:string,r:ClosureRecipe){return this.request<Blob>('/organic/closure','POST',this.closureForm(p,a,r,'preview'),true)}
 organicClosureApply(p:string,a:string,r:ClosureRecipe,s:string,c:boolean){return this.request<ClosureResult>('/organic/closure','POST',this.closureForm(p,a,r,'apply',s,c))}
 organicClosureExport(p:string,a:string,r:ClosureRecipe,s:string,c:boolean){return this.request<Blob>('/organic/closure','POST',this.closureForm(p,a,r,'export',s,c),true)}
 organicRetainedPanel(p:string,r:PanelRetentionRecipe){const f=new FormData();f.append('project_id',p);f.append('recipe_json',JSON.stringify(r));return this.request<Blob>('/organic/retained-panel-kit','POST',f,true)}
 organicCartridgeKit(project_id:string,recipe:Record<string,unknown>){const f=new FormData();f.append('project_id',project_id);f.append('recipe_json',JSON.stringify(recipe));return this.request<Blob>('/organic/cartridge-kit','POST',f,true)}
 private mountingForm(project_id:string,asset_id:string,recipe:MountingRecipe,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicMountingStudy(project_id:string,asset_id:string,recipe:MountingRecipe){return this.request<MountingReport>('/organic/mounting','POST',this.mountingForm(project_id,asset_id,recipe,'study'))}
 organicMountingPreview(project_id:string,asset_id:string,recipe:MountingRecipe){return this.request<Blob>('/organic/mounting','POST',this.mountingForm(project_id,asset_id,recipe,'preview'),true)}
 organicMountingApply(project_id:string,asset_id:string,recipe:MountingRecipe,snapshot:string,confirmed:boolean){return this.request<MountingResult>('/organic/mounting','POST',this.mountingForm(project_id,asset_id,recipe,'apply',snapshot,confirmed))}
 organicMountingExport(project_id:string,asset_id:string,recipe:MountingRecipe,snapshot:string,confirmed:boolean){return this.request<Blob>('/organic/mounting','POST',this.mountingForm(project_id,asset_id,recipe,'export',snapshot,confirmed),true)}
 private organicEnclosureForm(project_id:string,asset_id:string,recipe:OrganicEnclosureRequest,action:string,snapshot='',confirmed=false){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),action,snapshot,confirmed:String(confirmed)}))f.append(k,v);return f}
 organicEnclosureStudy(project_id:string,asset_id:string,recipe:OrganicEnclosureRequest){return this.request<OrganicEnclosureReport>('/organic/enclosure','POST',this.organicEnclosureForm(project_id,asset_id,recipe,'study'))}
 organicEnclosurePreview(project_id:string,asset_id:string,recipe:OrganicEnclosureRequest){return this.request<Blob>('/organic/enclosure','POST',this.organicEnclosureForm(project_id,asset_id,recipe,'preview'),true)}
 organicEnclosureApply(project_id:string,asset_id:string,recipe:OrganicEnclosureRequest,snapshot:string,confirmed:boolean){return this.request<OrganicEnclosureResult>('/organic/enclosure','POST',this.organicEnclosureForm(project_id,asset_id,recipe,'apply',snapshot,confirmed))}
 organicEnclosureExport(project_id:string,asset_id:string,recipe:OrganicEnclosureRequest,snapshot:string,confirmed:boolean){return this.request<Blob>('/organic/enclosure','POST',this.organicEnclosureForm(project_id,asset_id,recipe,'export',snapshot,confirmed),true)}
 organicAdvancedFluidKit(project_id:string,kind:'bend'|'reducer',options:BendRecipe|ReducerRecipe){const f=new FormData();for(const [k,v] of Object.entries({project_id,kind,options_json:JSON.stringify(options)}))f.append(k,v);return this.request<Blob>('/organic/advanced-fluid-kit','POST',f,true)}
 organicOpenChannel(project_id:string,asset_id:string,options:OpenChannelRecipe){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'true'}))f.append(k,v);return this.request<OpenChannelResult>('/organic/open-channel','POST',f)}
 organicOpenChannelPreview(project_id:string,asset_id:string,options:OpenChannelRecipe,section_mm?:number,section_axis:'x'|'y'|'z'='z'){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'false',section_axis}))f.append(k,v);if(section_mm!==undefined)f.append('section_mm',String(section_mm));return this.request<Blob>('/organic/open-channel','POST',f,true)}
 organicFluidKit(project_id:string,options:FluidRecipe,block?:FluidBlock){const f=new FormData();f.append('project_id',project_id);f.append('options_json',JSON.stringify(options));if(block)f.append('block_json',JSON.stringify(block));return this.request<Blob>('/organic/fluidic-kit','POST',f,true)}
 organicChannel(project_id:string,asset_id:string,options:FluidRecipe){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'true'}))f.append(k,v);return this.request<FluidChannelResult>('/organic/channel','POST',f)}
 organicChannelPreview(project_id:string,asset_id:string,options:FluidRecipe,section_mm?:number,section_axis:'x'|'y'|'z'='z'){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'false',section_axis}))f.append(k,v);if(section_mm!==undefined)f.append('section_mm',String(section_mm));return this.request<Blob>('/organic/channel','POST',f,true)}
 organicCavity(project_id:string,asset_id:string,options:CavityOptions){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'true'}))f.append(k,v);return this.request<CavityResult>('/organic/cavity','POST',f)}
 organicCavityPreview(project_id:string,asset_id:string,options:CavityOptions,section_mm?:number,section_axis:'x'|'y'|'z'='z'){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'false',section_axis}))f.append(k,v);if(section_mm!==undefined)f.append('section_mm',String(section_mm));return this.request<Blob>('/organic/cavity','POST',f,true)}
 organicGrid(project_id:string,asset_id:string,options:MeshGridOptions){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'true'}))f.append(k,v);return this.request<MeshGridResult>('/organic/grid','POST',f)}
 organicGridPreview(project_id:string,asset_id:string,options:MeshGridOptions){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'false'}))f.append(k,v);return this.request<Blob>('/organic/grid','POST',f,true)}
 organicHingeStudy(project_id:string,asset_id:string,recipe:RigRecipe,node:number,dimensions:HingeDimensions,sample_step:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify({recipe,node,dimensions,sample_step})}))f.append(k,v);return this.request<HingeStudy>('/organic/hinge-study','POST',f)}
 organicHingePreview(project_id:string,asset_id:string,recipe:RigRecipe,node:number,dimensions:HingeDimensions,sample_step:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify({recipe,node,dimensions,sample_step})}))f.append(k,v);return this.request<Blob>('/organic/hinge-preview','POST',f,true)}
 organicHingeExport(project_id:string,asset_id:string,recipe:RigRecipe,node:number,dimensions:HingeDimensions,sample_step:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify({recipe,node,dimensions,sample_step})}))f.append(k,v);return this.request<Blob>('/organic/hinge-export','POST',f,true)}
 organicShell(project_id:string,asset_id:string,options:ShellOptions){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'true'}))f.append(k,v);return this.request<ShellResult>('/organic/shell','POST',f)}
 organicShellPreview(project_id:string,asset_id:string,options:ShellOptions,section_mm?:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,options_json:JSON.stringify(options),save:'false'}))f.append(k,v);if(section_mm!==undefined)f.append('section_mm',String(section_mm));return this.request<Blob>('/organic/shell','POST',f,true)}
 organicList(project_id:string){const f=new FormData();f.append('project_id',project_id);return this.request<OrganicAsset[]>('/organic/list','POST',f)}
 organicImport(project_id:string,file:File,name:string,mm_per_unit:number,source:string,stage:string,parent_id:string){const f=new FormData();for(const [k,v] of Object.entries({project_id,name,mm_per_unit:String(mm_per_unit),source,stage,parent_id}))f.append(k,v);f.append('file',file);return this.request<OrganicAsset>('/organic/import','POST',f)}
 organicParts(project_id:string,asset_id:string){const f=new FormData();f.append('project_id',project_id);f.append('asset_id',asset_id);return this.request<OrganicPart[]>('/organic/parts','POST',f)}
 organicIsolate(project_id:string,asset_id:string,node:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,node:String(node)}))f.append(k,v);return this.request<OrganicAsset>('/organic/isolate','POST',f)}
 organicSegment(project_id:string,asset_id:string,method:SegmentMethod,angle:number,regions:number,curvature_weight:number){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,method,angle:String(angle),regions:String(regions),curvature_weight:String(curvature_weight)}))f.append(k,v);return this.request<SegmentResult>('/organic/segment','POST',f)}
 organicAnalyzeMesh(project_id:string,asset_id:string){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id}))f.append(k,v);return this.request<MeshTopology>('/organic/analyze-mesh','POST',f)}
 organicCut(project_id:string,asset_id:string,nx:number,ny:number,nz:number,offset:number,side:'positive'|'negative'){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,nx:String(nx),ny:String(ny),nz:String(nz),offset:String(offset),side}))f.append(k,v);return this.request<CutResult>('/organic/cut','POST',f)}
 organicRepairPlanar(project_id:string,asset_id:string){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id}))f.append(k,v);return this.request<RepairResult>('/organic/repair-planar','POST',f)}
 organicRigSuggest(project_id:string,asset_id:string,root?:number){const f=new FormData();f.append('project_id',project_id);f.append('asset_id',asset_id);if(root!==undefined)f.append('root',String(root));return this.request<RigSuggestion>('/organic/rig-suggest','POST',f)}
 organicRigInspect(project_id:string,asset_id:string){const f=new FormData();f.append('project_id',project_id);f.append('asset_id',asset_id);return this.request<RigInspection>('/organic/rig-inspect','POST',f)}
 organicRigPreview(project_id:string,asset_id:string,recipe:RigRecipe){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),save:'false'}))f.append(k,v);return this.request<Blob>('/organic/rig-pose','POST',f,true)}
 organicRigSave(project_id:string,asset_id:string,recipe:RigRecipe){const f=new FormData();for(const [k,v] of Object.entries({project_id,asset_id,recipe_json:JSON.stringify(recipe),save:'true'}))f.append(k,v);return this.request<RigResult>('/organic/rig-pose','POST',f)}
 tripoStatus(){return this.request<TripoStatus>('/tripo/status')}
 tripoConnect(){return this.request<TripoStatus>('/tripo/connect','POST',new FormData())}
 tripoLogout(){return this.request<TripoStatus>('/tripo/logout','POST',new FormData())}
 tripoSaveSettings(s:TripoSettings){return this.request<TripoSettings>('/tripo/settings','PUT',s)}
 tripoApproveHost(host:string){return this.form<TripoSettings>('/tripo/storage-hosts/approve',{host})}
 tripoProposeGeneration(views:Partial<Record<'front'|'left'|'back'|'right',File>>){const f=new FormData();for(const [k,v] of Object.entries(views))if(v)f.append(k,v);return this.request<TripoPlan>('/tripo/generate/propose','POST',f)}
 tripoApproveGeneration(plan_id:string){return this.form<TripoTask>('/tripo/generate/approve',{plan_id,confirmed:'true'})}
 tripoProposeTexture(ref:string,pbr:boolean){return this.form<TripoPlan>('/tripo/texture/propose',{ref,pbr:String(pbr)})}
 tripoApproveTexture(plan_id:string){return this.form<TripoTask>('/tripo/texture/approve',{plan_id,confirmed:'true'})}
 tripoCancelPlan(plan_id:string){return this.form<{ok:boolean}>('/tripo/plans/cancel',{plan_id})}
 tripoTask(ref:string){return this.request<TripoTask>('/tripo/tasks/'+encodeURIComponent(ref))}
 tripoLibrary(project_id:string,cursor?:string|null){const q=new URLSearchParams({project_id});if(cursor)q.set('cursor',cursor);return this.request<TripoLibraryPage>('/tripo/library?'+q)}
 tripoPreview(ref:string){return this.request<Blob>('/tripo/library/'+encodeURIComponent(ref)+'/preview','GET',undefined,true)}
 tripoProposeImport(ref:string){return this.form<TripoPlan>('/tripo/import/propose',{ref})}
 tripoApproveImport(project_id:string,plan_id:string,size_mm:number,name:string){return this.form<OrganicAsset>('/tripo/import/approve',{project_id,plan_id,size_mm:String(size_mm),name,confirmed:'true'})}
 organicPlacementCreate(project_id:string,asset_id:string){return this.form<OrganicPlacement>('/organic/placements/create',{project_id,asset_id})}
 organicPlacementVersions(project_id:string,asset_id:string){return this.form<OrganicAsset[]>('/organic/placements/versions',{project_id,asset_id})}
 organicPlacementSwitch(project_id:string,placement_id:string,asset_id:string){return this.form<OrganicPlacement>('/organic/placements/switch',{project_id,placement_id,asset_id})}
 private form<T>(path:string,fields:Record<string,string>){const f=new FormData();for(const [k,v] of Object.entries(fields))f.append(k,v);return this.request<T>(path,'POST',f)}
 organicDownload(project_id:string,asset_id:string){const f=new FormData();f.append('project_id',project_id);f.append('asset_id',asset_id);return this.request<Blob>('/organic/download','POST',f,true)}
 measureFaces(objects:CadObject[],object_id:string,other_id?:string){return this.request<FaceMeasureResult>('/cad/measure/faces','POST',{objects,object_id,other_id:other_id??null})}
 solveMixedSketch(profile:MixedProfile){return this.request<MixedSolveResult>('/cad/sketch/mixed/solve','POST',profile)}
 solveSketch(points:Point[],constraints:SketchConstraint[]){return this.request<SketchSolveResult>('/cad/sketch/solve','POST',{points,constraints})}
 sweep(project:Project,instance:string,steps=5,minimum_clearance=0){return this.request<SweepReport>('/cad/templates/sweep','POST',{project,instance,steps,minimum_clearance})}
 clearance(project:Project,minimum_clearance:number,focus?:string[]){return this.request<InterferenceReport>('/cad/templates/clearance','POST',{project,minimum_clearance,focus:focus??null})}
 template(project:Project,command:TemplateCommand){return this.request<TemplateResult>('/cad/templates/execute','POST',{project,command})}
 previewFaceRebind(project:Project,object_id:string,feature_id:string){return this.request<MeshResult>('/cad/face/rebind/preview','POST',{project,object_id,feature_id})}
 mechanical(project:Project,command:MechanicalCommand,track?:TrackedCall){return this.request<MechanicalResult>('/cad/mechanical','POST',{project,command},false,false,track)}
 /** Progress of a long request started with `track.progressId` (404 until it starts / after expiry). */
 progress(id:string){return this.request<ProgressSnapshot>(`/progress/${encodeURIComponent(id)}`)}
 cancelProgress(id:string){return this.request<{id:string;cancelled:boolean;known:boolean}>(`/progress/${encodeURIComponent(id)}/cancel`,'POST')}
 trackCatalog(family?:TrackFamilyId){return this.request<TrackFamilyCatalog[]>('/tracks/catalog'+(family?'?family='+encodeURIComponent(family):''))}
 firmwareLibrary(){return this.request<FirmwareLibrary>('/firmware/library')}
 firmwareStatus(){return this.request<FirmwareStatus>('/firmware/status')}
 firmwareAdd(r:AddDeviceRequest){return this.request<{project:Project;instance_id:string;notes:string[]}>('/firmware/add','POST',r)}
 firmwareExample(project:Project,example_id:string){return this.request<{project:Project;notes:string[]}>('/firmware/example','POST',{project,example_id})}
 firmwareRobot(project:Project,group:string,sketch:boolean){return this.request<{project:Project;notes:string[]}>('/firmware/robot','POST',{project,group,sketch})}
 firmwareRobotCommands(project:Project,group:string,controls:RobotControls|null,rewrite:boolean){return this.request<{project:Project;notes:string[]}>('/firmware/robot/commands','POST',{project,group,controls,rewrite})}
 firmwareCheck(project:Project){return this.request<FirmwareCheck>('/firmware/check','POST',{project})}
 firmwareStart(project:Project){return this.request<SessionResult>('/firmware/sessions','POST',{project})}
 firmwareStep(id:string,r:StepRequest){return this.request<StepResult>(`/firmware/sessions/${encodeURIComponent(id)}/step`,'POST',r)}
 firmwareReset(id:string){return this.request<StepResult>(`/firmware/sessions/${encodeURIComponent(id)}/reset`,'POST',{})}
 /** ``leaving``: the page is closing, the request must outlive it. */
 firmwareStop(id:string,leaving=false){const url=`/firmware/sessions/${encodeURIComponent(id)}`;if(leaving){void fetch('/api'+url,{method:'DELETE',headers:{'X-Forma-Token':this.token},keepalive:true}).catch(()=>{});return Promise.resolve(null)}return this.request<unknown>(url,'DELETE')}
 firmwareHttp(id:string,r:{method:string;path:string;body:string;headers?:Record<string,string>}){return this.request<HttpAnswer>(`/firmware/sessions/${encodeURIComponent(id)}/http`,'POST',r)}
 firmwarePorts(){return this.request<BoardPort[]>('/firmware/ports')}
 firmwareBuild(project:Project,fqbn:string){return this.request<{job_id:string}>('/firmware/build','POST',{project,fqbn})}
 firmwareUpload(project:Project,fqbn:string,port:string){return this.request<{job_id:string}>('/firmware/upload','POST',{project,fqbn,port})}
 firmwareJob(id:string){return this.request<FirmwareJob>(`/firmware/jobs/${encodeURIComponent(id)}`)}
 robotCatalog(){return this.request<RobotCatalog>('/robots/catalog')}
 robotPlan(command:RobotCommand){return this.request<RobotPlan>('/robots/plan','POST',command)}
 sceneryCatalog(){return this.request<SceneryCatalog>('/scenery/catalog')}
 sceneryAdapt(request:AdaptRequest){return this.request<AdaptAnswer>('/scenery/adapt','POST',request)}
 sceneryPlan(command:SceneryCommand){return this.request<SceneryPlan>('/scenery/plan','POST',command)}
 terrariumCatalog(){return this.request<TerrariumCatalog>('/terrarium/catalog')}
 terrariumWorkshop(command:TerrariumCommand){return this.request<TerrariumWorkshop>('/terrarium/workshop','POST',command)}
 terrariumPlan(command:TerrariumCommand){return this.request<TerrariumPlan>('/terrarium/plan','POST',command)}
 castleCatalog(){return this.request<Partial<CastleCatalog>>('/castle/catalog')}
 trackPlan(family:TrackFamilyId,items:TrackLayoutItem[],elevation=0){return this.request<TrackPlan>('/tracks/plan','POST',{family,items,elevation})}
 trackHeights(request:{family:TrackFamilyId;items:TrackLayoutItem[];elevation:number;joints:number[]|null;delta:number;level:number|null;base:number}){return this.request<{items:TrackLayoutItem[];elevation:number;plan:TrackPlan;heights:number[];closed:boolean;notes:string[]}>('/tracks/heights','POST',request)}
 /** Run simulator ("Simula marcia") and fit check ("Prova di montaggio"), see editor/trackSim.ts */
 trackSimulate(request:SimRequest,track?:TrackedCall){return this.request<SimResult>('/tracks/simulate','POST',request,false,false,track)}
 trackFit(request:Record<string,unknown>,track?:TrackedCall){return this.request<FitResult>('/tracks/fit','POST',request,false,false,track)}
 joint(project:Project,settings:JointSettings){return this.request<JointResult>('/cad/joint','POST',{project,settings})}
 private token='';
 async connect(){this.token=(await (await fetch('/api/session')).json()).token;}
 private async request<T>(path:string,method='GET',data?:unknown,raw=false,retried=false,track?:TrackedCall):Promise<T>{
  const headers:Record<string,string>={'X-Forma-Token':this.token};let body:BodyInit|undefined;
  if(track?.progressId){headers['X-Progress-Id']=track.progressId;if(track.span)headers['X-Progress-Span']=track.span.join(',')}
  if(data instanceof FormData)body=data;else if(data!==undefined){headers['Content-Type']='application/json';body=JSON.stringify(data)}
  const r=await fetch('/api'+path,{method,headers,body,signal:track?.signal});
  if(r.status===403&&method!=='GET'&&!retried){
   await this.connect();
   return this.request<T>(path,method,data,raw,true,track);
  }
  if(!r.ok){
   const e=await r.json().catch(()=>({detail:r.statusText}));
   let msg=r.statusText||'Errore di richiesta';
   if(typeof e?.detail==='string')msg=e.detail;
   else if(Array.isArray(e?.detail)&&e.detail.length){
    msg=e.detail.map((d:{msg?:string})=>String(d?.msg??'').replace(/^Value error,\s*/i,'').trim()).filter(Boolean).join(' · ')||msg;
   }else if(e?.detail)msg=JSON.stringify(e.detail);
   throw Object.assign(Error(msg),{status:r.status,body:e});
  }
  return (raw?await r.blob():await r.json()) as T;
 }
 private documentSelection(d:DatasheetFile){return JSON.stringify({pages:d.pages,regions:d.regions??[]})}
 pdfPage(file:File,page:number){const f=new FormData();f.append('file',file);f.append('page',String(page));return this.request<PagePreview>('/datasheets/page','POST',f)}
 private assistantForm(input:AssistantInput){const {files,...context}=input;const f=new FormData();f.append('context',JSON.stringify(context));for(const d of files){f.append('files',d.file);f.append('selections',this.documentSelection(d))}return f}
 prepareAssistant(input:AssistantInput){return this.request<AssistantPackage>('/assistant/prepare','POST',this.assistantForm(input))}
 generateAssistant(input:AssistantInput){return this.request<AssistantProposal>('/assistant/generate','POST',this.assistantForm(input))}
 validateAssistant(draft:unknown){return this.request<AssistantDraft>('/assistant/validate-draft','POST',draft)}
 previewAssistant(project:Project,proposal:AssistantProposal){return this.request<AssistantPreview>('/assistant/preview','POST',{project,proposal})}
 applyAssistant(project:Project,proposal:AssistantProposal,result_hash:string,acknowledged:boolean){return this.request<Project>('/assistant/apply','POST',{project,proposal,result_hash,acknowledged})}
 undoAssistant(project:Project){return this.request<Project>('/assistant/undo','POST',project)}
 profiles(){return this.request<ProviderProfile[]>('/llm/profiles')}
 private designForm(input:DesignInput){const f=new FormData();for(const d of input.files){f.append('files',d.file);f.append('selections',this.documentSelection(d))}f.append('instructions',input.instructions);f.append('method',input.method);f.append('vision',String(input.vision));f.append('profile_id',input.profile_id);return f}
 prepareDesign(input:DesignInput){return this.request<PromptPackage>('/design/prepare','POST',this.designForm(input))}
 generateDesign(input:DesignInput){return this.request<DesignProposal>('/design/generate','POST',this.designForm(input))}
 validateDraft(draft:unknown){return this.request<DesignDraft>('/design/validate-draft','POST',draft)}
 reviewDesign(proposal:DesignProposal,project:Project,acknowledged:boolean){return this.request<DesignResult>('/design/review','POST',{proposal,project,acknowledged})}
 applyDesign(proposal:DesignProposal,project:Project,acknowledged:boolean,base_hash:string,result_hash:string){return this.request<Project>('/design/apply','POST',{proposal,project,acknowledged,base_hash,result_hash})}
 packagePose(project:Project,unit:string,pose:PackagePose|null){return this.request<Project>("/placement/pose","POST",{project,unit,pose})}
 spatialOptimize(project:Project,settings:SpatialOptimizeSettings){return this.request<SpatialOptimizeResult>('/placement/spatial-optimize','POST',{project,settings})}
 spatialMate(project:Project,settings:SpatialMateSettings){return this.request<SpatialMateResult>('/placement/spatial-mate','POST',{project,settings})}
 spatialRoute(project:Project,settings:SpatialRouteSettings){return this.request<SpatialRouteResult>('/placement/spatial-route','POST',{project,settings})}
 spatialDependencies(project:Project,settings:SpatialDependencySettings){return this.request<SpatialDependencyResult>('/placement/spatial-dependencies','POST',{project,settings})}
 spatialCase(project:Project,settings:SpatialCaseSettings){return this.request<SpatialCaseResult>('/placement/spatial-case','POST',{project,settings})}
 optimizePlacement(project:Project,settings:PlacementSettings){return this.request<PlacementResult>('/placement/optimize','POST',{project,settings})}
 applyPlacement(project:Project,settings:PlacementSettings,base_hash:string,candidate_name:string){return this.request<Project>('/placement/apply','POST',{project,settings,base_hash,candidate_name})}
 carrierFabrication(project:Project,carrier:string){return this.request<Blob>('/layout/carriers/'+encodeURIComponent(carrier)+'/fabrication','POST',project,true)}
 assembly(project:Project){return this.request<AssemblyResult>('/assembly/preview','POST',project)}
 projects(){return this.request<Project[]>('/projects')}
 project(id:string){return this.request<Project>('/projects/'+encodeURIComponent(id))}
 newProject(name:string){return this.request<Project>('/projects/new','POST',{name})}
 exportProjectBundle(raw:string){const f=new FormData();f.append('file',new Blob([raw],{type:'application/json'}),'measurements.forma.json');return this.request<Blob>('/project-bundles/export','POST',f,true)}
 checkProjectBundle(file:File){const f=new FormData();f.append('file',file);return this.request<{summary:import('../workflow/projectBundle').BundleSummary;portable:string}>('/project-bundles/check','POST',f)}
 restoreProjectBundle(file:File,name:string,sha:string){const f=new FormData();f.append('file',file);f.append('name',name);f.append('expected_sha',sha);f.append('confirmed','true');return this.request<{project:Project;summary:import('../workflow/projectBundle').BundleSummary}>('/project-bundles/restore','POST',f)}
 checkProjectCopy(project:Project){return this.request<{blockers:string[]}>('/projects/copy-check','POST',project)}
 restoreProjectCopy(project:Project,name:string,confirmed:boolean){return this.request<Project>('/projects/restore-copy','POST',{project,name,confirmed})}
 demo(){return this.request<Project>('/demo','POST')}
 save(p:Project){return this.request<Project>('/projects/'+p.id,'PUT',p)}
 create(p:Project){return this.request<Project>('/projects','POST',p)}
 documents(){return this.request<DatasheetAsset[]>('/documents')}
 archivePdf(file:File){const f=new FormData();f.append('file',file);return this.request<DatasheetAsset>('/documents','POST',f)}
 documentFile(id:string){return this.request<Blob>('/documents/'+encodeURIComponent(id)+'/file','GET',undefined,true)}
 documentPage(id:string,page:number){return this.request<PagePreview>('/documents/'+encodeURIComponent(id)+'/pages/'+page)}
 generatePads(component:Component,spec:PadArray){return this.request<Component>('/builder/pads','POST',{component,spec})}
 generatePackage(component:Component,recipe:PackageRecipe){return this.request<Component>('/builder/package','POST',{component,recipe})}
 library(){return this.request<Component[]>('/library/components')}
 saveLibrary(component:Component,replace=false){return this.request<Component>('/library/components','POST',{component,replace})}
 importFootprint(file:File){const f=new FormData();f.append('file',file);return this.request<Footprint>('/library/footprint','POST',f)}
 importStep(file:File,rotation:number){const f=new FormData();f.append('file',file);f.append('rotation',String(rotation));return this.request<StepReference>('/library/step','POST',f)}
 applyFootprint(component:Component,footprint:Footprint){return this.request<Component>('/library/apply-footprint','POST',{component,footprint})}
 applyStep(component:Component,step_model:StepReference){return this.request<Component>('/library/apply-step','POST',{component,step_model})}
 addLibraryComponent(project:Project,component:Component,replace=false){return this.request<Project>('/library/project','POST',{project,component,replace})}
 catalog(){return this.request<Component[]>('/catalog')}
 analyze(file:File){const f=new FormData();f.append('file',file);return this.request<Analysis>('/datasheets/analyze','POST',f)}
 schematic(project:Project,command:SchematicCommand){return this.request<SchematicResult>('/schematic/edit','POST',{project,command})}
 erc(project:Project){return this.request<ERCReport>('/schematic/erc','POST',project)}
 hybridSpatial(project:Project,recipe:HybridRecipe,settings:HybridSpatialSettings={}){return this.request<HybridSpatialReport>('/schematic/hybrid/spatial','POST',{project,recipe,settings})}
 hybridSpatialApply(project:Project,recipe:HybridRecipe,settings:HybridSpatialSettings,snapshot:string){return this.request<{project:Project;added_ids:string[];snapshot:string;note:string}>('/schematic/hybrid/spatial/apply','POST',{project,recipe,settings,snapshot,confirmed:true})}
 hybridCheck(project:Project,recipe:HybridRecipe){return this.request<HybridCheck>('/schematic/hybrid/check','POST',{project,recipe})}
 hybridRoute(project:Project,recipe:HybridRecipe,options:PrototypeRoutingOptions={}){return this.request<HybridRoutingReport>('/schematic/hybrid/route','POST',{project,recipe,options})}
 hybridApprove(project:Project,recipe:HybridRecipe,options:PrototypeRoutingOptions,approval_token:string,allow_partial=false){return this.request<HybridRoutingReport>('/schematic/hybrid/approve','POST',{project,recipe,options,approval_token,confirmed:true,allow_partial})}
 prototypeRoute(project:Project,recipe:PrototypeRecipe,options:PrototypeRoutingOptions={}){return this.request<PrototypeRoutingReport>('/schematic/prototype/route','POST',{project,recipe,options})}
 prototypeApprove(project:Project,recipe:PrototypeRecipe,options:PrototypeRoutingOptions,approval_token:string,allow_partial=false){return this.request<PrototypeRoutingReport>('/schematic/prototype/approve','POST',{project,recipe,options,approval_token,confirmed:true,allow_partial})}
 prototypeCheck(project:Project,recipe:PrototypeRecipe){return this.request<PrototypeReport>('/schematic/prototype/check','POST',{project,recipe})}
 productionReport(request:ProductionRequest){return this.request<ProductionReport>('/manufacturing/variant/report','POST',request)}
 productionExport(request:ProductionRequest){return this.request<Blob>('/manufacturing/variant/export','POST',request,true)}
 simulateDC(project:Project,recipe:DCRecipe){return this.request<DCReport>('/manufacturing/dc','POST',{project,recipe})}
 simulateSpice(project:Project,recipe:SpiceRecipe){return this.request<SpiceReport>('/manufacturing/spice/simulate','POST',{project,recipe})}
 exportSpice(project:Project,recipe:SpiceRecipe){return this.request<{spice:string}>('/manufacturing/spice/export','POST',{project,recipe})}
 manufacturing(p:Project){return this.request<ManufacturingReport>('/manufacturing/report','POST',p)}
 fabrication(p:Project){return this.request<Blob>('/layout/fabrication','POST',p,true)}
 layout(p:Project){return this.request<LayoutReport>('/layout/plan','POST',p)}
 circuit(p:Project){return this.request<CircuitResult>('/circuit/check','POST',p)}
 guidedCaseAccess(project:Project,accesses:CaseAccess[]){return this.request<CaseAccessResult>('/enclosure/guided-access','POST',{project,accesses})}
 enclosure(p:Project){return this.request<EnclosureResult>('/enclosure/generate','POST',p)}
 /** Preview meshes: asked in the compact base64 encoding and decoded to number arrays (editor/meshCodec.ts). */
 async mesh(objects:CadObject[],check_interference=true,track?:TrackedCall){const r=await this.request<MeshResult>('/cad/mesh','POST',{objects,check_interference,encoding:'b64'},false,false,track);return {...r,meshes:r.meshes.map(decodeMesh)}}
 script(objects:CadObject[],selected:string,script:string,project?:Project){return this.request<{objects:CadObject[];selected:string;log:string;project?:Project|null}>('/cad/script','POST',{objects,selected,script,project})}
 export(objects:CadObject[],ids:string[],format:'stl'|'step',project?:Project){return this.request<Blob>('/cad/export','POST',{objects,ids,format,project},true)}
}
export const api=new ApiClient();
export function download(blob:Blob,name:string){const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)}
