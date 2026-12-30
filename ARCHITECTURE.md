# Forma Maker Studio — architecture

## Design rules
- Svelte 5 / SvelteKit / TypeScript frontend. UI components and workbenches consume the central project store and API client; no direct persistence calls from components.
- Python / FastAPI / SQLModel backend. No FastAPI imports in domain, CAD, services or repository packages. `api/routers` translates HTTP into service calls; response DTOs are centralized in `api/schemas.py`.
- Explicit composition root in `core/container.py`; `api/dependencies.py` exposes services through `Depends`. The application factory supports substituting the service container for tests.
- Domain aggregate `Project` (SQLModel, non-table) is the source of truth. `ProjectRow` (SQLModel, table) stores the aggregate in a versioned JSON payload; write operations compare revisions atomically. This retains the previous SQLite schema. This MVP deliberately does not normalize components, nets and pins into separate relational tables.
- All mechanical values are millimetres. Pin coordinates use the component's local axes; instance rotations are degrees. CAD rotations are radians. Geometric construction uses CadQuery/OpenCascade, triangulated only for the viewport.
- Datasheets yield candidates with page numbers and excerpts. User confirmation is required; raster pinout graphics are not automatically extracted. Sample catalog entries are unverified examples.
- Electrical networks are independent of realization method (PCB, perfboard or jumper). The physical view derives from a preliminary layout planner, not a production-ready PCB routing engine. No Gerber generation or full ERC yet.
- The enclosure generator creates a shell, port cutouts, reference component envelopes, separate rails and a flat lid. Export selection excludes reference components by default after generation. Verify clearances and mounting before printing.
- Python console is a local trusted-code feature; its `bpy` compatibility layer is not full Blender. Do not expose this service publicly. Cloud/multiuser use requires authentication, authorization, project isolation, quotas and a hardened Python sandbox.

## Dependency direction
```
HTTP / Svelte UI -> FastAPI routers -> application services -> repositories / CAD kernel
                                  |                      |
                                  +------ SQLModel domain +
```

## Layout
```
backend/forma/
  main.py                 application factory
  core/                   settings, composition, domain errors
  api/                    dependencies, DTOs, security, error mapping
    routers/              projects, catalog, datasheets, electronics, enclosures, cad
  domain/models.py        SQLModel aggregate and value objects
  repositories/           SQLModel table + repository adapter
  services/               application use cases and engineering services
  cad/                    geometric kernel, parametric objects, Python bridge
frontend/src/lib/
  components/             reusable panel and 3D viewport
  models/                 frontend project types
  services/               centralized API client
  stores/                 centralized project state
  workbenches/            datasheet, electronics, CAD, sketch, Python
```

### Provider-neutral LLM boundary (v0.3)

`api/routers/design.py` translates HTTP multipart/JSON requests. `DesignService` orchestrates `DocumentContextService`, the `DesignProvider` protocol, validation of reviewed drafts, and `AssemblyService`. `ProviderRegistry` selects explicit server-configured profiles; `llm/adapters.py` contains replaceable transport implementations. No provider SDK, default model or API credentials are part of the domain. `domain/design.py` holds SQLModel DTOs. Only validated canonical `Project` data feeds geometry. Review/preview is non-persistent; the existing project repository persists the explicitly applied project using the revision mechanism. Svelte `DesignAssistant`, `ProviderSelector`, `DatasheetUpload`, `DesignReview`, and `Assembly` reuse the central API client and 3D viewport.

### Physical realization (v0.4)

`Project.layout` is the canonical SQLModel `LayoutSettings` value object, serialized with the aggregate. Existing project payloads load with defaults (no table migration). `LayoutService` derives an immutable-in-practice preview `LayoutReport` on demand, without updating the repository. It uses `CircuitService` for pin transforms and logical checks, and `MultilayerRouter` (`electronics/multilayer.py`, Shapely) for bounded one/two-layer orthogonal routing (the earlier `CopperRouter` is retained for compatibility). The service uses a deterministic minimum spanning tree per net. The PCB router checks pad and trace spacing against other nets, keeps paths within the board margin and reports unrouted edges instead of silently shorting. Version 0.9 adds vias and supported footprint pad geometry, but not production-certified DRC. Perfboard validates hole coordinates and duplicate occupancy, then proposes insulated soldered wires under the board; jumper mode proposes paths above the component envelopes. Wire-to-wire crossing warnings are preliminary, not a 3D collision solver.

`POST /api/layout/plan` only delegates to the injected layout service. `AssemblyService` and `EnclosureService` receive the same service through the composition root and derive their mounting Z, board extents and paths from its report. Wire reference meshes are visual tubes, never printable solids. The Svelte `PhysicalLayout` workbench composes `LayoutCanvas`, `LayoutSettings` and `LayoutExport` and uses the existing API client and project store. Layout reports are recalculated after project edits; exported JSON is a snapshot, not an independent editable project. CSV contains planned lengths and recommended cut allowances (not purchased connector lengths). LLM providers remain unchanged, and no LLM output is executed as code. No new service, cloud or account is required.

### v0.5: schematic and manufacturing

`SchematicService` edits a deep copy of the canonical SQLModel `Project`, then revalidates references, endpoint uniqueness and limits. It refuses implicit merging of distinct nets. `SchematicCanvas` is a derived block diagram, not a second stored netlist. `ManufacturingService` depends on the existing `LayoutService` and `CircuitService` and reports BOM, materials, physical connections and warnings without duplicating routing. Router adapters only deserialize, inject and delegate. The common frontend `Csv` serializer escapes spreadsheet-formula prefixes. LLM adapters remain isolated; the manufacturing report never claims fabrication readiness.


### v0.6: reusable electronics assets and mechanical integration

`domain/assets.py` defines SQLModel footprint, pad, STEP reference and collision models. `Component` optionally embeds a footprint and an immutable STEP reference; projects remain snapshots. `LibraryRepository` shares the project database engine, with separate SQLModel tables for library component payloads and content-addressed STEP binaries. Existing projects load without new fields. No external file references or URL fetching are allowed by the import pipeline. `LibraryService` owns mapping and project-copy rules; `KiCadFootprintImporter` parses bounded S-expressions and retains warnings. `StepGeometry` uses CadQuery for B-rep import, centering, validation, placement and tessellation, and checks file hash and dimensions when loading. STEP binary content is never generated by an LLM.

`CollisionService` compares component envelopes and, for overlapping pairs with real STEP solids, sums pairwise solid intersection volumes within a bounded boolean-operation budget. It does not declare the entire project clear based on partial checks. `PortPlacement` centralizes local-to-world connector transforms, opening size and access corridor for assembly/enclosure. `AssemblyService` renders STEP geometry or an explicitly identified fallback. Generated CAD reference objects are tagged and excluded from print exports; the live overlay combines assembly mesh data with the case view without mutating CAD solids. All requests flow through `api/routers/library.py` and centralized DTOs, with dependencies wired in `core/container.py`. Reusable frontend components `AssetImporter`, `FootprintPreview`, `Viewport` and workbenches `Library`, `Assembly` consume `ApiClient` and the shared project store. Provider interfaces unchanged.

### v0.7 — Parametric feature bodies

`domain/parametric.py` defines SQLModel DTOs for dimension-driven profiles and discriminated feature types. `cad/parametric.py::TimelineKernel` evaluates exact OpenCascade solids locally before the existing world transform and object-level Boolean operations. It rejects invalid/self-crossing profiles, missing intersections, disconnected solids and kernel errors. It reports the feature index on failure. `cad/model.py::validate` and `Project` validate the new serialized timeline; previous objects remain compatible. Geometry, mesh, STEP/STL and Python use the same evaluator. No new endpoint is necessary: the existing thin `/api/cad/mesh` and `/api/cad/export` routes delegate to `CadService` as before. No database schema migration: the timeline lives in the existing project JSON payload.

Svelte: `models/parametric.ts` centralizes types/defaults; `DimensionInput`, `SketchProfile`, `FeatureEditor`, and `FeatureTimeline` are reusable views with callbacks. Engineering calculations and validity checks stay in the Python kernel. The preview sketch overlays projected operations for editing convenience, not a computed final section. The 3D viewport remains driven by the server's mesh response. Local +Z top-plane operations and group edge selectors avoid pretending to have persistent topology IDs. A general constraint solver, arbitrary face sketches and global cross-body history are future work.


### v0.8 — Parametric enclosure recipes

`domain/models.py` extends the canonical `EnclosureSettings` with a discriminated closure choice and optional `CableOpening`. Defaults preserve old payload compatibility without table migrations. `cad/enclosure.py::EnclosureRecipe` is the reusable generator for rectangular extrusion bodies with labeled features and deterministic UUID5 identifiers derived from project and role. `services/enclosure.py::EnclosureService` orchestrates `LayoutService`, shared `PortPlacement`, conservative access checks and recipe generation. `TimelineKernel` evaluates explicit XYZ rectangular/cylindrical cuts and additions, checks for single valid solids and reports impossible operations. Rails fuse into the shell; closure options are flat, centering lip and pilot-hole screw posts. It returns two printable bodies; the existing assembly service provides the non-printable electronics overlay. The existing enclosure endpoint and repository schema remain unchanged.

Regeneration is explicit and non-persistent until the user applies/saves the returned objects. Generated group and role identify only v0.8+ bodies. Automatic features have stable `auto-` IDs and are rebuilt from canonical settings, while separately authored features are appended and external cuts retained. Validate generated timelines before returning; do not silently discard impossible manual features. The frontend keeps independent objects and refuses stale generation results after project changes. `EnclosureSettings.svelte`, `FeatureEditor`, and `FeatureTimeline` are reusable views; they delegate engineering calculations to Python. Individual STL/STEP exports reuse the existing export service. No LLM transport changes.

### v0.9 — PCB layout and experimental fabrication writer

`Project.layout` adds `pcb_layers`, `via_diameter`, `via_drill` with backwards-compatible defaults. `LayoutReport` includes pad geometry/layer metadata and per-connection `CopperSegment` objects plus via coordinates. `LayoutService` transforms footprint pads through the canonical instance positions and delegates to `MultilayerRouter` (bounded deterministic orthogonal A* with layer transition cost) and `BoardRules` (independent geometric checks). `FabricationWriter` serializes only a freshly computed eligible plan; `POST /api/layout/fabrication` is a thin route. `production_ready` remains false. Unsupported geometry, missing/unconfirmed footprints, routing failures and DRC/ERC errors block fabrication export. Gerber/Excellon output is experimental, not externally CAM validated. Assembly, production report and enclosure still use the same canonical layout. No LLM transport changes.

### v1.0 — Contextual AI Project Designer

