export interface OrganicAsset {id:string;sha256:string;name:string;size:number;source:'local'|'tripo';stage:'original'|'segment'|'rig'|'processed';parent_id:string|null;mm_per_unit:number;meshes:number;primitives:number;nodes:number;skins:number;animations:number;materials:number;images:number;tripo_ref?:string|null}

export type SegmentMethod='connected'|'crease'|'geodesic';
export interface OrganicPart {name:string;node:number;faces:number;material?:number|null;uv:boolean}
export interface SegmentReport {method:SegmentMethod;faces:number;parts:(OrganicPart&{source_node:number;source_primitive:number})[];boundary_edges:number;nonmanifold_edges:number;materials:number;images:number;note:string}
export interface SegmentResult {asset:OrganicAsset;report:SegmentReport}

export interface MeshTopology {faces:number;vertices:number;boundary_edges:number;nonmanifold_edges:number;inconsistent_edges:number;degenerate_faces:number;duplicate_faces:number;closed_edge_manifold:boolean;signed_volume_local3:number}
export interface CutReport {before:MeshTopology;positive:MeshTopology&{cap_faces:number;contours:number};negative:MeshTopology&{cap_faces:number;contours:number};volume_error_local3:number;normal:number[];offset:number}
export interface RepairReport {before:MeshTopology;after:MeshTopology;cap_faces:number;contours:number}
export interface CutResult {asset:OrganicAsset;report:CutReport;side:'positive'|'negative'}
export interface RepairResult {asset:OrganicAsset;report:RepairReport}

export interface RigidJoint {node:number;parent:number|null;pivot:[number,number,number];axis:[number,number,number];minimum:number;maximum:number;angle:number}
export interface RigRecipe {source_sha256:string;joints:RigidJoint[]}
export interface RigPart {node:number;name:string;faces:number;center:number[];bounds:number[][]}
export interface RigSuggestion {recipe:RigRecipe;parts:RigPart[];note:string}
export interface RigInspection {bones:{node:number;parent:number|null;name:string;position:number[]}[];skins:number;animations:number;recipe:RigRecipe|null;note:string}
export interface RigResult {asset:OrganicAsset;report:{parts:number;joints:{node:number;parent:number|null;position:number[];angle:number}[];note:string}}

export interface ShellOptions {wall_mm:number;pitch_mm:number;reinforcements:{center_mm:[number,number,number];radius_mm:number;extra_mm:number}[]}
export interface ShellReport {source_sha256:string;options:ShellOptions;mm_per_unit:number;grid:number[];samples:number;outer_faces:number;inner_faces:number;outer_volume_mm3:number;material_volume_mm3:number;cavity_volume_mm3:number;sampled_vertex_min_mm:number;conditional_clearance_lower_mm:number;topology:MeshTopology;closed_cavity:boolean;winding_samples:number[];note:string}
export interface ShellResult {asset:OrganicAsset;report:ShellReport}

export type MeshGridPattern='hex'|'square'|'round'|'diamond'|'triangle'|'voronoi';
export interface MeshGridOptions {center_mm:[number,number,number];normal:[number,number,number];x_dir:[number,number,number];width_mm:number;height_mm:number;front_mm:number;depth_mm:number;voxel_mm:number;pitch_mm:number;pitch_right_mm:number|null;web_mm:number;border_mm:number;angle_deg:number;pattern:MeshGridPattern;seed:number;keepouts:{center_mm:[number,number];radius_mm:number}[]}
export interface MeshGridReport {source_sha256:string;options:MeshGridOptions;holes:number;skipped:number;centers_mm:number[][];source_volume_mm3:number;voxel_before_mm3:number;voxelization_error_fraction:number;removed_voxel_mm3:number;removed_fraction:number;output_volume_mm3:number;reconstruction_delta_mm3:number;topology:MeshTopology;texture_preserved:boolean;note:string}
export interface MeshGridResult {asset:OrganicAsset;report:MeshGridReport}
export interface OrganicPick {point:[number,number,number];normal:[number,number,number];x_dir:[number,number,number]}

