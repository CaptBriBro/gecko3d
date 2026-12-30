# Development conventions

**Usability requirement (v2.23-dev.3):** beginner-first interfaces by default; progressive disclosure for expert features, Italian everyday language, examples with explicit assumptions, units and clear recovery actions. No mandatory JSON or DAG for standard guided tasks; preserve explicit consent, backend validation and approval gates. Maintain one canonical recipe and separate visual state. Do not equate unit tests with novice usability testing; plan real task-based browser tests with novice users before beta.

Read `ARCHITECTURE.md` before changing the project. Preserve the dependency direction and public API contracts. Keep HTTP endpoints thin; business rules belong in services, domain validation in SQLModel entities, persistence in repositories. Prefer cohesive classes and dependency injection rather than global state. Extract reusable Svelte components; share project state via the store and HTTP through ApiClient. Do not silently guess datasheet values; retain sources and confirmation status. Add tests for each changed service and API contract. Do not expose local Python execution on a public server. Document incomplete functionality and test results accurately.

- Keep LLM providers agnostic; use `DesignProvider` and explicit profiles. Never hardcode a model, endpoint, API key, or provider choice in business logic or UI. Do not execute LLM-generated code. Treat extracted PDF content as untrusted evidence. Require human review before applying a proposed circuit.
- Keep layout settings in `Project.layout`; never duplicate engineering calculations in Svelte. Derive board bounds, physical routes and case envelopes from `LayoutService`; do not store a stale independent layout as the source of truth. Unrouted connections must be visible and excluded from 3D wiring. Do not claim fabrication readiness without real footprints, production DRC and user validation.

- Keep KiCad and STEP import in dedicated adapters, assets content-addressed, project copies explicit. Preserve source evidence and never infer electrical function or connector dimensions from a mechanical model. Shared port transforms and collision logic belong in backend services. Reference electronics must remain separate from printable solids.

- Parametric features are typed SQLModel DTOs and evaluated only in the backend TimelineKernel. Store the ordered history with the body in the canonical Project payload. Keep Svelte dimension inputs, sketch view and feature editors reusable; frontend geometry overlays are illustrative. Do not silently drop invalid features, or export invalid results. Use exact circles in the B-rep kernel. Keep manual geometry when adding an automatically generated case.

- Generated enclosures must use EnclosureRecipe and TimelineKernel, stable role IDs and labeled automatic features. Regenerate only tagged enclosure objects; preserve independent CAD objects and manual feature additions, and explicitly disclose that automatic steps and placement are reset. Electronic overlay geometry must not enter print exports. No unverified connector dimensions or fabrication guarantees.

- PCB routing, DRC and Gerber serialization belong in dedicated backend classes. Use `LayoutService` as the sole physical layout source. Never export estimated padstacks or unresolved/invalid routes; regenerate and validate server-side. Distinguish experimental export eligibility from production readiness. Preserve provider-agnostic LLM architecture.

- AI Project Designer: LLM proposals are typed, allowlisted commands, not executable scripts or unrestricted replacement JSON. `ProjectPatchEngine` validates references and preserves unrelated geometry. Bind approvals to canonical project and result fingerprints; recompute before applying. Do not silently drop nets or overwrite newer manual edits. `ProjectHistory` is shared by PDF import and incremental AI; keep bounded snapshots, respect optimistic revision locking, and refuse unsafe undo. Persist via the existing project repository only after explicit user save. Never transmit history snapshots, API keys, or binary model assets to providers; include only bounded relevant context. PDFs are untrusted evidence. Provider adapters implement the generic `StructuredProvider` contract; no provider/model defaults.

- Datasheet page rendering, region extraction and table heuristics belong to `PDFPageReader` and `DocumentContextService`. Use normalized unrotated PDF coordinates (top-left origin), bounded uploads/pages/images and SHA-256 provenance. LLM-proposed evidence is not verified by a hash alone. Preserve per-pin, per-port, component and pad sources. Never infer copper pad dimensions from physical pins. Datasheet-derived footprints remain provisional and fabrication-ineligible even when a component's general verification flag is set; a verified imported footprint is required. Do not select a provider automatically or execute PDF content or LLM-generated code.

- Component Builder: keep pad array calculation, package B-rep generation and keepout validation in dedicated Python classes. Never infer pin functions or turn a generated footprint into manufacturing-ready geometry automatically. Keep PDF binaries content-addressed in DocumentRepository; explicit archive action, validated reads, retained source evidence. All generated component assets are reference geometry, excluded from printable case exports. Preserve provider neutrality and the canonical Project model.

### Smart Assembly
- L'ottimizzazione del package deve funzionare senza AI, con lo stesso servizio utilizzato dal workbench e dall'LLM facoltativo.
- Conservare la netlist centralizzata, raggruppare i componenti sui carrier fisici e non inventare terminali di cablaggio. Non modificare istanze bloccate. Dati e geometrie non verificati non vanno promossi automaticamente alla produzione.

### Shared mechanical command contract
- Every engineering capability must expose the same deterministic service to the graphical/guided workflow, trusted local Python API, and optional structured LLM command. The UI does not calculate production geometry; never allow LLM proposals to execute Python. Preserve the canonical Project, SQLModel schemas, approval fingerprints, and existing independent bodies.
- Keep XYZ carrier placement and wire/ledge/retention checks in shared backend geometry. Do not equate heuristic envelope checks with validated mating, insertion, wire bend radius or mechanical strength.
- Mechanical tools: use typed commands and exact B-rep geometry, stable IDs for AI preview/apply, source fingerprints for print splits. Check available material and component intersections; refuse invalid joints. Preserve original solid and independent exportable pieces. Never present an iris blank kit as a validated moving mechanism or a generic motor flange as a manufacturer-specific fixture.

- Multipart mechanisms must preserve separate printable solids, shared recipes, role labels, and nominal assembly poses. Reuse the same service for GUI/Python/LLM. Document parameters and regeneration semantics in `docs/PYTHON_SCRIPTING.md`; never present a geometrically valid prototype as motion- or load-validated.