`domain/assistant.py` defines discriminated SQLModel DTOs for an allowlist of commands (instance placement/add/remove, explicit net create/replace/remove, construction method, enclosure settings/regeneration, project name). It accepts no code or arbitrary CAD replacement. New component specifications still enter through the dedicated PDF review or library workflow. The `ProjectPatchEngine` applies the ordered operations to a copy of the aggregate, resolves aliases for new instances, and creates stable identifiers; it never deletes a connected instance implicitly. It invokes the existing enclosure and assembly services rather than duplicating engineering calculations. `ProjectAssistantService` composes bounded context (project inventory, recent conversation, approved history summaries, optional PDF pages/images), the existing document context service and provider registry. Generic `StructuredProvider.generate_structured(system,user,images,schema)` is implemented by both optional HTTP adapters; the original `DesignProvider.generate` remains compatible for initial PDF drafts. Manual mode exports a prompt and accepts validated JSON without connecting a provider.

`ProjectFingerprint` hashes the canonical JSON representation, normalizing integral floats to survive browser serialization. Preview binds a proposal to the exact project base and calculates a result fingerprint plus change list, assembly meshes, CAD meshes, warnings and blockers. Apply recomputes against the current aggregate, requires explicit acknowledgement, and rejects stale or altered geometry, known circuit errors and invalid mesh geometry. Preliminary physical routing issues may remain as visible warnings: approval is not manufacturing clearance. `ProjectHistory` records up to eight approved changes, with bounded before-state snapshots (1 million characters each) stored in the canonical SQLModel Project payload. The same history is used by the initial PDF design apply endpoint. Undo is last-in-first-out and refuses to overwrite subsequent manual modifications; revision changes alone do not invalidate it. No schema migration for the existing JSON project table. This is local editing history, not tamper-proof security audit logging.

HTTP translation is isolated in `api/routers/assistant.py` and shared `api/uploads.py`; DI in `core/container.py`. `POST /api/assistant/prepare`, `/generate`, `/validate-draft`, `/preview`, `/apply`, `/undo` and `/api/design/apply` are non-persistent; the existing `PUT /api/projects/{id}` performs optimistic save. The Svelte `ProjectDesigner`, `AssistantConversation`, `AssistantProposalReview`, `AssistantHistory` and existing `ProviderSelector`, `DatasheetUpload`, `Viewport` share `ApiClient` and `ProjectStore`. The store keeps the last 12 conversational turns per project during the current browser session; approved history becomes durable when the user saves. Local compare-and-swap prevents an async response from replacing a changed aggregate. New data never bypasses existing production export safeguards. Provider profiles are server-configured; no model is selected automatically and no real LLM is required for manual mode.

## v1.1 — Datasheet Intelligence

- `domain/documents.py`: SQLModel DTOs for normalized regions, page selection, extracted tables and page previews. Coordinates use an unrotated page with top-left origin and units 0–1.
- `services/pdf_pages.py`: bounded PyMuPDF adapter for page rendering, candidate table extraction and crop coordinates. `services/document_context.py`: assembles text and optional page/region images with an explicit document-local image index. Existing page-range input remains supported; both design and assistant endpoints accept a JSON-encoded selection in the existing multipart `selections` field.
- `POST /api/datasheets/page`: multipart `file`, `page`; thin router delegates to the injected design document reader. Preview returns PNG base64, text, table candidates, page dimensions, filename and SHA-256. No new storage or remote dependency.
- `services/component_drafts.py`: converts reviewed LLM suggestions to canonical Component, Pin, Port and optional provisional Footprint. It validates pad shape, drill and layer combinations and retains provenance per specification. Component-level verification alone cannot enable Gerber for a provisional footprint. Replace with an independently verified KiCad footprint via Library. Symbol and XY views are reusable frontend projections; 3D reference geometry uses the existing AssemblyService.
- `PdfPageViewer.svelte` and `DatasheetUpload.svelte` serve both the initial design and project assistant. `ComponentDraftPreview.svelte` and `DesignReview.svelte` show proposed symbols, pin centers/pads and click-through source pages with optional bounding boxes. File identity is checked against the digest when present. Project snapshots preserve v1.0 history hashes for newly introduced empty fields.
- Limits: six files, 12 MB per file, 24 MB total, 16 pages, eight regions per file, 24 images/20 MB encoded image data and bounded textual context. Table detection is heuristic; vision recognition requires an explicitly configured compatible provider or manual transfer. Original PDF bytes are session-only; source metadata persists with the project. SHA-256 identifies the document but does not prove that the claimed value or bounding box is correct. No OCR, automatic semantic diagram verification, or detailed STEP synthesis from PDFs.

## v1.2 — Component Builder and document archive

`domain/builder.py` defines typed pad-array settings, package block recipes, keepout envelopes and PDF asset metadata. `electronics/pad_arrays.py` owns numbering and pad coordinates; `assembly/package.py` builds native STEP solids from explicit dimensions; `assembly/keepouts.py` evaluates rotated keepout/component AABBs. `services/component_builder.py` coordinates generated assets via `LibraryService`; `services/document_archive.py` validates PDF bytes and hashes via `PDFPageReader`; `repositories/documents.py` owns persistence in `DatasheetAssetRow`. No PDF bytes are sent to an LLM merely by saving them. `api/routers/builder.py` only adapts requests and delegates to injected services. Svelte `PinTable`, `PinMap`, `ComponentBuilder`, `DocumentArchive`, and `EvidenceViewer` consume the shared project model and ApiClient. The existing provider-neutral design review can reopen an archived original by hash. All new component fields have backwards-compatible defaults. Generated footprints remain provisional; recipe STEP is a simplified reference body, not a manufacturer model. Keepout warnings are not production or RF certification.

## v1.3 — Smart Assembly

- `domain.models.Instance`: `carrier`, `carrier_method`, `cable_pins`, `internal_ports`, `placement_locked`; `Project.package_mode` abilita la modalità multi-unità. `domain.placement` definisce i contratti tipizzati.
- `services.package_layout.PackageLayoutService`: partiziona il progetto in supporti PCB/millefori e moduli autonomi, riusa `LayoutService` per le singole unità, costruisce cablaggi tra terminali espliciti e aggrega ingombri/quote. Le reti non sono duplicate. Export per carrier.
- `assembly.placement.PlacementEngine`: ricerca deterministica planare, conserva posizioni bloccate e compatibilità della griglia millefori. `services.placement.PlacementService`: metriche, ranking, validazione, hash anti-obsolescenza e cronologia condivisa.
- `AssemblyService`, `EnclosureService` e `ManufacturingService` consumano lo stesso layout fisico; quote Z per istanza e supporti distinti. `ProjectPatchEngine` invoca `PlacementService` per l'operazione AI `optimize_placement`.
- `api/routers/placement.py` delega ottimizzazione/applicazione ai servizi. Workbench `SmartAssembly.svelte`, componenti `CarrierAssignment.svelte`, `PackagePlacementCanvas.svelte`, modelli `placement.ts` e client API centralizzato.
- Nessun provider necessario per disposizione manuale, ottimizzazione, rendering o generazione CAD. Posizionamento planare, cablaggio a quote conservative; impilamento, connettori accoppiati, raggio di curvatura e collisioni complete cavo/case restano fuori ambito.

## v1.4: shared mechanical command layer and XYZ package

`MechanicalCommand` is a discriminated SQLModel/Pydantic contract in `domain/mechanical.py`. `MechanicalService` dispatches typed commands to `MechanismKernel`, `JointKernel`, or `PrintSplitKernel`. `CAD` router injects the service through the composition root. The `MechanicalWizard` and `JointBuilder` use `ApiClient.mechanical`; the trusted Python `Bridge.CAD` invokes the same service; `ProjectPatchEngine` accepts the same command under a typed `MechanicalOperation` and hashes deterministic candidate state before apply. Feature and object IDs from the service are stable for identical inputs. Generated objects retain the command metadata and timeline; recomputing a gear with new teeth/module currently adds a new object (not automatic regeneration). The split recipe stores source hash, local clipping bounds and hole parameters; the kernel refuses stale geometry. Source solids are retained and hidden. Split output is for single-piece export, not slicer nesting.

`PlacementEngine.stack`, `SpatialCableRouter`, `StackSupports` and `BoardRetention` implement multi-level placement, route/ledge clearance and optional XY stops. All use the same `LayoutService` and enclosure service. Elevation belongs to the physical unit (shared among carrier members). The placement wizard, Python bridge and structured assistant all call `PlacementService`. No LLM dependency in geometry services. No arbitrary tilt or connector mate solver in v1.4.

### Multipart parametric iris
`IrisSettings` and `IrisKernel` centralize the shared recipe. Four rings plus one blade, pivot, follower and spacer per station are independent valid B-reps. `PolygonCut` is a reusable pass-through timeline feature; driver slots are sampled swept follower paths in the driver's reference frame. Each object carries `mechanical_group`, `mechanical_role`, `mechanical_recipe`, and a nominal `assembly_pose`. `MechanicalService` atomically replaces an existing iris group when explicitly requested, rejecting dependencies from outside the group; manual timeline edits to replaced pieces are intentionally regenerated. GUI, trusted Python and structured AI use the same command. No kinematic solver or motion clearance guarantee is provided.

## v1.4.1: reusable CAD classes

`domain/templates.py` defines `TemplateDefinition` and discriminated `TemplateCommand` (SQLModel via ParametricModel). `Project.cad_templates` holds definitions in the existing JSON aggregate, so persistence shares the project revision and requires no new database table. CAD bodies optionally carry `template_id`; the geometry recipe is an independent materialized snapshot. `TemplateService` validates canonical recipes, numeric bindings, names, unique IDs and B-rep solidity, resolves feature IDs, and creates deterministic UUIDs for replay/approval. It is the only constructor/update/copy implementation. Definitions are immutable; no automatic propagation to existing instances. Old projects default to an empty class list, and history fingerprints omit empty definitions to preserve old approved history. Existing pending proposal hashes may require regeneration after upgrade.

`cad/template_api.py` binds the stored recipe to a real Python subclass of the existing bridge `Obj`; `Bridge._replace` preserves live object identities. The FastAPI router `templates.py` injects the shared service, and `ProjectPatchEngine` dispatches structured `template` operations to it. `TemplateLibrary.svelte` consumes the central API client and exposes editable numeric inputs; it never calculates geometry. JSON definitions are portable. Group-wide class instantiation and cross-object dependency graphs are not implemented. `verify.sh`, `verify-windows.bat`, and the CI workflow exercise real dependencies and integration; unlike isolated test runs, they do not substitute SQLModel.

## v1.4.2: definizioni multicomponente

`domain/assembly_classes.py` definisce DTO SQLModel non-table, `services/assembly_classes.py` gestisce snapshot locali e ricette native, ID e riferimenti booleani rimappati, istanze indipendenti, rigenerazione atomica e gerarchia di traslazione. `TemplateService` instrada i nuovi comandi `assembly_*`, mantenendo lo stesso endpoint FastAPI e la stessa pipeline di proposta LLM. `cad/assembly_api.py` espone classi Python dinamiche e handle; Svelte `AssemblyClassLibrary.svelte` riutilizza il client API. Le definizioni e le istanze sono campi JSON del modello Project, senza nuova tabella. L'impronta dei membri evita sovrascrittura di modifiche dirette. La gerarchia è solo XYZ; vincoli cinematici, rotazioni di gruppo, formule, ereditarietà e classi annidate rimangono futuri.