export interface CavityPost {xy_mm:[number,number];diameter_mm:number;pilot_mm?:number;pilot_depth_mm?:number}
export interface CavitySpec {id:string;name:string;kind:'box'|'cylinder';center_mm:[number,number,number];size_mm:[number,number,number];clearance_mm:number;angle_deg?:number;support_height_mm?:number;posts?:CavityPost[]}
export interface CavityOptions {wall_mm:number;partition_mm:number;cavities:CavitySpec[]}
export interface CavityReport {source_sha256:string;options:CavityOptions;mm_per_unit:number;cavities:{id:string;name:string;component_center_mm:number[];component_size_mm:number[];support_height_mm:number;bounds_mm:number[][];removed_mm3:number;cad_void_mm3:number;posts:number;pilot_holes:number;winding:number}[];source_volume_mm3:number;material_volume_mm3:number;removed_mm3:number;topology:MeshTopology;texture_preserved:boolean;note:string}
export interface CavityResult {asset:OrganicAsset;report:CavityReport}

export interface FluidRecipe {inner_diameter_mm:number;wall_mm:number;separation_mm:number;nodes:{id:string;point_mm:[number,number,number]}[];edges:{first:string;second:string}[]}
export interface FluidBlock {min_mm:[number,number,number];max_mm:[number,number,number]}
export interface FluidChannelReport {recipe:FluidRecipe;ports:{id:string;point_mm:number[];outward:number[];area_mm2:number}[];junctions:number;centerline_mm:number;lumen_volume_mm3:number;removed_mm3:number;material_volume_mm3:number;open_ports:boolean;texture_preserved:boolean;note:string}
export interface FluidChannelResult {asset:OrganicAsset;report:FluidChannelReport}

export interface BendRecipe {points_mm:[number,number,number][];inner_diameter_mm:number;wall_mm:number;bend_radius_mm:number;separation_mm:number}
export interface ReducerRecipe {first_diameter_mm:number;second_diameter_mm:number;wall_mm:number;transition_mm:number;first_collar_mm:number;second_collar_mm:number}
export interface OpenChannelRecipe extends BendRecipe {voxel_mm:number;protected_boxes:{min_mm:[number,number,number];max_mm:[number,number,number]}[]}
export interface OpenChannelReport {recipe:OpenChannelRecipe;source_sha256:string;ports:{point_mm:number[]}[];centerline_mm:number;bends:number;open_ports:boolean;voxel_connectivity_verified:boolean;enclosed_void_voxels_preserved:number;protected_boxes_checked:number;grid:number[];removed_voxel_mm3:number;material_volume_mm3:number;texture_preserved:boolean;note:string}
export interface OpenChannelResult {asset:OrganicAsset;report:OpenChannelReport}

export interface OrganicEnclosurePlacement {center_mm:[number,number,number];angle_deg:number;clearance_mm:number;wall_mm:number;cad_ids:string[];split:boolean}
export interface OrganicEnclosureRequest {project:import('./project').Project;recipe:import('./schematic').HybridRecipe;settings:import('./schematic').HybridSpatialSettings;placement:OrganicEnclosurePlacement}
export interface OrganicEnclosureReport {snapshot:string;source_sha256:string;project_id:string;project_revision:number;spatial_snapshot:string;mm_per_unit:number;placement:OrganicEnclosurePlacement;assembly_size_mm:number[];project_bounds_mm:number[][];rotation:number[][];translation_mm:number[];entries:{id:string;kind:'board'|'body'|'wire'|'cad';bounds:number[];length_mm?:number}[];cavity:CavityReport;split:(CutReport&{axis:'z';offset_mm:number;above_assembly_mm:number})|null;attachment_verified:boolean;note:string}
export interface OrganicEnclosureResult {asset:OrganicAsset;report:OrganicEnclosureReport}