- CAD reusable classes: use immutable `TemplateDefinition` plus independent instance recipes; never copy live mutable recipe dictionaries across instances. Bind dimensions through stable feature IDs and validate through `TemplateService`. GUI, Python class adapter, and LLM structured operations must delegate to this service. Do not execute Python from an LLM proposal. Document unsupported group/constraint semantics and keep scripting examples updated.

- Multipart CAD definitions are portable immutable snapshots or validated native recipes; instances have separate values and IDs. Use `TemplateService`/`AssemblyClassService` for UI, scripting and structured AI. Never silently overwrite direct part edits or external dependencies; distinguish nominal translation hierarchy from physical mates or validated kinematics. Update Python documentation and tests with every command.

- Formula expressions must use the bounded AST arithmetic interpreter, never eval or exec. Derived values are read-only overrides, recalculated independently for each instance.
- Report CAD interference separately from geometry validity. Use final B-rep solids, preserve explicit incomplete status, and never present a sampled motion check as continuous collision detection. Keep UI, Python and LLM on the same services; update scripting documentation and regression tests for new commands.
- Revolute joint state: preserve zero-pose regeneration and parent-relative pivot. Never approximate angular coupling as verified gear meshing; apply all linked angles atomically and reject out-of-range motion. Clearance reports are opt-in B-rep distance checks with explicit incomplete status. Do not silently drop constraints when reparenting, and keep GUI/Python/LLM command semantics and documentation synchronized.

## v1.7 constraint invariants
- Named anchor expressions are bounded arithmetic, never evaluated as Python; validate all instance values when adding points. No silent cycles, no rotation of point-mated groups, no arbitrary relocation of a constrained instance. Reconcile parent-first, preserve independent copies. Retain the old Z-axis default for imported projects.
- Revolute geometry is rebuilt from the zero pose and rigidly rotated using Rz Ry Rx. Gear coupling is a declared, acyclic same-parent relation, not inferred engagement. Reject descendant-limit violations atomically. Keep interference warnings and sampled-motion limitations explicit in UI, API docs and AI prompts.

### Printable joints (v1.8)

Do not duplicate mating geometry in Svelte or LLM logic. Use `JointSettings` → `MechanicalService` → `JointService` → `JointKernel`. Treat `joint_recipes` as paired editing metadata, not a proof of strength. Do not silently detach class instances or change printing placement. Preserve stable recipe IDs on regeneration, reject insufficient material and never claim snap/hinge/dovetail mechanics or verified physical fit from static B-rep intersection alone.

v1.9: use `ClosureKernel` and `BoxClosureSettings` for rectangular lid closures across GUI, Python and AI. Keep body/lid/pin as separate solids. Never describe sampled geometry as continuous collision, elastic or strength simulation; preserve the distinction between box recipes and joints on arbitrary selected faces.

v2.0: access tools belong in `AccessKernel`, validated through `domain/access.py` and `MechanicalService`. GUI, script and AI use the same commands. Preserve existing solid IDs when directly machining. Keep separate printable parts, use explicit clearances, check material and sampled insertion, never claim continuous or physical validation. Include real generated geometry views and update Python documentation with each release.

v2.1: planar-face selection must be confirmed against the B-rep, not just triangle normals. Keep normalized local references in timeline features; reject missing/ambiguous surfaces. `FaceAttachmentService` handles creation, update and removal atomically. Dependent `face_part` children are regenerated from the host and exported individually; reject orphans and independent transforms. Never describe normalized coordinates as a universal topology identity; sampled hatch checks are not continuous motion guarantees. Use the same typed commands in GUI/Python/LLM.

### v2.2: paired machining
Never edit or delete only one face_coupling feature; use face_couple_update or face_couple_remove. Preserve the coupling ID and feature IDs on updates. Recompute the face plane from its prefix timeline; do not use post-feature bounding boxes or mesh triangle IDs as persistent references. A is fixed, B is aligned; require explicit realignment after manual pose or dimension changes. Do not promise continuous collision safety, physical fit, or hardware simulation.

- v2.3 paired joints: preserve the distinction between normal insertion, lateral dovetail travel, sampled hinge opening, and elastic snap (closed geometry only). Never claim a watertight gasket or printable/fatigue-validated snap from B-rep alone. A hinge pin must remain linked and separate; validate deletion and synchronized dimensions. Maintain shared GUI/Python/LLM service path and document real limitations.

- Advanced Motion: extend DriveSettings / DriveKernel and shared assembly generator registry, never duplicate geometry in UI or LLM. Preserve reference geometry for collision checks but exclude `manufacturing_reference` from print/export selections. Do not equate valid B-rep with conjugate gear mesh or dynamic/mechanical verification.

- Shaft profiles must use the shared ShaftKernel and typed shaft_bore feature; never substitute a polygon for the circular D arc. Maintain compatible bore defaults, local coordinates and explicit clearance conventions. Rack pose is a shared generator parameter, not a continuous contact solver.

v2.7: keep `ShaftBore`/`HelicalThread` and `DriveSettings` as the single source of parameters. Do not equate helical Boolean zero with certified clearance or standard thread conformity. Keep the known out-of-phase point-witness regression test.

- v2.8: keep nominal timing-pulley geometry distinct from catalog belt compatibility; never export the belt envelope as a printable part. Treat thread profiles as prototypes. Iris actuation is a prescribed pose, not contact dynamics; report projected aperture and sampled collision results without claiming full closure.
- v2.9: preserve `classic` iris as legacy default; optimized curved profiles are discretized polygons, not guaranteed closure. Keep sampled projected aperture separate from B-rep interference and physical validation. Do not claim optical sealing or continuous collision detection. Use the same validated `IrisSettings` for GUI, scripts and structured proposals.

- v2.11: preserve the distinction between prescribed kinematics, sampled B-rep interference, physical validation and tooth conjugacy. The generic worm/wheel pair deliberately does not mesh. The servo and bearing references must never be exported as printable parts. Keep the motion preview read-only and the Python manual synchronized.

- v2.12: a spatial unit is a complete carrier or standalone module; preserve local routing and netlist. Store absolute `PackagePose` in `Project.package_poses` and use the shared service. Never export old planar manufacturing layouts or regenerate a case using untransformed coordinates when spatial poses are active. Distinguish static conservative envelope overlap, real B-rep collision, and mounting/connector/cable validation. Keep reference geometry out of print exports; use only declared port dimensions. The local script preview has no STEP asset repository; report fallbacks explicitly.