## v1.5.0 — Relations, interference and motion

`domain/formulas.py` is the pure bounded arithmetic engine. `TemplateService` and `AssemblyClassService` apply formulas to existing bindings before generating geometry. `domain/interference.py` defines typed static and sampled reports. `InterferenceService` checks world-space final solids using broad-phase AABBs and exact intersections; it is shared by CAD mesh refresh, template command reports, Python and assistant preview. `SliderConstraint` is persistent assembly state validated against its parent; `AssemblyClassService` applies relative translation and limits. `MotionService` evaluates a copy at discrete travel samples and returns typed reports. The FastAPI routers only delegate. Svelte `FormulaEditor`, `InterferencePanel` and `SliderJoint` are reusable views; they do not implement engineering calculations. No LLM dependency is introduced. Warnings are advisory; do not infer clearance or continuous motion safety from a clear sample.

## v1.6.0 — Rotational state and declared transmission

`RevoluteConstraint` and `GearCoupling` are validated Project JSON state. `AssemblyClassService` rebuilds from the class zero pose, transforms all member bodies and internal cutters, and validates driven angles atomically; it rejects rotating parents, cyclic/chain gear couplings, and incompatible limits. `MotionService` uses the same service for non-mutating sampled sweeps with explicit invalid samples. `InterferenceService` adds optional B-rep distance checks behind an AABB gap broad phase. `TemplateService` exposes the shared clearance and sweep queries to the thin FastAPI router; `RevoluteJoint.svelte` and `SliderJoint.svelte` use the central API client. Python class handles and structured LLM commands use existing template dispatch. Preserve old fingerprints when new optional state is absent. No solver for arbitrary axes, gear contact, physical load or continuous motion is implied.

### v1.7 — Anchor / rigid-frame extension
`domain/rigid.py` composes rotations in the same Rz Ry Rx convention used by the B-rep kernel. `Anchor` and `PointMate` are serializable in `domain/assembly_classes.py`, using the bounded `FormulaEngine`. `AssemblyClassService` reconciles point mates parent-first on a project copy, validates fingerprints and external references, and propagates declared gear ratios across acyclic same-parent chains. Project validation checks anchor coincidence and gear references/cycles. `MotionService` includes transitively driven groups in sampled collision focus. GUI `AnchorEditor`, `RevoluteJoint`, Python class handles and structured LLM `TemplateCommand` invoke that service. `ProjectFingerprint.snapshot` omits new default fields to preserve legacy approved-history hashes. Points are recipe-relative and translation-only, not face references or a general kinematic solver. Do not silently claim physical validity based on a point mate or declared angle ratio.

### v1.8 — Paired printable joints

`JointSettings` is the canonical command schema. `JointKernel.prepare` converts supported autonomous primitives to equivalent local timelines; `JointKernel.build` produces paired B-rep operations with local material checks. `JointService` assigns stable recipe IDs, plans automatic placements, stores `joint_recipes` on the lower body, and replaces both feature sets atomically. `MechanicalService` shares the operation with the REST wizard, the Python bridge, and the structured assistant; `PrintableJointPreset` only composes validated command parameters. No database or UI code in the kernel. New prism features are explicit local Z extrusions with arbitrary polygon XY cross sections. Linked class instances are excluded rather than silently invalidating their source recipe; class-wide paired feature propagation is a future task.

### v1.9 closure recipes

`ClosureKernel` owns the rectangular closure geometry and nominal pose checks. `MechanicalService` dispatches `BoxClosureSettings` for the mechanical wizard, scripting bridge, assembly generator catalog and AI patch engine. `EnclosureService` reuses the geometry features and maintains generated case roles. `PlacementService` estimates closure protrusions for package scoring. Do not duplicate closure geometry in frontend or LLM adapters.

### v2.0 access and coupling

`domain/access.py` declares the bounded hatch, portal, direct mounting and fastener schemas. `cad/access.py` builds timeline features and checks B-rep material, pairwise interference and sampled movement. `MechanicalService` dispatches all commands; `bpy_bridge.py` provides Python wrappers; `MechanicalWizard.svelte` provides manual parameter entry and mesh preview. `AssemblyClassService` registers the two standalone generators. Direct operations preserve body IDs and append features; they do not have a general face solver or parametric multi-body dependency graph. The original AI proposal approval path is unchanged.

### v2.1 planar surface attachment

`domain/face.py` owns face pick/reference, shared hardware/hatch parameters and dependent part metadata. `cad/faces.py` resolves a unique planar surface in the current local B-rep and applies machining in a right-handed local frame. `TimelineKernel` evaluates the new typed feature variants, reusing `AccessKernel` tools. `FaceAttachmentService` validates before commit and maintains dependent role IDs. `geometry.solid` reconstructs a `face_part` in the host's current pose; domain validation checks required roles. `Viewport` supplies a world-space hit/normal, `FaceAttachmentWizard` previews the server result and supports numeric input. Python and AI both use `MechanicalCommand`, with no new geometry engines. Scope and limitations are documented in the scripting guide.

### v2.2: planar face coupling
`CouplingParameters` and `FaceCouplingFeature` define a paired, serializable machining recipe (one feature per side, shared coupling ID). `CouplingKernel` applies B-rep operations in the local face frame. `FaceCouplingService` owns atomic creation/update/removal, resolves references from the pre-feature timeline, aligns B to A using rigid matrices, checks insertion samples and returns a fresh object list. `check_coupling_links` enforces pairing, shared parameters and restrictions. `MechanicalService` is the single dispatcher for API, Python and structured proposals. `FaceCouplingWizard.svelte` captures two picks and performs preview/apply against a project snapshot. `FaceCouplingPreset` is independent of targets. Pose is explicitly recalculated, not continuously constrained; paired features are not yet portable as class members.

### v2.3 — Advanced paired joints

`CouplingParameters` centralizes style-specific settings and bounds. `CouplingKernel` constructs local planar B-reps (V/Z extrusions for dovetail and snap, U-axis cylinders for hinge, rectangular gasket groove). `FaceCouplingService` aligns opposite planar frames, validates nominal and sampled motions, creates/reuses/removes the stable hinge pin with `coupling_pin` metadata, and keeps paired timelines synchronized. `check_coupling_links` enforces pairing, pin cardinality/dimensions and no external booleans. Existing `MechanicalService`, Python preset and structured assistant dispatch reuse the same operations. Legacy features without `angle` use default 0. Browser wizard exposes only relevant controls. No elastic/contact solver, no global constraint solver, no automatic topology tracking.

### Composite Joint Engine (v2.4)

FaceCouplingService resolves connected components of a graph of paired features from a fixed root, checks rigid pose consistency and internal solid intersections. Coupled features share the uncoupled timeline prefix as a face reference. Snapshot assembly classes remap coupling IDs and expose shared joint parameters, regenerate pins and solve closed poses. No cross-instance couples or combined motion yet.

### Advanced Motion (v2.5)

`DriveSettings` is a discriminated member of `MechanicalCommand`; `MechanicalService` and the `AssemblyClassService` registry delegate to the same `DriveKernel`. Geometry remains serializable as ordinary body timelines. Polygonal ruled loft uses bounded `twist_degrees` and `top_scale`, defaults preserving existing straight extrusions. `manufacturing_reference` is intentionally distinct from electronic reference visibility: it stays in collision reports but is excluded from manufacturing exports. `MechanicalResult.reference_ids` lets previews and Python include references without adding them to the selected printable IDs. All geometric compatibility checks are nominal and atomic; no automatic motion constraint is inferred.

### v2.6 shaft profiles / rack pose
`domain.mechanical.ShaftSettings` extends gear/drive commands; `domain.parametric.ShaftBore` persists exact feature inputs. `cad.shaft.ShaftKernel` builds the cutter, `TimelineKernel` validates its material containment, and gear/drive kernels check the root envelope. `drive_angle` maps pinion angle to rack displacement within a bounded range. All three interaction modes share the mechanical dispatcher and assembly generator registry.

### v2.7 shaft / thread kernels

`ShaftKernel` builds keyed/straight-spline and blind tools; the shared `ShaftBore` model retains the feature on the timeline. `ThreadKernel` creates a bounded helical sweep and a complementary cutter, with sparse interior pose witnesses. `DriveKernel` uses both through the existing `MechanicalService`, so GUI, script and AI remain equivalent. Thread Boolean false negatives must be disclosed: a zero-volume intersection is not a proof of clearance.

### v2.8
`TimingKernel` is a pure geometry helper for generic tooth polygons and nominal open-belt length. `DriveKernel` delegates profile construction and continues to own nominal assembly validation and reference filtering. `HelicalThread` and `ThreadKernel` expose the thread-profile choice in the shared timeline. `IrisKernel` owns the prescribed ring/blade/follower transforms and estimates projected clear area using assembly poses; no contact solver is implied. `MechanicalService` remains the shared dispatcher for GUI, scripts and structured LLM actions. New fields have backward-compatible model defaults.

### v2.9

`cad/iris_profile.py` is a deterministic bounded polygon search with immutable cached output; `IrisKernel` owns geometry and projection, the shared mechanical service owns preview/command handling. `IrisSettings.blade_profile` defaults to classic for old projects. `MechanicalResult.iris_curve` is optional and contains sampled estimated axial area, distinct from B-rep interference checks. `cad.iris_curve` is read-only; the wizard and LLM command schema share the same bounded recipe. No solver or hardware validation is implied.

### v2.10
`cad/mounting.py` contiene le ricette B-rep per mozzi a morsetto e supporti cuscinetto; `DriveKernel` mantiene il controllo nominale e il posizionamento per stampa. `IrisKernel` può inserire una presa integrata, con ricerca deterministica nella regione planare libera dalle asole. `DriveSettings` e `IrisSettings` sono i contratti canonici per GUI, Python e LLM. La presa non costituisce un vincolo motore-iride; la geometria di riferimento del cuscinetto non è un pezzo stampabile.

### v2.11
`IrisDriveKernel` handles analytic inverse crank-link geometry and checks added solids. `IrisSettings` and `DriveSettings` are the shared typed contracts for the GUI, Python assembly generators and structured LLM actions. `TimingKernel.toothed_loop` generates a standalone generic belt; `MountingKernel` owns bearing retention geometry. The wizard samples the existing mechanical and mesh endpoints and keeps preview frames separate from apply. No provider dependency or new persistence layer.

### v2.12 — Rigid electronic package study

`domain/spatial_package.py` defines `PackagePose` (degrees / mm) and physical unit keys. The canonical `Project.package_poses` mapping is empty by default. `SpatialPackageService` applies absolute rigid poses to complete local carrier previews, retains the original local routing and netlist, transforms port frames, and compares conservative electronic B-rep envelopes against visible CAD solids under a bounded operation budget. It does not insert electronics into printable CAD. The old planar `LayoutService` and per-carrier export refuse active spatial poses rather than use invalid coordinate assumptions. `AssemblyService.preview` dispatches to the spatial service and provides an explicitly non-fabricable report. Inter-unit routes are omitted and reported as unresolved. `POST /placement/pose`, `cad.package_pose` and `set_package_pose` use the same validated service; `cad.package_study` calls the preview. `SpatialPackagePanel` reuses the project store, API and viewport. No automatic mounting, case generation for tilted boards, mechanical connector mating or collision guarantee.