export interface MountingAnchor {xy_mm:[number,number];diameter_mm?:number;pilot_mm?:number;pilot_depth_mm?:number;clearance_mm?:number;head_diameter_mm?:number;head_height_mm?:number}
export interface MountingRecipe {cartridge:Record<string,unknown>;center_mm:[number,number,number];angle_deg?:number;installation_clearance_mm?:number;organic_wall_mm?:number;anchor_height_mm?:number;anchors?:MountingAnchor[];electronics?:OrganicEnclosureRequest|null;electronics_center_mm?:[number,number,number]|null}
export interface MountingReport {snapshot:string;source_sha256:string;mm_per_unit:number;recipe:MountingRecipe;cartridge:{outer_size_mm:number[];screw_count:number;post_count:number;volumes_mm3:Record<string,number>};pocket_mm:number[];split_mm:number;anchor_count:number;anchor_geometry_verified:boolean;organic_attachment_verified:boolean;electronics:{assembly_size_mm:number[];nominal_envelopes_clear:boolean;entries:{id:string}[]}|null;cavity:CavityReport;note:string}
export interface MountingResult {asset:OrganicAsset;report:MountingReport}

export interface ClosureSeat {xy_mm:[number,number];kind:'pin'|'magnet';diameter_mm?:number;lower_depth_mm?:number;upper_depth_mm?:number;radial_clearance_mm?:number;axial_clearance_mm?:number}
export interface ClosureRecipe {mounting:MountingRecipe;seats:ClosureSeat[];land_mm:number}
export interface ClosureReport {snapshot:string;source_sha256:string;recipe:ClosureRecipe;split_mm:number;seats:{id:string;kind:'pin'|'magnet';center_xy_mm:number[];socket_diameter_mm:number;lower_depth_mm:number;upper_depth_mm:number}[];socket_geometry_verified:boolean;retention_verified:boolean;texture_preserved:boolean;mounting:MountingReport;cavity:CavityReport;note:string}
export interface ClosureResult {asset:OrganicAsset;report:ClosureReport}
export interface PanelRetentionRecipe {cartridge:Record<string,unknown>;clip_width_mm?:number;clip_thickness_mm?:number;overlap_mm?:number;pilot_mm?:number;pilot_depth_mm?:number;clearance_mm?:number;screw_offset_mm?:number}

export interface ClosureBridgeSpec {y_mm:number;half_spacing_mm?:number;width_mm?:number;thickness_mm?:number;clearance_mm?:number;pilot_mm?:number;pilot_depth_mm?:number}
export interface AnchoredHingeRecipe {mounting:MountingRecipe;face_x_mm:number;hinge_y_mm?:number;dimensions?:Partial<import('../services/api').HingeDimensions>;pilot_mm?:number;pilot_depth_mm?:number;pad_width_mm?:number;land_mm?:number;barrel_gap_mm?:number;opening_deg?:number;bridge?:ClosureBridgeSpec|null;gasket?:Partial<GasketSpec>|null;ports?:Partial<OrganicPortSpec>|null;port_fastening?:PortFastening|null}
export interface AnchoredHingeReport {snapshot:string;source_sha256:string;recipe:AnchoredHingeRecipe;face_x_mm:number;split_mm:number;hinge_axis_mm:number[];axis_direction:number[];pilot_holes:{side:string;center_mm:number[];pilot_mm:number;depth_mm:number;removed_mm3:number}[];bridge:{pilot_holes:{side:string;center_mm:number[];pilot_mm:number;depth_mm:number;removed_mm3:number}[];plate_volume_mm3:number;through_holes_verified:boolean;remove_before_opening:boolean;retention_verified:boolean;note:string}|null;sampled_angles_deg:number[];cad_clear_at_samples:boolean;hardware_shell_halfspace_clear_at_samples:boolean;nominal_shell_half_separation:boolean;trim_removed_mm3:number;mounting:MountingReport;texture_preserved_on_unmachined_faces:boolean;physical_attachment_verified:boolean;seal?:SealReport;ports?:OrganicPortReport|null;closed_gasket_hardware_clear?:boolean;groove_probes_after_drilling?:boolean;port_hardware_clear_at_samples?:boolean;port_centerline_after_drilling?:boolean;gasket_motion_verified?:boolean;note:string}