- v2.13: optimize complete unlocked physical units only; do not reinterpret local routes. Treat AABB search as a heuristic, preserve fixed CAD, require the existing spatial service for final checks. The spatial enclosure is a static study without supports, ports, cables or retention. Never claim it is manufacturing-ready. Refuse replacement of existing cases without explicit deletion and preserve the planar manufacturing guards.

- v2.14: `SpatialMounting` genera appoggi/guide conservative e aperture esclusivamente da quote dichiarate e confermate. Non confondere gli appoggi con fissaggi. Non dedurre connettori, terminali, percorso o compatibilità elettrica; le verifiche di estrazione +Z e dei cavi dichiarati sono report geometrici, non un piano di montaggio. Conservare le ricette e i guardrail di v2.13.

- v2.15: require explicit connector compatibility confirmation and confirmed metadata; align entire mobile physical unit, never infer electrical compatibility. A* uses conservative obstacle envelopes and declared free endpoints; preserve canonical saved world-frame cables and recheck on preview. No implicit electrical connections, no physical mating guarantee, no automatic terminal tracking. Saved cable references never enter print exports.

- v2.16: keep bend geometry, analytic length and conservative sagitta envelopes in `CableCurve`. Do not infer the bend radius from cable diameter alone; use explicit user values. Distinguish the sampled centerline with conservative volume envelope from continuous mechanical deformation. Check saved cables against each other; preserve the legacy sharp-corner default. Open cable saddles are only guides, not clamps or strain relief. Keep cable references out of print exports; use shared GUI/Python/LLM contracts.

- v2.17: gestire il piano tramite `SpatialDependencyService`, con copie atomiche, ordinamento topologico e rifiuto di cicli, unità bloccate e modifiche ai case gestiti. Non dedurre compatibilità o pin; terminali liberi con offset esplicito, non collegamenti elettrici. Non sovrascrivere case non gestiti. La rigenerazione è esplicita, lo stato obsoleto è segnalato nello studio; nessuna garanzia di solver continuo o esportazione protetta da ogni percorso legacy.

- v2.18 dev: usare `AdvancedFeature` e `AdvancedKernel` nella timeline e nel comando condiviso `advanced_cad`. Piani e percorsi in coordinate locali, misure su B-rep trasformato in coordinate mondiali. I pattern replicano utensili estrusi dichiarati; rifiutare copie senza effetto o solidi invalidi. Shell interna solo su faccia piana estrema non ambigua. Non descrivere questi strumenti come solver di sketch o riferimenti topologici persistenti. Conservare il progetto originale in caso di errore. Non dichiarare verificati SQLModel, API, browser o build se sono stati testati solo i kernel isolati.

- v2.18 dev.4: keep polygon constraint solving in `cad/sketch.py`; preserve constraints in the canonical profile, report local Jacobian rank only. Use `sketch_update` and `advanced_cad` shared autonomous-body guard; do not bypass owned recipes or paired joints. Resolve oriented-extrusion face references against prefix B-rep via FaceKernel; reject ambiguous or missing references. Face-angle indices are transient. Do not claim general persistent topology, arc/tangent constraints, browser or real database verification.
- v2.18 dev.4: i vincoli del poligono sono dati serializzati; `sketch_update` sostituisce la lista completa, risolve dal profilo corrente, valida tutti i solidi e conserva l'ID del corpo autonomo. Non aggirare ricette, classi o giunzioni. Il riferimento faccia di un'estrusione orientata deriva dal `FacePick` reale in coordinate mondiali e viene risolto a ogni build della timeline; non è un ID topologico universale. Il taglio associativo va verso l'interno, l'aggiunta verso l'esterno. Indici facce di misura transitori, mai salvarli come riferimento. DOF stimati localmente. Non dichiarare verificati build SvelteKit, SQLModel, API o browser sulla sola base dei test con shim.

- v2.18 dev.5: use full Project for CAD export; never silently regenerate stale case on export. Preserve `spatial_managed_case` marker and case hashes. Old object-only API is not a provenance guarantee.

## Consegna obbligatoria di ogni incremento
- Alla fine di ogni intervento consegnare un archivio ZIP completo del progetto aggiornato, non soltanto patch o file singoli, e fornire il link diretto. Verificare l'integrità e la presenza dei sorgenti prima della consegna.
- Aggiornare sempre README, documentazione delle funzionalità/API interessate (incluso `docs/PYTHON_SCRIPTING.md` per modifiche allo scripting), architettura se cambia, esempi e registro delle verifiche. Aggiornare `docs/PROJECT_STATUS.md` con versione, modifiche, limitazioni, backlog e prossima fase. Conservare i report storici.
- Registrare soltanto test effettivamente eseguiti, distinguendo test isolati, integrazione, build e prove fisiche. Indicare esplicitamente le verifiche non eseguite e gli eventuali shim. Non dichiarare una release stabile senza i requisiti di qualità.
- Se un intervento resta parziale, consegnare comunque uno snapshot completo verificato, con stato e limitazioni; non promettere consegne future senza un artefatto.

### v2.18 dev.6: profili misti
Conservare gli ID delle entità; `MixedProfile` descrive un singolo contorno orientato (chiusura automatica nel solver) oppure un cerchio autonomo. La tangenza riguarda entità consecutive orientate; le quote sono mm e gradi. Usare `solve_mixed` e `mixed_wire` per geometria esatta, `mixed_sketch_update` per applicare un profilo completo ai corpi autonomi con verifica delle lavorazioni. Non confondere rango locale con unicità globale, non promettere loop multipli/fori interni o solver universale. Il JSON dell’editor deve essere validato dal backend, mai eseguito.