### v2.13 — Bounded spatial packing and static shell
`SpatialOptimizeSettings` / `SpatialCaseSettings` bound the shared `SpatialPackageOptimizer`. It retains local layout and locked poses, enumerates orthogonal AABB contacts, and reviews candidates through `SpatialPackageService`. The shell is generated with `EnclosureRecipe`, explicit cavity, lid, stable role IDs and no inferred supports or ports. No automatic regeneration; reject an existing generated enclosure. GUI, trusted script bridge and structured assistant call the same service; no external provider needed. The GUI stages proposals until explicit application. No electrical routing, mounting, cable clearance, load or optimum guarantee.

### v2.14 — Smart Mounting & Wiring

`SpatialCaseSettings` estende in modo retrocompatibile la generazione case. `SpatialMounting` usa i B-rep elettronici conservativi e CAD derivati da `SpatialPackageService.preview(include_geometry=True)` (opzione interna, non serializzata nell'API). Aggiunge alla `EnclosureRecipe` box add/cut con ID deterministici, controlla ostacoli e verifica il progetto con il servizio esistente. Appoggi/guide opzionali, aperture ortogonali da porte confermate e non interne, sweep di estrazione +Z, cilindri/sfere per percorsi cavo dichiarati. `mounting` è un report, non un nuovo stato canonico. Budget 500 intersezioni, errori kernel propagati. Il router e la proposta LLM restano gli stessi; Python aggiunge preview_spatial_case. Non si verifica mating, serraggio, elasticità, raggi di curvatura, cablaggi tra loro, routing automatico, rigenerazione coordinata o stampa fisica.

### v2.15 — Spatial connector alignment and routing

`domain/spatial_connections.py` defines bounded reviewed input DTOs; `SpatialConnections` composes the port frames and delegates to `SpatialPackageService` for all poses and static checks. Router uses A* on coordinate planes of conservatively inflated visible-body AABBs and validates the final polyline with `SpatialMounting`. Canonical `Project.spatial_cables` stores at most six world-frame paths, not net connections; empty field omitted by history fingerprint for backward compatibility. Spatial preview derives reference tube meshes and rechecks cable collision status. Case sizing incorporates stored cable envelopes and revalidates after construction. Existing planar guards remain active. GUI, Python and structured assistant share the service; no arbitrary LLM code. No persistent connector constraint or routing through cavities, bend-radius or wire-wire solver.

### v2.16 — Advanced Wiring & Retention

`cad/cable.py::CableCurve` centralizza raccordi tangenti analitici, lunghezze e approssimazione a corde con maggiorazione conservativa della sagitta; le capsule risultanti alimentano `SpatialMounting`, `SpatialPackageService` e `SpatialConnections`. Il controllo cavo-cavo usa distanza fra segmenti e somma dei raggi degli inviluppi. `SpatialRouteSettings` e `SpatialCablePath` estendono il contratto condiviso con `min_bend_radius`; il default zero preserva la geometria precedente. Il router A* resta euristico e conservativo: riserva spazio per i raccordi, poi rifiuta geometrie non raccordabili. Le guide aperte a U del case sono tre feature additive `EnclosureRecipe`, opzionali, verificate contro i corpi e i percorsi salvati. Niente nuova persistenza o endpoint; GUI, Python e LLM passano per i servizi esistenti. Non dichiarare validazione della flessione, della ritenzione o dell'assemblaggio fisico.

### v2.17 — Spatial dependency engine
`Project.spatial_dependencies` stores a typed plan, source/output fingerprint and managed case object hashes. `SpatialDependencyService.regenerate` makes a validated private project copy, protects unmanaged and edited enclosures, orders unit mates, applies root poses, routes linked cables from confirmed port frames and regenerates the case using existing services. Derived case IDs remain stable. GUI preview/apply, Python bridge and structured assistant command all delegate to this service. A fingerprint comparison in the spatial preview marks external edits stale; no automatic continuous solver, no global dependency graph for mechanical classes, no physical assembly guarantee. Replacing the complete plan explicitly removes omitted managed outputs, not independent ones.

## v2.18 dev — Advanced CAD
`domain/parametric.py` contiene DTO discriminati e validazione dei piani, percorsi e trasformazioni. `cad/advanced.py` valuta utensili locali B-rep; `TimelineKernel` verifica ciascuna lavorazione. `MechanicalService` applica le feature su copie del progetto, tramite lo stesso comando per Python e proposte AI. Gli editor Svelte aggiornano i DTO, senza calcoli geometrici. `CadService.measure` legge le geometrie finali trasformate. I pattern sono repliche di utensili estrusi, non un grafo di dipendenze fra feature; shell seleziona una faccia piana locale estrema; lo sweep usa una polilinea. La release dev non comprende il solver generale di sketch né certifica il deployment.

## v2.18.0-dev.4 — Polygon constraint and planar reference increment
`domain/sketch.py` validates bounded constraint DTOs; `cad/sketch.py` uses SciPy least-squares and polygon validity checks, returning a local numerical rank estimate. `TimelineKernel` and `AdvancedKernel` resolve canonical profile constraints. `MechanicalService` shares autonomous-body guards between `sketch_update` and `advanced_cad`, validates a copied scene, and preserves IDs. Oriented extrusions optionally use a confirmed planar `FacePick` resolved against prefix geometry by `FaceKernel`. `CadService.measure_faces` measures final world-space planar normals. Thin CAD endpoints expose read-only solver and face measurements; the structured AI command union and Python bridge reuse the service. GUI source integration is not certified. No general persistent topology or arbitrary curve solver.

### v2.18 dev.5
`is_stale` and `require_exportable_scene` in spatial dependency domain share fingerprint checks across preview and CAD export. API accepts optional canonical Project; GUI supplies it. Managed regenerated case metadata requires project context. Legacy unmarked object-only exports remain compatible but cannot verify provenance.

## Stato corrente e consegna
Il registro `docs/PROJECT_STATUS.md` indica la release corrente, il perimetro delle verifiche e le attività residue. Le regole di consegna in `AGENTS.md` impongono uno ZIP completo verificato e la documentazione sincronizzata a ogni incremento.

### v2.18.0-dev.6 — Mixed Sketch Engine
`domain/mixed_sketch.py` defines discriminated DTOs for ordered line/arc/circle entities and typed constraints referencing stable IDs; legacy polygon DTOs are unchanged. `cad/mixed_sketch.py` solves closure and user constraints with bounded SciPy least squares, estimates local Jacobian rank, then verifies an exact OCCT wire/face. `TimelineKernel` and `AdvancedKernel` consume the shared wire constructor. The stateless `/api/cad/sketch/mixed/solve` endpoint previews a profile; `MechanicalService` applies `mixed_sketch_update` to a deep copy with the existing autonomous-body guard, revalidating all solids before returning. The Python bridge and structured mechanical proposals reuse the same path. Svelte `MixedSketchEditor` is a backend-validated JSON editor, not a graphical arc authoring tool. The Project JSON payload remains canonical; no DB migration is introduced. At dev.6: one closed contour only; circle is standalone. See dev.8 for inner-loop support. No global solver, topology identity or physical validation.

### v2.18.0-dev.7 — Associative Feature Pattern Engine

`domain/parametric.py`: `FeaturePattern` è parte delle union discriminate `Feature` e `AdvancedFeature`; contiene un riferimento `source_id` locale alla timeline, non una copia dei parametri. `BodyTimeline` verifica ordine, tipo di sorgente, attivazione, unicità degli ID e budget di copie. Il grafo è aciclico per costruzione (soltanto riferimenti all'indietro). `cad/parametric.py` raccoglie soltanto i delta richiesti dalle ripetizioni attive; `cad/feature_pattern.py` calcola entrambe le differenze B-rep prima/dopo e trasforma la variazione di materiale in coordinate del corpo. La copia deve trasferire il volume integrale del delta entro tolleranza e lasciare un solido unico valido. Non si ripete la selezione di facce o spigoli; un taglio originale parziale produce una copia della porzione effettivamente rimossa. Non è un solver topologico generale.

Il comando `advanced_cad` passa per il servizio meccanico esistente e ricostruisce le geometrie prima di pubblicare il risultato; `cad.pattern_feature` usa lo stesso comando, così come le proposte strutturate LLM. Le classi Python possono vincolare le quote della sorgente tramite i binding esistenti: il delta è derivato a ogni build, non persistito. `FeatureTimeline` e `PatternFeatureEditor` offrono selezione di una sorgente precedente, trasformazioni, numero di copie e protezioni di ordine/rimozione. Il percorso GUI generico rimane un editor di bozze con validazione geometrica tramite backend, non una transazione atomica completa. Nessun nuovo endpoint né tabella. Gli archivi precedenti senza pattern mantengono lo schema precedente.

### v2.18.0-dev.8 — Multi-Contour Sketch Engine

`MixedProfile` adds optional `holes` to the canonical outer `entities` loop. The solver allocates global entity slots and applies implicit closure independently to each non-circular loop, preserving stable IDs and typed constraints. `MixedSolveResult` carries resolved `entities` and `holes`. `_region` validates exact OCCT face intersections, wire separation and the area/validity of the resulting planar face; strict holes only, no nested islands. `mixed_wires` is the shared extrusion input for `TimelineKernel` and `AdvancedKernel.extrude`, including face-associated and explicit pattern tools. `mixed_wire` rejects holes rather than silently discarding them in unsupported loft/revolve/sweep operations. `MechanicalService` persists solved holes on a copied project; the JSON editor forwards them. Existing project payloads default to no holes; no schema migration of the database is introduced or certified. The same solver and command paths remain available to Python and LLM.

### v2.18.0-dev.9 — Planar Topological Reference Engine
`domain/face.py` adds optional versioned `PlanarFaceAnchor` to `FaceReference`. `cad/faces.py` captures real planar B-rep geometry; frame-local face UV fractions are independent of global body size. Matching requires compatible oriented normal, projected plane fraction (0.02 mm), exact loop edge-type multiset and normalized footprint overlap (>=40% of larger interval per axis). Reject zero/multiple candidates and anchors outside the face. The descriptor is a heuristic, not OCCT history or persistent topological identity. Existing references without anchor use the original resolver; no implicit upgrade. Existing TimelineKernel, mechanical services, Python and structured LLM paths share FaceKernel; the TS model mirrors the optional payload. No new endpoint or DB migration.

### v2.18.0-dev.10 — Graphical Mixed Sketch Editor
`frontend/src/lib/sketch/mixedDraft.ts` costruisce DTO di segmenti, cerchi e archi a tre punti e percorsi SVG; preserva gli ID e impedisce la rimozione di entità ancora referenziate. `MixedSketchEditor.svelte` mantiene una bozza locale con anteprima e applicazione separate, usa `ApiClient.solveMixedSketch` per ogni risoluzione e import JSON. Nessun endpoint o modello persistente nuovo. Il backend conserva l’autorità di validazione. Non viene validata atomicamente l’intera timeline da questo componente; i servizi di aggiornamento atomico già disponibili restano invariati.

## v2.18 dev.11 — Planar reference repair

`FaceRebindRequest` → `MechanicalService.rebind_preview` → `_rebind_prefix` → `TimelineKernel`/mesh, lettura senza scrittura. `FaceRebindSettings` (`face_rebind`) → stesso prefisso → `FaceKernel.make_reference` → sostituzione del solo `face_reference` nella copia → validazione strutturale e build di tutti i solidi → `MechanicalResult`. ID feature preservato per i pattern associativi; nessuna autoriparazione. `FaceRebindPanel` mantiene selezione e preview legate alla versione locale del progetto; applicazione esplicita. Il servizio non salva su DB e non aggiorna automaticamente piani spaziali.


## v2.19 — Directed parameter dependencies (dev.1)

Existing multipart definitions remain version 1. `AssemblyInstance.parameter_links` is optional on input and defaults to an empty map. A link identifies a writable numeric target in the owning instance and an existing source instance by stable ID plus its parameter name. Target = source × scale + offset. Internal class formulas continue to be resolved by `FormulaEngine` during `AssemblyClassService.build`; derived values may be sources but not targets.

`parameter_order` validates references and computes an acyclic order at instance granularity. `AssemblyClassService.execute` works on a serialized copy, rebuilds changed targets in source-first order using current values, validates geometry, then reconciles point mates and validates the whole candidate `Project`. Input remains unchanged on failure. `Project.references` rejects inconsistent stored link values (absolute tolerance 1e-8), invalid endpoints and cycles. Class members are checked against fingerprints before rebuilding; `no_external` retains the existing boolean/split dependency guard. No new database transaction or real-time background solver. `ProjectFingerprint.snapshot` excludes empty maps for historical state fingerprints. Old pending AI proposal base hashes can require regeneration because the full canonical model now has a new field.

API/template commands, Python bound class handles and LLM proposal schema use the same service. `ParameterLinkEditor.svelte` is experimental until full SvelteKit/browser testing. No automatic units conversion, no expression with multiple sources per target, no link between ECAD and CAD yet, no general constraint solver or nested definitions. Interference reports remain advisory. See `docs/PARAMETER_LINKS.md`.

### v2.19 dev.2 — composizione di classi
`AssemblyDefinition` v2 con source composite, `CompositeChild` e DAG di definizioni validato dal dominio. `AssemblyClassService.build` compila ricorsivamente usando il registro del progetto, FormulaEngine e i generatori esistenti. UUID per percorso figlio, appartenenza alla radice, limite di profondità e numero di parti. Nessun nuovo solver e nessuna istanza figlia autonoma. Contratto: `docs/COMPOSITE_CLASSES.md`.

## v2.19-dev.3 — Class Versioning Engine
`AssemblyDefinition.predecessor_id` descrive un grafo di genealogie indipendente dal DAG compositivo. Le istanze e i figli mantengono il proprio `template_id`. `AssemblyClassService.execute` registra revisioni distinte e migra esplicitamente le istanze compatibili, costruendo copie, verificando firma delle parti, propagando link e riconciliando gli agganci. Il modello Project valida la genealogia in caricamento. Vedere `docs/CLASS_VERSIONING.md` per limiti e contratti.

## v2.19-dev.4 — Multi-source parameter bindings
`ParameterLink | FormulaLink` share the persisted instance map and command. `binding_sources` supplies DAG edges and `binding_value` delegates arithmetic to the existing bounded FormulaEngine. Structural DAG validation is separate from evaluation of the regenerated values; Project load validates synchronization. All write paths continue through AssemblyClassService; no frontend evaluator or ECAD binding is introduced. Legacy affine payloads are unchanged. See `docs/MULTISOURCE_FORMULAS.md`.

## v2.19-dev.5 — CAD/ECAD nominal parameter bridge
`FormulaLink.sources` accepts `FormulaSource` (assembly→assembly) or `ElectronicFormulaSource` (read-only ECAD metadata). `domain/electronic_parameters.py` resolves confirmed nominal dimensions by stable electronics instance and component IDs. The snapshot is canonical at binding creation and explicit refresh, not during loading; stale drafts remain serializable. Only mechanical references participate in `parameter_order`; the shared `binding_value` reads snapshots for ECAD aliases. `AssemblyClassService.execute` stages all new snapshots on its local copy, protects owned bodies, propagates the DAG and validates the resulting Project. Existing template API and structured assistant command use the same path. Full-Project STL/STEP guards reject stale ECAD links; legacy object-only export has no provenance. Spatial recipes are refreshed separately. The GUI is a consumer, not a second solver.

## v2.19-dev.6 — Parametric transactions and flange closure
AssemblyClassService stages source updates and ECAD snapshots before DAG evaluation; then reconciles mates and optionally calls SpatialDependencyService on the candidate. The existing TemplateService supplies advisory interference reporting, Python adds a non-destructive preview/base fingerprint. ClosureKernel generates the new flange and lid using ordinary validated timeline features, with one shared list of XY holes. The standalone mechanical recipe, structured command and OOP generator reuse the kernel. Non-scalar flange_holes remains definition-level recipe data; only scalars are exposed to instance values. No change to physical or database validation guarantees.

## v2.19-dev.7 — Modular Nest
`domain/nest.py` declares the validated recipe. `cad/nest.py` produces four timeline objects using MechanismKernel and AccessKernel; gate motion and pair mating are checked through B-rep intersections at sampled poses. `MechanicalService`, `AssemblyClassService` and the Python bridge share the generator. `MechanicalWizard.svelte` and assembly library expose scalar settings and JSON list inputs (GUI not built). No new DB schema or persistent mate is introduced.

## v2.19-dev.8 — Parametric Nest Maze
`NestSettings` aggiunge campi opzionali `chamber_mode`, `maze_offset`, `chamber_widths`; default `straight` e nessuna lista mantengono le ricette precedenti. `NestKernel` costruisce le stesse feature timeline con posizioni di paratia ricavate da quote nominali o frazioni; controlla la somma, la separazione delle luci in modalità maze, l’interferenza delle guide e le aperture B-rep. Le liste non sono valori scalari assembly. I controlli frontend non sostituiscono il backend.

## v2.19-dev.9 — Modular Nest XY
`NestKernel.grid` converts fraction-defined orthogonal cells and edge overrides into ordinary timeline features, with additions before cuts. Port geometry reuses the X recipe via axis swap for Y ports. `NestSettings` maintains legacy defaults. Pairwise `nest_mating_offset(axis)` checks the same interface along X or Y. Existing services share the same kernel; list inputs stay in the definition. Svelte schematic is illustrative, backend authoritative. See `docs/NEST_GRID.md`.

## v2.19-dev.10 — Rounded Boxes & Free Nest Walls
`cad/rounded_box.py` centralizza profilo XY e controllo distanza da contorno; usa MixedProfile e lavorazioni oriented_extrude. NestKernel, ClosureKernel, AccessKernel e EnclosureRecipe lo condividono. I servizi automatici riservano margine rettangolare per elettronica e cablaggi; i nuovi default dei raggi sono omessi dai digest canonici. NestKernel genera pareti libere tramite rettangoli orientati sul segmento e applica i tagli dopo tutte le aggiunte. Il wizard converte la posizione assoluta dell'ingresso in offset legacy per la griglia, offre editor numerici delle liste e pianta dei fissaggi. AssemblyClassService conserva `free_walls` come dato ricetta anziché valore scalare. Nessuna duplicazione del kernel in JS, nessun DB schema nuovo, GUI sperimentale.

### v2.19-dev.11 — pareti curve e ingressi multipli
`NestSettings` contiene l'unione discriminata `LineWall | ArcWall` e le liste `WallEntrance`. `NestKernel` delega a `nest_paths.append_path_walls` per generare contorni chiusi lineari o settori anulari esatti tramite profili misti della timeline. Si aggiungono tutte le pareti prima dei tagli; gli ingressi sono validati rispetto alla cavità, alle guide, alle colonnine e alle altre paratie. `NestPathEditor.svelte` rappresenta una bozza numerica SVG; la geometria autorevole rimane nel backend condiviso con API, Python e LLM. Le liste sono ricetta, non quote scalari della classe.

### v2.19-dev.12 — Organic Nest Walls
`nest_spline.py` campiona una Bézier cubica e interpola offset condivisi; `nest_paths.py` riutilizza le verifiche di contenimento, conflitti, taglio e testimoni. `NestPathEditor` e `nestSpline.ts` sono anteprime numeriche, non solver. Vedere `docs/ORGANIC_NEST_WALLS.md`.

### v2.19-dev.13 — shared lid stack and persistent nest mates
`cad/lid_stack.py::LidStack` calculates nominal concentric stepped seats and validates plate/frame overlap; `ClosureKernel` and `NestKernel` generate canonical timeline solids, backing checks and separate panel role. Preserve legacy closure defaults. `NestMate` is a distinct typed mate variant; `nominal_mating_offset` is a pure domain operation, while `NestKernel.mating_offset` verifies sampled B-rep insertion. `AssemblyClassService` reconciles parent-first after parameter propagation and validates participating modules at their final poses when the network changes. `Project` validates nominal offsets and occupied ports on load; no B-rep collision test is implied by load alone. No automatic DB save, no continuous solver or physical seal guarantee. Structured command, Python and Svelte panels use the same backend services.


## Pavimenti rialzati dei formicai (v2.19-dev.14)
`FloorLevel` in `domain/nest.py`; `cad/nest_levels.py` aggiunge feature condivise al corpo dopo la costruzione delle sedi del coperchio, con guardrail B-rep. `NestKernel` è riutilizzato da Python, assembly e comandi meccanici; il wizard configura la lista, non esegue il kernel.

## v2.19-dev.15 — connettori, idratazione e torre
Guide meccaniche laterali rettangolari/a coda di rondine e quattro supporti per impilamento Z con calcolo esplicito della posa e cinque campioni; tunnel sullo stesso lato non combinabile per ora. Cartuccia idratazione removibile. Nuova ricetta `tower_nest` (timeline, API meccanica, classi OOP, Python e wizard sperimentale): ripiani circolari alternati, tubo nominale, coperchio con bocchettone superiore e tappo cieco opzionale. Vedere `docs/MODULAR_CONNECTORS_AND_TOWER.md`. Non confondere impilamento strutturale con comunicazione biologica; nessuna prova anti-fuga. Rete persistente Z, cartucce-porta universali, adattatori torre-box, ventilazione e prove fisiche ancora aperte.

## v2.19-dev.16 — Removable Nest Connector
`domain/nest_connector.py` definisce le quote scalari; `cad/nest_connector.py` genera un profilo poligonale B-rep e calcola il piano esplicito di accoppiamento riutilizzando `NestKernel`, `AccessKernel.free` e `nominal_mating_offset`. `nest_accessories` consente la guida femmina disassata sul lato con tunnel senza rilassare la riserva geometrica. `MechanicalService`, registro generatori assembly e bridge Python condividono il kernel. Il wizard invia solo parametri, non risolve l’accoppiamento. Il piano non viene memorizzato come relazione OOP o transazione DB.

## v2.19-dev.17 — Quick Connect & General Joint Library
Profili di guida condivisi (rettangolare/coda di rondine), comando generico `joint_key` e alias legacy, chiavi estraibili dall’alto con presa e cava cieca per coperchi pieni, maschio/femmina integrati anche nell’ordine inverso. Nuove opzioni wizard e Python. Piano esplicito X/Y, non rete persistente. 47 test aggregati conclusi (10 nuovi), 11 finali dedicati incluso progetto storico; non sommare sessioni. 8 STEP/8 STL dimostrativi, intersezione massima 0 mm³. Limiti: nessun fermo anti-estrazione, cartuccia-porta universale, applicazione automatica delle sedi su facce generiche o accesso superiore con cornice. SQLModel reale e build SvelteKit non verificati. Vedere `GENERAL_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.md` e `NEXT_PHASES_v2.19-dev.17.md`.


## v2.19-dev.17.1 — Retained Universal Joints
Chiavi estraibili dall’alto anche con coperchi incassati a filo e cornici, senza tagliare il pannello intermedio. Fermo opzionale a vite: quattro fori passanti nella presa, due fori coperchio e due piloti per host; ferramenta non modellata. `box_closure` supporta `side_rails` per `panel_frame` e `recess_adjustable` tramite lo stesso generatore usato dai formicai. Profili integrati conservati; piano esplicito solo per formicai, non nuova rete persistente. Wizard sperimentale; liste nella ricetta. Vedere `RETAINED_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.1.md` e `NEXT_PHASES_v2.19-dev.17.1.md`. Cartucce-porta e tappi universali, blocco senza attrezzi, sedi su facce arbitrarie e case ECAD ancora aperti.

### Cartuccia-porta universale (dev.17.2)
`DoorCartridgeSettings` → `MechanicalService` / `AssemblyClassService` → `cad/door_cartridge.py`, che riutilizza `AccessKernel` e `MechanismKernel` per la timeline e i controlli B-rep. Le tre parti sono autonome con ruoli stabili; il wizard invia il medesimo comando. Non modifica l’host e non fornisce un fermo autobloccante.

### Cartuccia associativa su facce (dev.17.3)
`MountedCartridgeParameters` estende le quote della cartuccia condivise; `FaceCartridgeFeature` conserva il riferimento planare e delega a `cartridge_mount.machine` la lavorazione locale. `FaceAttachmentService` gestisce i tre ruoli `face_part`, validazione e rollback. `FaceKernel.part` ricostruisce le parti sul prefisso timeline; i solidi seguono la trasformazione host. Wizard/API/Python condividono il comando. Vincolo: corpi autonomi e facce planari; integrazione ricette OOP e ritenzione fisica ancora aperte.


### Fermo rigido a baionetta (dev.17.4)

Parametri condivisi in `CartridgeParameters`; il kernel `door_cartridge.py` costruisce camera, asola e traversino. `pin_motion` è condiviso con `cartridge_mount.py` per verificare la rotazione e l’estrazione su host. Il default conserva la geometria legacy. Non è un fermo imperdibile, non è integrato nelle chiavi strutturali.

## Quick Lock — completamento dev.17.4
`bayonet_lock.py` definisce le dimensioni condivise del traversino e della sede; `door_cartridge.py` gestisce la corsa del perno protetto e il ponte imperdibile opzionale. `cartridge_mount.py` memorizza al massimo 32 ricette validate, con copia difensiva; non memorizza solidi OCC mutabili. `recipe_cartridge.py` collega le cartucce a box/formicai tramite feature planari e parti dipendenti; i servizi rimappano gli ID e trasformano il corpo, non le parti dipendenti. `nest_accessories.py` e `nest_connector.py` riutilizzano le sedi a baionetta per le chiavi strutturali. Liste geometriche ancora nella ricetta. Vedere il manuale `docs/QUICK_LOCK_COMPLETION.md`.

## dev.18 — Universal XYZ Connections
`domain/xyz_ports.py` definisce DTO delle aperture e del raccordo; `cad/xyz_ports.py` estende timeline canoniche dei box/formicai attraverso `JointKernel.require_material`, `AccessKernel.cyl/free`, senza duplicare geometria frontend. Sede +Z nel pannello se presente altrimenti coperchio; −Z nel fondo. Il raccordo usa cilindri esatti, ruolo stabile `adapter`, stesso generatore MechanicalService/AssemblyClassService/Python/LLM strutturato. Piano esplicito di accoppiamento box/torre con verifica B-rep campionata: non muta progetto e non aggiunge una relazione persistente. Liste nella ricetta, non override scalari. `tower_nest` supporta foro nella base allineato al primo ripiano e opzione tappo separata. Non confondere raccordo con sostegno strutturale; nessuna prova fisica o certificazione anti-fuga. Vedere `docs/UNIVERSAL_XYZ_CONNECTIONS.md`.


## dev.19 — Organic 3D Nest
`cad/organic_tower.py` riutilizza le rivoluzioni a profilo misto e i cilindri della timeline; DTO `domain/tower_nest.py`, servizi e bridge esistenti. Sonde B-rep locali per passaggi e fori radiali, non simulazione biologica.


## dev.20 — Modular Outworld
`domain/outworld.py` introduce DTO e liste limitate; `cad/outworld.py` riutilizza le timeline, RoundedBox, AccessKernel e i profili condivisi di `rail_joints`. Le sette parti hanno ruoli stabili; il generatore è registrato nel dispatcher e nel servizio delle classi assembly. `xyz_ports._module` include l'arena e le sedi Z usano `append_ports`. `rail_joints.side_connection_plan` riutilizza la generazione dei moduli e verifica le pose rigide campionate. Non aggiunge vincoli persistenti o collegamenti laterali passanti. Wizard sperimentale; nessuna simulazione di resistenza, tenuta o ottica.

## dev.21 — Accessori universali
`domain/accessories.py` definisce le tre ricette; `cad/accessories.py` le traduce in timeline condivise. Registrazione in MechanicalCommand, MechanicalService, AssemblyClassService e Bridge. `outworld.py` aggiunge tagli opzionali allo sportello con controlli locali. Nessun nuovo kernel CAD né simulazione fluidica.


## v2.19-dev.22 — Rete persistente XYZ e liste per istanza

`ModuleMate` estende l'albero di traslazione legacy senza riscrivere il kernel CAD. `AssemblyClassService.reconcile_mates()` riusa i planner geometrici per guide complementari, chiavi femmina-femmina e raccordi Z; genera componenti con ID deterministici di proprietà del figlio, controlla occupazione, cicli, impronte, posa e collisioni finali nella rete. Il dominio conserva firma della ricetta, offset e metadati delle parti gestite e controlla la posa nominale al caricamento. `Values` accetta le liste JSON dei generatori come override per istanza; formule e link sono numerici. Il pannello AnchorEditor e il servizio di comandi strutturati condividono la stessa API. Vedere `docs/PERSISTENT_XYZ_ASSEMBLY.md`.

Non è un solver 6-DOF: orientamenti arbitrari, connessioni multi-genitore e cicli chiusi non supportati; nessun controllo fisico, database o browser certificato.

## Dev.23 — universal fastener kits
`domain/fastener_kits.py` definisce le ricette; `cad/fastener_kits.py` usa i contorni RoundedBox e TimelineKernel condivisi. `services/mechanical.py` e `services/assembly_classes.py` registrano gli stessi generatori. `cad/access.py` aggiunge la svasatura con loft rigato alla lavorazione esistente, anche via FaceKernel. Nessun solver fisico o nuova dipendenza runtime.

## Integrated Closures (dev.23.1)
`cad/integrated_seals.py`: profilo anulare esatto e gola sottrattiva condivisa, svasature su fori esistenti; `cad/xyz_ports.py`: tappi nella ricetta, guardie e rifiuto mate chiuso. `cad/accessories.py` riusa cornice di ritenzione. Servizi enclosure/package_optimizer riusano gola e verificano pose; ID case deterministici, tre parti gestite dalla dipendenza, parametri nuovi opzionali e fingerprint retrocompatibile per default disattivati. Modello nominale senza simulazione elastica.


## v2.20-dev.1 — separazione logica/fisica
Project.nets resta canonico. ERCService emette diagnostica strutturata e viene riutilizzato da CircuitService. PrototypeRecipe separata rappresenta più basette con gruppi conduttivi e fili espliciti; PrototypeService usa union-find, non un secondo schema logico. API e pannello JSON separati; CAD/ECAD e persistenza delle varianti non ancora integrati. Vedi docs/PROTOTYPING_ERC.md.

## v2.20-dev.2: Physical Electronics Designer
PrototypeRecipe → prototype_geometry.geometry → PinPlacement derivati e report AABB → PrototypeService.check (union-find). Project.nets non modificato. Assi locali, origine superficie superiore, trasformazioni ortogonali; report geometry separato da complete. LayoutService/BoardRules per PCB legacy con min_annular_ring e min_drill_clearance. Pannello Svelte legge report; no calcolo ingegneristico nel frontend.

## v2.20-dev.3 — Routing & Hybrid Electronics
`PrototypeRoutingRequest` espone opzioni per proposta pura, endpoint `/schematic/prototype/route`. `route_prototype` usa il checker e la topologia condivisa `intrinsic_groups`, costruisce isolotti conduttivi, ricerca greedy limitata per rete, preserva i fili manuali e valida la ricetta finale; rollback degli errori. Tagli standard opt-in, nessuna modifica al Project o al LayoutService. UI anteprima/applica. Routing nominale, non 3D né persistente. Vedi `docs/HYBRID_ELECTRONICS_ROUTING.md`.

## v2.20-dev.3.1 — Integrazione tagli e approvazione
stripboard_planning usa UnionFind e intrinsic_groups condivisi; fili dichiarati e gruppi fissi precedono gli archi modificabili. prototype_routing ricalcola la proposta in approve_prototype e confronta un digest dell’intero snapshot. Nessun commit DB, nessuna autenticazione implicita.

## dev.3.2 — Hybrid Electronics
HybridRecipe → compile_hybrid (sottoprogetti PCB con LayoutService/BoardRules, contatti e inviluppi espliciti) → PrototypeRecipe interno → grafo e routing esistenti. Terminali esterni autorizzati, ID pin e indice verificati, snapshot di approvazione. Project.nets rimane canonico. Nessuna persistenza DB della ricetta o percorso 3D ancora.

## dev.3.3 — Spatial Wiring & Enclosure
HybridRecipe → compile_hybrid → PrototypeService + ERCService → plan_spatial (AABB, CableCurve, ricerca limitata) → EnclosureRecipe e verifica B-rep. apply_spatial_case ricalcola snapshot e aggiunge corpo/coperchio in copia Project, non DB. Riferimenti e quote canoniche conservati, nessun overwrite. Requisiti futuri Tripo/organico/idraulico in docs/ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md; separare asset mesh, volumetria e B-rep.

## dev.4.1 — Manufacturing & DC
ProductionRequest → compile_hybrid / PrototypeService / ERC → plan_spatial opzionale → report e ZIP di revisione; Gerber da LayoutReport fresco exportable. `DCRecipe` mappa esplicitamente le istanze bipolari R/V/I su Project.nets; MNA NumPy e deck .op sicuro, senza esecuzione esterna. API Manufacturing legacy conservata.

## dev.4.2
SpiceRecipe → compile_model → MNA G+C*s (AC) o Euler implicito (tempo), export deck sicuro per schemi dichiarati. Ngspice adapter solo CLI locale. Tripo: vedi sezione v2.23-dev.16 (moduli mimir).

## v2.21-dev.1: provider MCP e archivio organico
(Storico, sostituito in v2.23-dev.16) Il bridge Tripo, il client OAuth e i trasferimenti firmati erano in Forma; ora vivono nei moduli mimir `mcp_remoto` e `tripo3d`. OrganicArchive conserva GLB originali immutabili in data/organic, riferimenti per progetto, scale e lineage. Vedi docs/TRIPO_GUI.md.

## v2.21-dev.2 — segmentazione e texture
OrganicArchive → mesh_segmentation.segment_glb (grafo facce NumPy/SciPy) → indici separati su buffer/attributi/materiali originali → GLB derivato con nodi Part_*; routes segment/parts/isolate. OrganicViewport usa Three.js GLTFLoader, texture o colori, fit indicizzato. Remoto usa CLI MCP già autorizzata; scelta GUI senza invio automatico. Separare mesh, rig e BRep.

### v2.21-dev.2.1 — Planar Mesh Editing

OrganicArchive → mesh_editing (clipping, exact-weld diagnostico, Delaunay vincolata Shapely, bilancio volume) → nuovi GLB con UV interpolati e cap a materiale neutro. Una mesh attiva in coordinate locali, primitive multiple. API analyze-mesh/cut/repair-planar, pannello Organic, sorgente immutata. Edge manifold non prova solidità, spessore o tenuta; no B-rep o timeline persistente.


### v2.21-dev.3 — rigid rigging
`forma.services.mesh_rigging`: `suggest_rig`, `pose_rig`, `inspect_rig`; ricetta hash-bound, pivot in coordinate scena GLB, gerarchia rigida, materiali/UV invariati. Vedi `docs/MESH_RIGGING.md`. Non confondere skinning remoto, cinematica locale e giunto CAD fisico.


### Physical Joint Designer (v2.21-dev.4)
`forma.cad.physical_joints` genera kit CAD esatti indipendenti. `forma.services.physical_joints` associa frame/pivot in mm al rig immutabile e genera report, preview GLB non distruttiva e ZIP; route organic dedicate. Non confondere posizionamento, collisione campionata e ancoraggio effettivo alla mesh; non certificare stampa, carichi o tenuta. Vedi `docs/PHYSICAL_JOINT_DESIGNER.md`.

## v2.21-dev.5
Guscio organico locale `mesh_shell.shell_glb` conserva GLB esterno e genera cavità voxel conservativa; non certifica spessori. Griglia CAD `face_grid` su faccia piana B-rep con parametri pattern, pitch, web, border, depth, angle; passa per MechanicalService e timeline, preview e approvazione, `cad.face_grid` e update/remove. Vedi docs/ORGANIC_SHELL_DESIGNER.md; griglia conformale e reticoli volumetrici residui.

### Advanced Surface Grid (dev.5.1)
`cad/grid_patterns.py` genera aperture 2D deterministiche condivise; `cad/surface_grid.py` usa booleane esatte per facce piane, `services/mesh_grid.py` rasterizza intersezioni orientate, rimuove soltanto la prima parete valida e ricostruisce una mesh mediante marching cubes. La route `/organic/grid` archivia derivati immutabili legati al genitore. UI OrganicGridPanel + selezione punto/normale in OrganicViewport; nessun calcolo geometrico autorevole in Svelte. Separare texture sorgente da derivato voxel neutro.


## v2.21-dev.7 — Fluidic & Channel Designer
Reti ad albero in millimetri, tubi CAD, distributori con porte, canali organici sigillati con UV invariate e controllo conservativo dei vani. `services/fluidic.py`, route `/organic/fluidic-kit` e `/organic/channel`, pannello OrganicFluidPanel. Vedi docs/FLUIDIC_CHANNEL_DESIGNER.md, SAL e roadmap dev.7. Non certifica pressione, tenuta, portata, raggio di piega o montabilità.

## Fluidica avanzata (v2.21-dev.7.1)
`services/fluidic_advanced.py` affianca il servizio storico: sweep B-rep e riduttore coassiale, sottrazione voxel su asset statico, due bocche e protezioni esplicite. API organiche thin; originali immutati, derivati con parent_id. Separazione geometrica discretizzata, non idraulica.

## Organic Enclosure (dev.8)
`services/organic_enclosure.py` ricalcola il report ibrido spaziale e costruisce un inviluppo comune da elementi ECAD e B-rep CAD scelti. La ricetta è vincolata al progetto, all’asset e alla scala; applicazione/esportazione ricalcolano. Il vano è derivato dal motore Mesh Cavity; separazione tramite Mesh Editing. I riferimenti CAD/ECAD nel GLB di preview sono esclusi dagli STL. Nessuna modifica automatica del Project o dei sorgenti, nessun accesso provider. Vedi docs/ORGANIC_ENCLOSURE_DESIGNER.md.

## Mechanical Mounting Designer (dev.8.1)
`cad/organic_mounting.py` genera cartuccia B-rep indipendente. `services/organic_mounting.py` usa Mesh Cavity con post integrali e Mesh Editing per la sede organica; esegue sonde winding e booleane CAD per fori e riserve teste. Ricalcola studio spaziale, verifica inviluppi contro cartuccia e archivia derivato parent-linked. `/organic/cartridge-kit` e `/organic/mounting` per export, studio, preview e applicazione. Separare overlay da pezzi stampabili; nessuna prova fisica di fissaggio o tenuta.

## Organic Closure (dev.8.2)
`services/organic_closure.py` ricalcola MountingRequest, aggiunge sedi cilindriche sigillate e taglia sul piano comune. `cad/panel_retention.py` genera clip CAD separate. API `/organic/closure` e `/organic/retained-panel-kit`. GLB di riferimento non stampabile. Nessun claim di ritenzione o ancoraggio fisico.

## Organic Joint Attachment (dev.8.3)
`services/organic_hinge.py` compone taglio piano, mounting, ricostruzione locale del cap con piloti, cerniera B-rep e adattatori, ponte opzionale, controlli per semispazi e pose campionate. Endpoint `/organic/hinge-attachment` per studio/preview/export, senza scritture asset; fingerprint e approvazione. Kit CAD/STL separati da overlay.

## Organic Seal & Insert (dev.8.4)
`services/organic_seal.py` riutilizza il mounting e il channel sigillato, aggiunge la gola CAD tessellata e genera i due recessi sul piano split, senza voxelizzare il guscio. `services/organic_insert.py` verifica percorso verticale e piano di appoggio, esporta un inserto B-rep separato. API `/organic/seal-insert` con snapshot e conferma; overlay separati dai modelli stampabili. Nessuna verifica fisica.

## Organic Ports (dev.8.5)
`services/organic_ports.py` usa SealRequest senza idraulica preesistente, sweep CAD U, verifica AABB lungo il percorso, aggiunta vuoto e taglio Z. Raccordi e proxy guarnizioni CAD indipendenti; controlli nominali, non idraulici. API `/organic/ports` con studio e approvazione export.

## Organic Fastening (dev.8.6)
`services/organic_port_fastening.py` estende Organic Ports con foratura B-rep delle flange e retriangolazione locale del fondo -Z con piloti ciechi. `SealRequest.closure_seats` aggiunge sedi contrapposte prima del taglio. Margini conservativi e controlli nominali; ritenzione e tenuta non certificate. API esistenti retrocompatibili nelle ricette.

## Organic Insert & Access (dev.8.7)
`organic_insert_anchor.py` estende gli inserti con piloti ciechi +Z e CAD passanti; `organic_access.py` seleziona un contorno esistente sul bordo superiore e genera uno sportello indipendente. `organic_port_fastening.blind_bottom` accetta normale ±Z (default invariato). Route `/organic/seal-insert`, kind access, snapshot e approvazione. Nessuna fusione, tenuta o ritenzione fisica.

## Organic Combined Assembly (dev.8.8)
`organic_hinge._prepare_hinge` prepara il fianco +X e delega opzionalmente a `prepare_seal` o `prepare_ports`; esegue i piloti sulla stessa geometria risultante e ricontrolla gole e asse del condotto. Parti CAD separate, verifica campionata della ferramenta, proxy guarnizione solo chiuso, approvazione snapshot. Vedi docs/ORGANIC_COMBINED_ASSEMBLY.md.

## Print & Manufacturing (dev.9)
`services/mesh_lattice.py`: raster orientato, campi TPMS, gradienti e keepout, nuova superficie interna invertita con primitive sorgente immutate; route `/organic/lattice`, pannello OrganicLatticePanel. Non è un solver strutturale o slicer. Griglia passante e reticolo sigillato restano operazioni distinte.

## Lattice Manufacturing (dev.9.1)
`services/lattice_manufacturing.py` estende la ricetta TPMS con ricerca soglia e volume, passaggi espliciti voxel, screening e 3MF Core. Le modalità target e drenaggio sono distinte; le texture sono preservate solo sul ramo sigillato. API e parent precedenti invariati; nessun provider esterno.

## Manufacturing Analysis (dev.9.2)
`services/manufacturing_analysis.py`: planner assiale deterministico limitato che riutilizza `_drain_geometry` di `lattice_manufacturing`, screening non distruttivo mediante raster e mappe di sezione. `mesh_grid._raster` accetta una fase opzionale mantenendo il default storico. Nuova route `/organic/manufacturing-analysis`; nuove ricette `auto_drain` in `/organic/lattice`. Nessuna certificazione di stampa o resistenza.

## Manufacturing Optimization (dev.9.3)
`mesh_lattice.LatticeOptions` include rinforzi locali opzionali, target finale drenato e sonda. `manufacturing_optimization.py` coordina fino a 12 ricostruzioni complete e seleziona unicamente risultati entro tolleranza con vuoti nuovi drenati; sonda EDT discreta, non idraulica. `prepare_print_job` orienta una copia della mesh in mm sul piatto; export STL/3MF verificato, nessuno slicer invocato.

## Unified AI Designer (v2.22-dev.1)
`services/unified_designer.py`: discriminated union di 12 azioni e coordinatore senza esecuzione di script. Riusa ProjectAssistantService e motori organici/produzione; preparazione e consenso di trasferimento separati da bind/review/execute. Fingerprint di contesto/proposta/report, GLB derivati verificati per hash, kit confrontati con report approvato. `api/routers/unified.py` e workbench dedicato. Provider opzionali, nessun GLB/PDF/immagine inviato, nessun Tripo; client snapshot, non DB transaction. Una sola azione principale. Vedi docs/UNIFIED_AI_DESIGNER.md.

## Unified AI Workflow (dev.2)
`services/unified_workflow.py` coordina fino a otto azioni tipizzate del designer, mediante riferimenti espliciti a snapshot progetto e GLB virtuali. Ricalcolo in memoria del prefisso e hash di piano/approvazioni; nessun commit DB o archivio. Export ZIP con input, manifest, derivati e kit terminali. Limiti e contratto in docs/UNIFIED_AI_WORKFLOW.md.

## Multimodal evidence (dev.3)
`unified_evidence.py` prepara riferimenti selettivi PDF e PNG, vincola hash a testo/destinazione/immagini, usa il provider strutturato del workflow e non archivia asset. Kit Tripo locale con manifest, client OAuth esistente e consensi separati.

## Persistent Workflow (v2.22-dev.4)
`services/workflow_store.py`: SQLite standard locale, checkpoint JSON canonico con SHA-256, revisioni CAS, ricalcolo prefisso tramite `UnifiedWorkflow.checkpoint`, export selettivo. Manifest evidenze non firmato, senza allegati. Pubblicazione esplicita limitata a singoli derivati diretti dalla radice; nessuna transazione comune con DB progetto e archivio. Vedi docs/UNIFIED_PERSISTENT_WORKFLOW.md.

## Editor visuale DAG (v2.23-dev.1)
`frontend/src/lib/workflow/graph.ts` gestisce operazioni pure e controlli strutturali. `WorkflowGraphEditor.svelte` modifica il JSON nel pannello workflow esistente tramite invalidate; nessuna duplicazione del formato o cambio API. La validazione backend e la persistenza CAS restano autorevoli.

## Workflow Parameter Inspector (v2.23-dev.2)
Frontend schema-driven con contratto WorkflowPlan generato e test di parità. Bozza unica, modifica immutabile, applicazione tramite grafo e invalidazione esistente. Picker root per griglia usa coordinate mesh locali convertite in mm; backend resta autorevole. Nessun nuovo endpoint.


## Guided Workflow (v2.23-dev.3)

`guide.ts` provides three local examples, workflow stage and preview-prefix helpers, plus human-readable field labels. The guided and advanced interfaces share one plan and the same schema-driven inspector. `layout.ts` only controls visual offsets, bounded zoom and edges; visual changes never call `onChange` or alter approval hashes. The preview client may replay the approved prefix for an earlier mesh, using its verified token and the same backend route. A pending recipe blocks review/export/checkpoints. The existing backend remains authoritative; no new authorization model. The multimodal child binds local validity to the current plan stamp and blocks while parent is busy or editing. Layout is session-only. No browser build or usability validation yet.

## Inizia qui (v2.23-dev.4)
`QuickStart.svelte` e `workflow/quickstart.ts` collegano le attività guidate agli endpoint esistenti. Primitive indipendenti, circuito in sola lettura, archivio GLB e handoff a UnifiedWorkflowPanel con template e ID asset. Nessun nuovo kernel o API; vincoli ingegneristici restano backend. Navigazione iniziale semplificata, avanzata accessibile. Vedi docs/QUICK_START.md.

## Guided Box and Wiring (v2.23-dev.5)
`easykit.ts` crea comandi BoxClosureSettings e bozze di rete immutabili. QuickBox usa MechanicalService su un progetto CAD isolato, verifica l’elenco dei pezzi, mostra posa nominale e stampa, esporta esclusivamente gli oggetti revisionati. QuickWire usa CircuitService sul progetto candidato e ProjectStore.replaceIfCurrent per applicare solo dopo consenso e assenza di errori ERC. Nessun aggiornamento automatico della scena, nessuna nuova API.

## Guided Electronics (v2.23-dev.6)
`easyElectronics.ts` contiene funzioni pure per unione delle definizioni, ingombri nominali, bozza di inserimento ed estensione net. QuickComponent e QuickWire usano le API libreria e ERC esistenti e il CAS dello store locale; non sostituiscono i motori di layout e routing.

## Guided integration (v2.23-dev.7)
`easyEnclosure.ts` crea candidato locale immutabile; QuickElectronicsCase usa AssemblyService, ERC/layout, EnclosureService e CadService; il kit non contiene elettronica. `WorkflowSourcePreview` ricalcola prefisso approvato fino alla sorgente della griglia e restituisce GLB no-store. `surface_source` vincola SHA-256 e scala, `surface_required` blocca la ricetta guidata senza selezione. Default omessi per retrocompatibilità della serializzazione. Backend verifica prima del motore; nessuna attestation del click.

## Guided Openings (v2.23-dev.8)
`SurfaceOpeningOptions` e `opening_glb` riusano il kernel proiettato di mesh_grid, con una sola regione completa, centro sulla prima parete e controllo del vano. Azione Unified `surface_opening` con binding superficie riutilizzato. `connectPort/canConnectPort` in graph.ts usano il grafo autorevole; le porte sono click-to-connect. Nessuna nuova API remota.

## Guided Case Access (dev.9)
`guided_case_access.py` aggiunge feature B-rep al case planare semplice dopo generazione legacy, verificando volume, margini e materiale immediatamente dietro. Nessun salvataggio automatico, porta nominale e accessibilità completa non certificata.

## Guided Drafts (v2.23-dev.10)
`guidedDraft.ts` codec v1, storage locale esplicito e separato per progetto/attività. Non memorizza geometrie, circuiti, asset, credenziali o approvazioni. Confronto valore grezzo non transazionale tra schede; ricalcolo con progetto corrente obbligatorio. `GuidedDraftPanel.svelte` e `QuickStart.svelte` collegano le tre attività. Nessun nuovo endpoint o migrazione.

## Portable project configuration (v2.23-dev.11)
`portableBackup.ts` versioned envelope SHA-256, validates saved draft slots; project snapshot copied via `portable_project.py` and existing ProjectService.create, explicit new UUID and no external dependency migration. `ProjectManager.svelte` handles explicit copy and measurement import separately, no shared transaction. `scripts/check-local.py` read-only preflight. Backup excludes binaries/checkpoints/history; checksums not signatures. UI build/browser remain gates.


## Project bundle v1 (dev.12)
Bounded ZIP with exact manifest allowlist, hashes, local GLB references preserved in a new project namespace, verified checkpoint drafts without approval/evidence tokens, existing portable measure file. New routes /project-bundles/export, check, restore. Staged files and separate SQLite transaction before creating project; cleanup on known failure, not a global atomic commit. External STEP/PDF and spatial/hybrid/project patch dependencies rejected, global libraries excluded. UI uses existing project switch guard and measure codec.


## Dev.13 — launcher e dipendenze portabili
Avvio unico scripts/launch.py, loopback fisso e porta validata. Frontend e API relativi stessa origine; proxy Vite legge FORMA_PORT. Bundle v2 aggiunge esclusivamente STEP/PDF tipizzati dei componenti degli snapshot; verifica degli insiemi, hash e motori esistenti, installazione deduplicata prima della pubblicazione progetto. V1 compatibile. Rollback locale conservativo, non transazione comune né journal crash.

### v2.23-dev.14 — ripristino registrato
Il servizio project_bundle registra intento e ID checkpoint in SQLite prima di installare le dipendenze; lock OS condiviso fra restore e recovery, marker di proprietà per namespace GLB. Il progetto è pubblicato per ultimo. Il recupero esplicito offline controlla il database SQLite principale in sola lettura, identità del file, marker e ID checkpoint prima di ripulire esclusivamente le copie non pubblicate; conserva quelle già pubblicate. Nessuna transazione globale né cancellazione dei blob condivisi. CLI in scripts/launch.py, modulo forma.services.restore_journal. Vedere docs/RESTORE_RECOVERY.md.


## v2.23-dev.15 — backup spaziale
ZIP v3 conserva piani spaziali coerenti e snapshot con ID nuovo; blocca sorgenti obsolete e riferimenti non migrabili. Porta configurabile mantenuta. Vedere docs/SPATIAL_BUNDLE.md, SAL e verifiche dev.15; ibridi, build/browser e SQLModel reale ancora aperti.


## v2.23-dev.16 — Tripo nella GUI, codice centralizzato in mimir

Dipendenza verso mimir (installata dal launcher, `MIMIR_PATH`): Forma → `tripo3d` → `mcp_remoto` → `connettori`; `modelli_3d` è usato da Forma e da `tripo3d`. Nessuna dipendenza inversa.

| Modulo mimir | Responsabilità | Prima in Forma |
|---|---|---|
| `modelli_3d` | ispezione GLB 2.0, `spacchetta/impacchetta`, matrici di scena, ingombro, scala mm | `organic_assets.inspect_glb`, `mesh_segmentation.unpack/pack/integer`, `mesh_rigging.local_matrix/scene_world` (ora alias di import) |
| `mcp_remoto` | sessione MCP, OAuth loopback PKCE, token in memoria o su file 0600, catalogo chiuso, proposte monouso, registro, gestore di sessione | `tripo_mcp.py`, parte di `tripo_local.py` (eliminati) |
| `tripo3d` | ruoli dei tool, impostazioni ricordate, piani approvati (foto → modello, texture/PBR, import), libreria, trasferimenti via `connettori.invia_uscita`, CLI | `tripo_transfer.py`, resto di `tripo_local.py` (eliminati; `tripo_local` rimanda a `python -m tripo3d.cli`) |

In Forma restano solo:
- `services/tripo_progetto.py` — adattatore: cartelle dati (`tripo-auth/oauth.json`, `tripo-settings.json`, `tripo-journal/`), import in `OrganicArchive` con `mm_per_unit = lato_reale_mm / lato_maggiore(ingombro)` e `tripo_ref`.
- `api/routers/tripo.py` — rotte sottili `/api/tripo/*` dietro la sicurezza locale esistente; errori senza messaggi del provider (409 `host_storage` per lo storage da approvare).
- `domain/models.py` `OrganicPlacement` + `Project.organic_placements` (max 32) e `services/organic_placement.py` (crea, versioni derivate, cambio solo verso un discendente). Riferimento visivo: fuori da export B-rep/STEP e dall'interferenza CAD.
- Frontend: `components/tripo/*` (piccoli, riusabili), `services/organicScene.ts` (azioni scena condivise), `editor/tripoViews.ts` e `editor/organicPlacements.ts` (puri, testati), `components/glbScene3d.ts` (Three.js: cache per sha256, Y-up→Z-up, scala mm, composizione della rotazione attorno al pivot del gizmo).