export interface GasketSpec {centerline_mm:[number,number];groove_width_mm:number;lower_depth_mm:number;upper_depth_mm:number;free_width_mm:number;free_height_mm:number;land_mm:number}
export interface SealRecipe {mounting:MountingRecipe;gasket:GasketSpec;hydraulic?:FluidRecipe|null;closure_seats?:ClosureSeat[]}
export interface SealReport {snapshot:string;source_sha256:string;recipe:SealRecipe;split_mm:number;mounting:MountingReport;hydraulic:FluidChannelReport|null;gland_volume_mm3:number;removed_mm3:number;free_volume_mm3:number;nominal_squeeze_pct:number;nominal_fill_pct:number;installed_proxy_width_mm:number;groove_verified:boolean;closure_seats?:{id:string;kind:string;center_xy_mm:number[];socket_diameter_mm:number;lower_depth_mm:number;upper_depth_mm:number}[];closure_geometry_verified?:boolean;texture_preserved:boolean;seal_verified:boolean;note:string}
export interface InsertAnchors {xy_mm:[number,number][];pilot_mm:number;pilot_depth_mm:number;clearance_mm:number;head_diameter_mm:number;head_height_mm:number;land_mm:number}
export interface InsertAnchorRow {center_mm:number[];pilot_mm:number;depth_mm:number;clearance_mm:number;head_diameter_mm:number;head_height_mm:number}
export interface InsertRecipe {center_xy_mm:[number,number];floor_z_mm:number;size_mm:[number,number];plate_mm:number;rail_height_mm:number;rail_width_mm:number;clearance_mm:number;anchors?:InsertAnchors|null}
export interface InsertReport {snapshot:string;source_sha256:string;recipe:InsertRecipe;bounds_mm:number[];volume_mm3:number;floor_gap_mm:number;vertical_insertion_verified:boolean;anchored:boolean;fastening_geometry_verified?:boolean;anchor_rows?:InsertAnchorRow[];removed_shell_mm3?:number;note:string}

export interface OrganicPortSpec {spacing_mm:number;center_xy_mm:[number,number];bottom_z_mm:number;crown_z_mm:number;tail_mm:number;diameter_mm:number;bend_radius_mm:number;land_mm:number;spigot_length_mm:number;radial_clearance_mm:number;bore_mm:number;flange_diameter_mm:number;flange_thickness_mm:number;nozzle_length_mm:number;nozzle_diameter_mm:number;gland_width_mm:number;gland_depth_mm:number;gasket_height_mm:number;gasket_width_mm:number}
export interface PortFastening {pitch_radius_mm?:number;clearance_mm?:number;pilot_mm?:number;pilot_depth_mm?:number;head_diameter_mm?:number;head_height_mm?:number;land_mm?:number}
export interface OrganicPortRecipe {seal:SealRecipe;ports:OrganicPortSpec;fastening?:PortFastening|null}
export interface OrganicPortReport {snapshot:string;ports:{center_mm:number[];nominal_diameter_mm:number;bore_mm:number}[];open_ports:boolean;flange_footprint_verified:boolean;centerline_probes_verified:boolean;retention_verified:boolean;fastening?:{geometry_verified:boolean;fastener_count:number;removed_mm3:number;nominal_engagement_mm:number;hardware_selection_verified:boolean;holes:{center_mm:number[];pilot_mm:number;depth_mm:number;clearance_mm:number}[]}|null;seal?:SealReport;seal_verified:boolean;retained_centerline_mm:number;retained_lumen_cad_mm3:number;body_removed_mm3:number;nominal_gasket_squeeze_pct:number;nominal_gasket_fill_pct:number;note:string}

export interface AccessRecipe {center_xy_mm:[number,number];rim_z_mm:number;size_mm:[number,number];plate_mm:number;overlap_mm:number;anchors:InsertAnchors}
export interface AccessReport {snapshot:string;source_sha256:string;recipe:AccessRecipe;mm_per_unit:number;bounds_mm:number[];opening_area_mm2:number;opening_bounds_mm:number[];plate_volume_mm3:number;removed_shell_mm3:number;anchor_rows:InsertAnchorRow[];fastening_geometry_verified:boolean;vertical_removal_verified:boolean;plate_gap_mm:number;note:string}