### v2.18 dev.7 — Pattern associativi
`FeaturePattern` conserva `source_id` di una feature precedente dello stesso corpo; `TimelineKernel` registra solo le differenze B-rep delle sorgenti attive. `FeaturePatternKernel` replica la differenza di materiale, non riesegue la feature. Rifiutare sorgenti mancanti/disattivate (per pattern attivo), non supportate, automatiche, delta misti/nulli, copie parziali o sovrapposte, risultati non validi. Count include la sorgente; massimo 32 elementi per pattern e 96 copie associative attive per corpo. Conservare guardrail dei servizi e binding delle classi. Le modifiche generiche della timeline GUI possono ancora produrre bozze geometriche non valide; non descrivere la GUI come transazionale, né dichiarare build/browser/persistenza verificati.

### v2.18 dev.8 — Contorni interni
`MixedProfile.entities` è il contorno esterno, `holes` è una lista opzionale di loop ordinati. Gli ID sono globali al profilo; chiusura e tangenza consecutiva per loop. Preservare `holes` risolti nei servizi, nel JSON editor e nella serializzazione; non perderli in conversioni o lavorazioni non supportate. Usare `mixed_wires` per estrusioni, `_region` per la verifica B-rep; `mixed_wire` rifiuta i fori per loft/sweep/rivoluzione. Non consentire isole, annidamento o contatti, né equiparare separazione numerica a tolleranze di produzione. Limite 24 entità complessive, 8 fori. Non dichiarare una build UI o un DB reale sulla sola base dei test con shim.

### v2.18 dev.9 — Riferimenti planari
`FaceReference.anchor` è opzionale e versionato; nuovi pick B-rep catturano UV sulla faccia, piano e impronta normalizzati nel frame, firma dei loop. `FaceKernel` risolve solo un candidato compatibile, controlla il punto sulla faccia, non ripiega su legacy se anchor fallisce. Conservare resolver legacy senza migrazione implicita. Non chiamare il descrittore un ID OCCT o un riconoscimento universale; riferimenti a spigoli/vertici e riselezione generica rimangono aperti. Aggiornare demo e test dei consumatori condivisi.

### v2.18 dev.10 — Editor grafico misto
`mixedDraft.ts` contiene solo costruzione dei dati e funzioni di rappresentazione; nessun solver in TypeScript. `MixedSketchEditor` conserva la bozza, richiede validazione dal backend (anche per import JSON), non elimina implicitamente vincoli e scarta risposte se il profilo sorgente cambia. Anteprima e applicazione distinte. La callback di applicazione non certifica l’intera timeline né la persistenza. Non dichiarare compilato Svelte o verificato il browser sulla base dei test Node/TypeScript.

### v2.18 dev.11 — Riparazione riferimenti
`face_rebind` opera solo su estrusioni associative autonome attive e non automatiche. Usare `_rebind_prefix`, catturare il nuovo riferimento sul B-rep prima della feature (non sul solido finale), conservare ID, parametri e ordine, validare tutti i solidi e i pattern dipendenti prima di restituire la copia. `rebind_preview` restituisce soltanto mesh, mai un progetto da salvare o esportare. La nuova faccia determina l’orientamento dello sketch; nessuna riparazione automatica, nessuna garanzia di identità topologica o transazione DB. Non dichiarare verificata la GUI senza build/browser.


## v2.19-dev.1 — Parameter dependency graph
- Persistent `AssemblyInstance.parameter_links` map keyed by target writable numeric parameter; each link stores canonical source instance ID, parameter, scale and offset. Only affine numeric relationships; no units inferred, no arbitrary code. Reject instance-level cycles, missing references, derived targets, nonnumeric parameters.
- All mutations through `AssemblyClassService.execute`, propagate in source-first order before reconciling point mates; preserve IDs and fingerprints; do not overwrite dirty members or externally referenced boolean/split targets. No linked direct override. Copy independent; require explicit unlink before detach/delete. Unlink preserves existing fingerprint even if members dirty.
- Maintain backward compatibility: omit empty link maps in `ProjectFingerprint.snapshot`; validate links at project load. Do not silently drop incoming/outgoing links. A failed operation must not mutate input project.
- When remapping feature IDs in a multipart instance, remap `feature_pattern.source_id` too; definition binding IDs are unchanged.
- Continue mandatory full ZIP and documentation/report delivery. No claim of full GUI, database, HTTP or production verification from shim tests.

## v2.19-dev.2 — Composite Class Engine
- Conservare `AssemblyDefinition` v1 e fingerprint storici; source composite richiede v2. `CompositeChild.template_id` canonico; verificare DAG, profondità e limiti prima di generare.
- Riutilizzare `AssemblyClassService.build` e FormulaEngine; mai eseguire stringhe Python. UUID derivati dal percorso figlio, parti gestite dalla radice, nessun remap finale che rompa riferimenti di foglia. Validare intera composizione prima di salvare; non aggirare fingerprint e guardrail.
- Nessuna istanza figlia indipendente, rotazione locale, ereditarietà o migrazione revisioni; importare dipendenze prima della composita con ID originali. Documentare limiti e mantenere consegna ZIP completa. Non dichiarare SvelteKit/browser/DB verificati sulla base di test mirati con shim.

## v2.19-dev.3 — Class Versioning Engine
- `predecessor_id` è la genealogia, `version` il formato. Non cambiare ID delle vecchie definizioni; niente auto-migrazioni. Validare genealogia anche al load/import e omettere il campo nullo da fingerprint storici. Definizioni nella genealogia non modificabili via anchor_define.
- Migrazione esplicita con stessa interfaccia, binding, struttura, identità delle feature e figli; conservare quote scrivibili, ricalcolare derivate, applicare guardrail dirty/esterni/giunti e propagare link prima di restituire Project. Ritorno a vecchia revisione non è undo storico. Non dichiarare migrazione universale o audit immutabile.
- Consegna ZIP completa e documentazione; test mirati con shim non certificano DB, build o browser.

## v2.19-dev.4 — Multi-Source Formula Engine
- `ParameterBinding` conserva il JSON affine legacy oppure `FormulaLink(expression,sources)` con alias esatti, ID canonici e AST aritmetico limitato; usare FormulaEngine, mai eval. Tutti gli archi entrano nel DAG a livello di istanza; validare il grafo senza valutare quote transitorie, valutare dopo la rigenerazione delle sorgenti e verificare valori al load.
- Conservare guardrail di update, copia, unlink, detach/delete, fingerprint e migrazione; no conversioni unità, link ECAD, solver bidirezionale o transazioni DB presunte. Non dichiarare verificata la GUI senza build/browser. Consegna ZIP completa e documentazione aggiornata.

## v2.19-dev.5 — CAD/ECAD nominal parameter bridge
`ElectronicFormulaSource` references a canonical electronics instance ID and one of width/length/height/pcb_thickness, nominal local mm only, from a Component marked verified. The backend captures the component ID and numeric value; never trust supplied snapshot values on link creation. A saved snapshot is used for model validation and mechanical updates, allowing stale drafts to load; `electronic_parameter_status` compares actual metadata. `assembly_electronic_refresh` recaptures every existing ECAD source, then runs the existing mechanical DAG once; protect dirty or externally referenced parts and return a copy only after success. Missing/replaced/unverified sources must be explicitly repaired or unlinked; no implicit reassociation. Do not mix electronics refs into mechanical instance graph traversal. `require_exportable_scene` rejects stale ECAD links for full Project export. Object-only legacy exports cannot enforce this. No world-space dimensions, automatic conversion, live solver, electrical writes, database transaction or physical validation. Refresh spatial dependency plan separately, after parameter refresh. Preserve old formula JSON shape and document limitations.

## v2.19-dev.6 — Parametric transactions and flanged boxes
`assembly_transaction`: accumulate writable source updates and optional ECAD refresh; propagate DAG source-first once; reconcile mates, then explicit spatial plan regeneration. Return only validated Project copy; require fresh ECAD/spatial state, preserve prior guards. Preview fingerprint optional in Python; no DB transaction or guaranteed interference-free result. `box_closure(style='flange')`: rectangle shell dimensions exclude flange; matching through holes generated by shared ClosureKernel, validate 0.8 mm geometric web, independent counts per side or explicit XY list. `flange_holes` lives in generator definition, not scalar instance values. No thread, insert seat, counterbore, gasket or bottom flange; no physical validation. Do not lose legacy box recipes. See docs/FLANGED_BOX.md and docs/PARAMETRIC_TRANSACTIONS.md; preserve full ZIP and test provenance.

## v2.19-dev.7 — Modular Nest
Keep NestSettings as canonical DTO; NestKernel uses shared CAD features and exact B-rep checks. Opposite X ports, same declared interface, independent Y and Z offsets. `nest_mating_offset` is pairwise, not persistent; never claim automatic realignment or escape-proof geometry. Validate chamber and screw lists; preserve as generator recipe, not scalar parameters. Preserve older recipes and IDs. See docs/MODULAR_NEST.md. Deliver ZIP and test provenance.

## v2.19-dev.8 — Labirinto parametrico
Preservare la compatibilità `straight` legacy e il limite delle camere in serie. Usare `NestSettings`, non duplicare il solver in frontend. `chamber_widths` e `chamber_splits` mutuamente esclusivi; somma nominale al netto delle pareti e paratie; guide escluse dal calcolo nominale. `chamber_passages` prevale sull’automatismo; in modalità maze rifiutare aperture consecutive sovrapposte o troppo vicine. Verificare luce B-rep e mantenere guardrail di mating. Liste nella ricetta, non in quote scalari assembly. Non dichiarare verifica fisica o build/browser/DB sulla base dei test con shim. Consegna archivio completo e documentazione.

## v2.19-dev.9 — Modular Nest XY
Preserve `straight`/`maze` defaults. Grid settings remain canonical NestSettings; treat `grid_x_splits`, `grid_y_splits`, `grid_edges` as recipe lists (not scalar instance values). Orthogonal edges can be closed, open or removed. Validate guide and screw conflicts, B-rep openings, feature budget and pairwise mating; no claims of persistent automatic placement, physical safety or escape-proofing. Four ports on XY sides, not Z. Deliver full ZIP and test provenance.

## v2.19-dev.10 — Box per istanza e pareti libere
Usare RoundedBox per profili rettangolari con archi esatti, raggio esterno ed interno per singola ricetta/istanza. Non sostituire i guardrail dei fissaggi, passaggi e accoppiamenti con controlli visivi. Nel wizard rendere visibili i fori e i supporti delle viti, distinguendo quote pilota/passanti; ogni segmento deve avere la posizione dell'ingresso in mm dal proprio inizio. Le liste non sono parametri scalari OOP; preservare i progetti storici. Non presentare pareti libere rettilinee come camere organiche curve né prototipi come sicuri per animali. Continuare con camere curve, accessori, rete modulare e roadmap v2.19–v3.0. Consegnare sempre ZIP completo e documentazione aggiornata.

- v2.19-dev.11: usare `NestSettings.path_walls` e `nest_paths` per linee/archi esatti e ingressi multipli. Posizione/larghezza sulla linea mediana; tagli dal piano del pavimento, non sotto. Non mescolare modalità legacy. Proteggere guscio, guide, altre pareti e fissaggi; non duplicare il kernel nel frontend. Conservare liste nelle ricette OOP, indicare limiti, test e non certificare anti-fuga.

## v2.19-dev.12 — Bézier organiche
`SplineWall` usa quattro punti e discretizzazione adattiva condivisa per strip e tagli; non dichiarare superfici spline esatte, tolleranza fisica o GUI verificata. Conservare arc/line e guardrail. Liste path_walls non sono quote scalari. Aggiornare SAL, log e ZIP integrale.

## v2.19-dev.13 — stepped lids and persistent nests
Use LidStack for both box and nest. Preserve legacy modes, keep every box's radii and lid settings independent. Separate panel and open frame roles; require real material at pilot seats, overlap and checked gate clearances. `frame_holes` and `lid_holes` are recipe lists. Do not claim optical transparency, lateral sliding, sealing or animal safety from geometry. Persistent NestMate is a typed translation-only variant, validate nominal offsets on load, one output per axis, no cycles, max 12 linked modules. Recheck changed mating pairs using the existing sampled B-rep routine and participating modules at final pose; do not imply continuous collision or transaction in the DB. Update full archive, manuals, SAL and logs for every delivery.