export interface LatticeDrain {start_mm:[number,number,number];end_mm:[number,number,number];diameter_mm:number}
export type DrainDirection = "+x"|"-x"|"+y"|"-y"|"+z"|"-z"
export interface AutoDrainOptions {diameter_mm:number;max_ports:number;directions:DrainDirection[]}
export interface ReinforcementZone {center_mm:[number,number,number];size_mm:[number,number,number];transition_mm:number;threshold_boost:number}
export interface LatticeOptions {reinforcements?:ReinforcementZone[];final_target_removed_fraction?:number|null;drain_probe_diameter_mm?:number|null;auto_drain?:AutoDrainOptions|null;target_removed_fraction?:number|null;target_tolerance?:number;drains?:LatticeDrain[];require_all_drained?:boolean;pattern:'gyroid'|'schwarz_p';period_mm:number;voxel_mm:number;skin_mm:number;threshold_low:number;threshold_high:number;gradient_axis:'x'|'y'|'z';keepouts:{center_mm:[number,number,number];size_mm:[number,number,number]}[]}
export interface LatticeReport {reinforcement_regions?:{zone:ReinforcementZone;eligible_core_voxels:number;tpms_removed_core_voxels:number;extra_drain_core_voxels:number;retained_eligible_fraction:number|null}[];final_target?:{requested_fraction:number;tolerance_fraction:number;achieved_fraction:number;error_fraction:number;solved_threshold:number;trials:{threshold:number;valid:boolean;achieved_fraction?:number;ports?:number;reason?:string}[];note:string};automatic_drainage?:{strategy:string;candidate_trials:number;initial_components:number;ports:number;unconnected_voxels:number;failed_component_ids:number[];drains:LatticeDrain[];note:string};target?:{requested_fraction:number;tolerance_fraction:number;solved_threshold:number;achieved_fraction:number;error_fraction:number};drainage?:{clearance_probe?:{diameter_mm:number;new_void_voxels:number;eligible_center_voxels:number;accessible_center_voxels:number;unreachable_center_voxels:number;below_clearance_voxels:number;accessible_center_fraction:number|null;note:string};ports:LatticeDrain[];connected_void_fraction:number;trapped_void_voxels:number;all_new_voids_exterior:boolean};manufacturing?:{orientations:{build_axis:number[];height_mm:number;downward_area_mm2:number}[];note:string};options:LatticeOptions;source_sha256:string;source_volume_mm3:number;material_volume_mm3:number;removed_mm3:number;removed_fraction:number;conditional_clearance_lower_mm:number|null;closed_void_components:number;omitted_small_components:number;retained_material_voxel_connected:boolean;texture_preserved:boolean;bands:{eligible_voxels:number;removed_voxels:number;retained_fraction:number|null}[];topology:MeshTopology;note:string}
export interface LatticeResult {asset:OrganicAsset;report:LatticeReport}

export interface ManufacturingAnalysisOptions {voxel_mm:number;minimum_thickness_mm:number;build_axis:DrainDirection;overhang_deg:number;section_axis:'x'|'y'|'z';section_mm:number|null}
export interface ManufacturingAnalysisReport {source_sha256:string;options:ManufacturingAnalysisOptions;mm_per_unit:number;grid:number[];raster_phase:number[];source_volume_mm3:number;voxelization_error_fraction:number;material_voxels:number;thickness:{threshold_mm:number;flagged_voxels:number;flagged_fraction:number;flagged_volume_mm3:number};support:{build_axis:DrainDirection;overhang_deg:number;flagged_voxels:number;flagged_fraction:number};closed_voids:{components:number;voxels:number;volume_mm3:number};section:{axis:'x'|'y'|'z';coordinate_mm:number;step_mm:number;axes:string[];origin_mm:number[];codes:number[][]};orientation:{orientations:{build_axis:number[];height_mm:number;downward_area_mm2:number}[];note:string};note:string}

export interface PrintJobOptions {build_axis:DrainDirection;bed_mm:[number,number,number];edge_margin_mm:number;nozzle_mm:number;layer_mm:number;material:'PLA'|'PETG'|'ABS'|'ASA'|'TPU'|'other'}
export interface PrintJobReport {source_sha256:string;options:PrintJobOptions;bounds_mm:number[][];size_mm:number[];volume_mm3:number;transform_local_mm_to_bed:number[][];fits_bed:boolean;slicer_executed:boolean;note:string}