## v2.19-dev.14 — Nest floor levels
`floor_levels` è lista di ricetta, non scalare OOP; zone rettangolari e rampe esatte, massimo 12, 80 feature complessive. Validare cavità arrotondata, materiale, ingombri porticine, ingressi, fissaggi e luce sotto chiusura prima di aggiungere. Non dichiarare accessibilità biologica, riconoscimento automatico camere, passaggi rialzati, DB o GUI verificati. Consegnare ZIP completo, documentazione e log.

## v2.19-dev.15 — connettori, idratazione e torre
Guide meccaniche laterali rettangolari/a coda di rondine e quattro supporti per impilamento Z con calcolo esplicito della posa e cinque campioni; tunnel sullo stesso lato non combinabile per ora. Cartuccia idratazione removibile. Nuova ricetta `tower_nest` (timeline, API meccanica, classi OOP, Python e wizard sperimentale): ripiani circolari alternati, tubo nominale, coperchio con bocchettone superiore e tappo cieco opzionale. Vedere `docs/MODULAR_CONNECTORS_AND_TOWER.md`. Non confondere impilamento strutturale con comunicazione biologica; nessuna prova anti-fuga. Rete persistente Z, cartucce-porta universali, adattatori torre-box, ventilazione e prove fisiche ancora aperte.

## v2.19-dev.16 — Chiavi modulari removibili
`nest_connector` genera una chiave separata; `nest_connector_plan` valida due ricette femmina X/Y, accostamento in 5 pose e inserimento dal basso in 9 pose per chiave, incluse altre chiavi. Tunnel sullo stesso lato ammesso solo per guide femmina disassate e dopo i controlli reali di riserva/ingombro. Non dichiarare ritenzione assiale o resistenza, montaggio dall’alto, collisioni continue, rete persistente o prova anti-fuga. Ricalcolare il piano dopo modifiche; nessuna modifica automatica del progetto. Conservare i guardrail e il formato storico delle ricette. Consegnare ZIP completo, documentazione e log.

## v2.19-dev.17 — Quick Connect & General Joint Library
Profili di guida condivisi (rettangolare/coda di rondine), comando generico `joint_key` e alias legacy, chiavi estraibili dall’alto con presa e cava cieca per coperchi pieni, maschio/femmina integrati anche nell’ordine inverso. Nuove opzioni wizard e Python. Piano esplicito X/Y, non rete persistente. 47 test aggregati conclusi (10 nuovi), 11 finali dedicati incluso progetto storico; non sommare sessioni. 8 STEP/8 STL dimostrativi, intersezione massima 0 mm³. Limiti: nessun fermo anti-estrazione, cartuccia-porta universale, applicazione automatica delle sedi su facce generiche o accesso superiore con cornice. SQLModel reale e build SvelteKit non verificati. Vedere `GENERAL_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.md` e `NEXT_PHASES_v2.19-dev.17.md`.


## v2.19-dev.17.1 — Retained Universal Joints
Chiavi estraibili dall’alto anche con coperchi incassati a filo e cornici, senza tagliare il pannello intermedio. Fermo opzionale a vite: quattro fori passanti nella presa, due fori coperchio e due piloti per host; ferramenta non modellata. `box_closure` supporta `side_rails` per `panel_frame` e `recess_adjustable` tramite lo stesso generatore usato dai formicai. Profili integrati conservati; piano esplicito solo per formicai, non nuova rete persistente. Wizard sperimentale; liste nella ricetta. Vedere `RETAINED_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.1.md` e `NEXT_PHASES_v2.19-dev.17.1.md`. Cartucce-porta e tappi universali, blocco senza attrezzi, sedi su facce arbitrarie e case ECAD ancora aperti.

- dev.17.2: usare `DoorCartridgeSettings` e kernel condiviso per la cartuccia. Interfaccia nominale invariata fra varianti cieca/passante; distinguere il blocco traslazionale del perno dalla ritenzione verticale. Non affermare tenuta, anti-fuga, montaggio su host automatico o blocco delle chiavi strutturali senza verifiche.

- dev.17.3: riutilizzare `CartridgeParameters`, `FaceCartridgeFeature` e `cartridge_mount.py` per il montaggio; mantenere parti dipendenti e verificare sul prefisso timeline. Non applicare direttamente a istanze o ECAD gestiti. Nessun perno imperdibile, fermo rapido strutturale o prova fisica ancora disponibile.

- dev.17.4: mantenere `pin_lock=free` per retrocompatibilità. Per baionetta usare `pin_motion` anche nel montaggio, verificare sia rotazione/estrazione sia arresto positivo. Non dichiarare imperdibilità, stampabilità, resistenza o tenuta senza prove.

## dev.17.4 — revisione di completamento
Usare BayonetProfile condiviso; `pin_lock=bayonet_guarded` impedisce la rotazione diretta solo alla quota bloccata, non garantisce il ritorno senza molla. `pin_captive` richiede due mezzi ponti fissati con ferramenta e i ruoli dipendenti aggiuntivi. `side_cartridges` è una lista di ricetta, una per lato, solo posa assembly; riassociare gli ID di host e feature in servizi meccanici/OOP e non trasformare direttamente `face_part`. Mantenere `retainer_mode=screw` storico; baionetta strutturale opzionale con quattro perni separati, piano esplicito X/Y. Vedere `docs/QUICK_LOCK_COMPLETION.md`; nessuna certificazione fisica o integrazione ECAD automatica. Prossimo incremento dev.18.

### dev.18 — attacchi passanti XYZ
Usare VerticalPort/TubeAdapterSettings e cad/xyz_ports.py. Non confondere upper/lower Z con top/bottom Y. Conservare default legacy, ruoli stabili e lista ricetta; controllare materiale continuo, luce locale e interferenze B-rep; non promuovere un raccordo a fissaggio strutturale. Il piano esplicito non crea dipendenze persistenti, non rimuove tappo o modifica progetto. Non dichiarare verificato il montaggio continuo o uso con animali. Conservare la documentazione e i log, distinguendo SQLModel reale dai test con shim.

- Prototype geometry: preserve canonical netlist and legacy manual mappings; mounts are atomic derived pin placements; separate geometry.valid from continuity.complete, explicit nominal geometry and physical limitations. Do not silently interpret SMD pads as THT. Keep DRC rules in backend.

- Mesh segmentation: preserve original GLB bytes, UV/material/image buffers and lineage; partition indexed triangles, do not claim semantic segmentation or watertightness. Fit/check referenced vertices, not all shared accessor vertices. Remote calls require explicit approval through MCP CLI.

- Planar mesh editing: preserve parent, scale and transforms; plane in mesh-local units, interpolate UVs without merging seam attributes, keep cap material separate; reject ambiguous/nonplanar or invalid topology, preserve holes, verify volume balance. Edge-manifold is not a self-intersection, thickness or physical printability test.


### v2.21-dev.3 — rigid rigging
`forma.services.mesh_rigging`: `suggest_rig`, `pose_rig`, `inspect_rig`; ricetta hash-bound, pivot in coordinate scena GLB, gerarchia rigida, materiali/UV invariati. Vedi `docs/MESH_RIGGING.md`. Non confondere skinning remoto, cinematica locale e giunto CAD fisico.


### Physical Joint Designer (v2.21-dev.4)
`forma.cad.physical_joints` genera kit CAD esatti indipendenti. `forma.services.physical_joints` associa frame/pivot in mm al rig immutabile e genera report, preview GLB non distruttiva e ZIP; route organic dedicate. Non confondere posizionamento, collisione campionata e ancoraggio effettivo alla mesh; non certificare stampa, carichi o tenuta. Vedi `docs/PHYSICAL_JOINT_DESIGNER.md`.

## v2.21-dev.5
Guscio organico locale `mesh_shell.shell_glb` conserva GLB esterno e genera cavità voxel conservativa; non certifica spessori. Griglia CAD `face_grid` su faccia piana B-rep con parametri pattern, pitch, web, border, depth, angle; passa per MechanicalService e timeline, preview e approvazione, `cad.face_grid` e update/remove. Vedi docs/ORGANIC_SHELL_DESIGNER.md; griglia conformale e reticoli volumetrici residui.

- Griglie avanzate: condividere `cad/grid_patterns.py`; il CAD usa B-rep e la mesh una proiezione voxel su prima parete con cavità. Non attribuire al derivato texture/UV dell’originale né dichiarare spessore geodetico, resistenza o tenuta. Ricette archiviate con SHA e parametri; mai sovrascrivere l’originale.


## v2.21-dev.7 — Fluidic & Channel Designer
Reti ad albero in millimetri, tubi CAD, distributori con porte, canali organici sigillati con UV invariate e controllo conservativo dei vani. `services/fluidic.py`, route `/organic/fluidic-kit` e `/organic/channel`, pannello OrganicFluidPanel. Vedi docs/FLUIDIC_CHANNEL_DESIGNER.md, SAL e roadmap dev.7. Non certifica pressione, tenuta, portata, raggio di piega o montabilità.

- Fluidica avanzata: distinguere sweep CAD con archi tangenti/riduttori e ricostruzione voxel di condotti passanti. Proteggere vuoti chiusi e volumi dichiarati, verificare bocche e roundtrip STEP/STL. Non dichiarare UV conservate sul derivato voxel né tenuta o pressione certificate.

- Organic Enclosure: non fidarsi dei report ECAD client; ricalcolare e vincolare approvazione a sorgente, scala, progetto, ricetta e parametri. Rifiutare ingombri non modellati e sovrapposizioni conservative CAD. Tenere separati i riferimenti e i pezzi stampabili; non dichiarare l’ancoraggio o la tenuta verificati. Non aprire camere preesistenti automaticamente.

- Mechanical Mounting Designer: mantenere separata cartuccia B-rep e guscio GLB; appoggi integrali mediante cavità con materiale trattenuto, non fusione mesh. Ricalcolare ECAD da ricetta e controllare interferenze con solidi/riserva teste, mai fidarsi del solo report client. Fingerprint prima di apply/export, roundtrip STEP/STL obbligatorio. Non dichiarare ritenzione, montaggio, filettatura o tenuta certificati.

- Dev.8.2: verificare entrambe le metà delle sedi, margini e snapshot; distinguere perni liberi e magneti nominali da fissaggi reali. Non stampare i magneti di riferimento. Le clip sporgono e non sono automaticamente integrate nel vano.

- Organic Hinge Attachment: lavorazione locale su fianco +X, fori poligonali ciechi e adattatori CAD. Proteggere cavità, verificare cap/topologia/volume, preservare UV sulle superfici non lavorate; rimuovere ponte di chiusura prima di aprire. Non dichiarare ritenzione o collisioni continue certificate.

- Organic Seal & Insert: conservare UV esterne, verificare inviluppi, winding e bilancio volume. Non dichiarare una guarnizione qualificata o tenuta verificata; i canali sigillati non hanno porte effettive. Inserto indipendente, non ancorato.

- Organic Ports: distinguere due bocche geometriche da raccordi trattenuti e tenuta. Non dichiarare combinazione cerniera o apertura associativa del canale sigillato. Proteggere vano/gola, misurare volume asportato, verificare file esportati.

- Organic Fastening: distinguere predisposizione geometrica delle viti, perni e magneti da ritenzione effettiva. Non dichiarare certificazioni di pressione o tenuta. Proteggere gola, lume e vano ECAD; riferimenti hardware separati, non stampabili come ferramenta qualificata.

- Insert & Access: non confondere un bordo aperto con un nuovo taglio. Verificare appoggio, margini, teste e fondi ciechi; conservare originale e UV non lavorate. I file REFERENCE non sono stampabili; ricalcolare dopo ogni modifica.

- Assemblaggio combinato: eseguire le lavorazioni sulla stessa mesh; proteggere la gola e il lume dopo la foratura, tenere proxy e riferimenti separati dai pezzi stampabili. Non dichiarare verificata la cinematica elastomero, tenuta o ritenzione fisica.

- Reticoli TPMS: preservare primitive sorgente e margine da tutte le superfici, distinguere soglia normalizzata e densità misurata. Non dichiarare vuoti sigillati drenabili o stampabili senza prove.

- Lattice Manufacturing: target frazione rimossa del volume totale; non confondere con riempimento slicer. Drenaggi espliciti su sorgente, proteggere vecchi vuoti e keepout, rifiutare sacche nuove non connesse salvo opt-in. Non dichiarare texture attive, spessore continuo, drenaggio o stampabilità verificati sul derivato voxel. 3MF solo mesh, roundtrip obbligatorio.

- Manufacturing Analysis: non confondere screening voxel con spessore continuo, supporti reali o FEA. Il drenaggio automatico passa dagli stessi controlli manuali; mantenere protezioni e rifiuto predefinito dei vuoti residui. Reportare texture perse nel derivato ricostruito, fase raster e limiti di ricerca.

- Manufacturing Optimization: preservare le ricette precedenti; target finale distinto dal sigillato. Non sommare boost sovrapposti, non scambiare rinforzi con keepout, non dichiarare accessibilità continua dalla sonda voxel. Handoff slicer neutro, nessun G-code o certificazione di stampa.

- Unified Designer: proposte tipizzate e allowlist, niente codice o URL arbitrari. Contesto ispezionabile, consenso e hash del testo prima del provider, nessuna chiamata implicita. Ricalcolare il risultato prima di eseguire; rifiutare contesto/review obsoleti e blockers. Separare preview non persistente, applicazione e archivio con parent. Non chiamare hash una firma, non dichiarare collaudo provider/GUI/DB o certificazioni non eseguiti.

- Unified Workflow: validare DAG topologico, tipi output/input, fingerprint progetto e asset. Non eseguire codice libero, non chiamare provider durante review/export; esigere consenso per trasferimento e revisione ogni nodo. Gli ID virtuali non sono asset pubblicati; non dichiarare transazioni DB o import automatico. Gli hash sono controlli di coerenza, non autenticazione.

- Evidenze multimodali: non inviare PDF originali o pagine non selezionate; ispezionare testo, PNG e destinazione prima del consenso. Tripo grant/upload/generazione separati. Non dichiarare collaudi live o quote ricavate da immagini.

- Persistent Workflow: non fidarsi di token salvati senza ricalcolo, vincolare revisione e progetto, distinguere manifest evidenze da firma, non archiviare allegati/credenziali nel manifest. Pubblicare solo derivati diretti esplicitamente approvati; mantenere parent e hash, non dichiarare import atomico multi-store o cache persistente.

- Ispettore workflow: rigenerare il contratto statico dal backend se cambia, verificare parità; non inventare valori obbligatori o identificativi. Le segnalazioni frontend non sostituiscono validazione e approvazione backend. Il pick radice è in unità mesh, non mm globali; evitare di applicare coordinate a sorgenti diverse.

- Inizia qui: privilegiare attività comprensibili, unità esplicite, nessuna scala o specifica elettrica inventata, risultati distinti da certificazioni, protezione delle bozze e accesso agli strumenti completi. Verificare usabilità con prove osservate, non dedurla dai soli test unitari.

- Percorsi guidati: distinguere misure del corpo da ingombro della chiusura e vano utile, non promettere tenuta o resistenza. Per collegamenti, selezione manuale contatti, verifica del candidato, consenso e CAS; nessun collegamento automatico o garanzia elettrica. Conservare strumenti completi e checklist principianti.

- Elettronica guidata: conservare definizioni e identità delle reti, non assegnare pin o alimentazioni automaticamente. Ogni modifica richiede controllo, consenso e confronto del progetto; instradare i casi spaziali e dipendenze fisiche agli editor completi.

- Integrazione guidata: non inventare dimensioni del circuito; usare layout condiviso e mantenere elettronica di riferimento separata dalla stampa. Per selezioni su derivati conservare hash/scala nel piano, rifiutare sorgenti obsolete, mai trasferire coordinate su geometria cambiata automaticamente. La selezione guidata non dimostra usabilità o certificazione.

- Aperture dev.8: conservare comportamento e byte legacy delle griglie con input identici. Apertura voxel singola, verificare centro, intera regione, vano, parete opposta e hash/scala per selezione guidata. Non dichiarare lavorazione CAD esatta, tenuta o collaudo browser. Porte e modalità avanzate non obbligatorie per principianti.

- Accessi CAD guidati: quote esplicite, distinguere porte nominali da fori aggiuntivi verificati; non dichiarare collaudi fisici. Conservare la modalità semplice predefinita e la rigenerazione legacy.

- Bozze guidate: salvare quote incomplete senza inventare valori; separare progetto e attività; non ripristinare geometrie o approvazioni. Non chiamare localStorage un backup o un database concorrente. Ripetere verifica backend alla ripresa.

- Portable backup: distinguish configuration from full asset backup; no silent omitted corrupt drafts, no overwriting project on restore, explicit target and consent, fresh ID/revision, block known external dependencies rather than silently dropping them. Do not equate SHA-256 with authentication or claim cross-store atomicity. Keep beginner-facing explanations simple and disclose incomplete build/browser verification.

- Backup ZIP: keep project-scoped identities and validate every referenced blob before writes; never transfer approval tokens across projects, do not claim a cross-store transaction or full backup if dependencies are excluded. Explicit confirmation and original preservation.

- Dev.13: preservare scelta della porta e default 8765, loopback locale; non sostituire le URL API relative con porte fisse. Backup STEP/PDF solo per riferimenti tipizzati e verificati; non cancellare asset globali condivisi in rollback. Non dichiarare backup integrale o collaudo browser se non eseguito.

- Recovery dev.14: non eliminare mai `_restore.lock` durante operazioni; eseguire `--recover-restores` solo con tutti i server arrestati e backup della directory dati. Non sostituire/ricreare DB durante il recupero; conservare i riferimenti condivisi e gli esiti ambigui. Test crash prima/dopo commit in `backend/tests/test_restore_journal.py`.


## v2.23-dev.15 — backup spaziale
ZIP v3 conserva piani spaziali coerenti e snapshot con ID nuovo; blocca sorgenti obsolete e riferimenti non migrabili. Porta configurabile mantenuta. Vedere docs/SPATIAL_BUNDLE.md, SAL e verifiche dev.15; ibridi, build/browser e SQLModel reale ancora aperti.
