# Forma Maker Studio

**Recupero backup interrotto (server fermo):** `avvia-windows.bat --recover-restores` o `bash avvia.sh --recover-restores`. [Guida recupero](docs/RESTORE_RECOVERY.md) · [SAL dev.16](docs/SAL_v2.23-dev.16.md) · [Verifiche dev.16](docs/VERIFICATION_v2.23-dev.16.md) · [Roadmap dev.16](docs/NEXT_PHASES_v2.23-dev.16.md).

**Novità — scenari a tema, distinta con disegni, pezzi divisi per la stampante:** menù **Scenari** con 55 pezzi regolabili in 9 temi, scenari pronti attorno alla pista e posa con il mouse ([scenari](docs/SCENERY_KIT.md)); nei terrari ogni riga della distinta apre il disegno quotato con i giunti, anche dalla scena ([terrari](docs/TERRARIUM_KIT.md)); le parti più grandi della stampante si dividono da sole con spine o chiavi a farfalla. Quando una pista incontra una collina o una roccia, il terreno si adatta ai binari (gallerie, trincee, terrapieni) o i binari al terreno, a scelta. I menù sono: Progetto, Piste, Scenari, Castelli, Terrari e formicai, Robot, Elettronica, Pezzi e scatole, Tripo 3D, Modifica, Vista; «Cerca» (Ctrl+K) trova ogni comando.

**Novità — terrari componibili:** menù **Terrari e formicai** con percorso guidato e anteprima immediata: cassettiera, vani con finestre fisse, ad anta o scorrevoli, piani interni, vano elettronica, coperchio e gambe da impilare o affiancare; telaio in legno, alluminio o stampa 3D con giunti e misure regolabili; neon, sensori ed elettronica; i tuoi pezzi e modelli 3D si appoggiano a contatto con un clic ([terrari](docs/TERRARIUM_KIT.md)).

**Novità — kit stampabili di piste e castelli:** montagne russe, trenini, piste per auto, scivoli d'acqua e percorsi acquatici coperti, con sostegni fino a terra, regolazione delle altezze, veicoli e simulatore di marcia ([sistema piste](docs/TRACK_SYSTEM.md)); castelli con mattoni di pietra, strutture rapide, interni, servizi (luci, cavi, acqua), fossato, stili modificabili e divisione per il piano di stampa ([kit castelli](docs/CASTLE_KIT.md)); tolleranze dei connettori regolabili con provino ([tolleranze](docs/FITS.md)). Percorsi guidati nei menù **Piste** e **Castelli**. Per contenere la RAM: `FORMA_CAD_WORKERS=2 bash avvia.sh` (0 = un solo processo).

**Novità dev.16 — da foto a modello 3D con Tripo:** [guida passo passo](docs/TRIPO_GUI.md). Richiede i moduli mimir (`MIMIR_PATH`, default `../../mimir`), installati dal launcher.

**Avvio su porta personalizzata:** Windows `avvia-windows.bat --port 8081`; Linux/macOS `bash avvia.sh --port 8081`. Default 8765, `--ask` scelta interattiva, `--no-install` per ambiente già preparato, `--check` diagnostica. [Guida avvio e backup](docs/LAUNCH_AND_DEPENDENCIES.md) · [SAL dev.13](docs/SAL_v2.23-dev.13.md) · [Verifiche](docs/VERIFICATION_v2.23-dev.13.md) · [Roadmap](docs/NEXT_PHASES_v2.23-dev.13.md).

- [Manuale backup GLB/workflow](docs/PROJECT_BUNDLE.md) · [SAL dev.12](docs/SAL_v2.23-dev.12.md) · [Verifiche](docs/VERIFICATION_v2.23-dev.12.md) · [Roadmap](docs/NEXT_PHASES_v2.23-dev.12.md)

- [Manuale progetti e backup](docs/PORTABLE_BACKUP.md) · [SAL dev.11](docs/SAL_v2.23-dev.11.md) · [Verifiche](docs/VERIFICATION_v2.23-dev.11.md) · [Roadmap](docs/NEXT_PHASES_v2.23-dev.11.md)

Controllo prerequisiti (sola lettura): `python scripts/check-local.py`.

- [Manuale ripresa lavori](docs/GUIDED_DRAFTS.md) · [SAL dev.10](docs/SAL_v2.23-dev.10.md) · [Verifiche](docs/VERIFICATION_v2.23-dev.10.md) · [Roadmap](docs/NEXT_PHASES_v2.23-dev.10.md)

- [Manuale accessi CAD](docs/GUIDED_CASE_ACCESS.md) · [SAL dev.9](docs/SAL_v2.23-dev.9.md) · [Verifiche](docs/VERIFICATION_v2.23-dev.9.md) · [Roadmap](docs/NEXT_PHASES_v2.23-dev.9.md)

**Versione di sviluppo:** v2.23.0-dev.14 (Ripristino con registro persistente — GUI sperimentale).

- [Manuale aperture guidate](docs/GUIDED_OPENINGS.md)
- [SAL dev.8](docs/SAL_v2.23-dev.8.md)
- [Verifiche dev.8](docs/VERIFICATION_v2.23-dev.8.md)
- [Roadmap dev.8](docs/NEXT_PHASES_v2.23-dev.8.md)

- [Manuale integrazione guidata](docs/GUIDED_INTEGRATION.md)
- [SAL dev.7](docs/SAL_v2.23-dev.7.md)
- [Verifiche dev.7](docs/VERIFICATION_v2.23-dev.7.md)
- [Roadmap dev.7](docs/NEXT_PHASES_v2.23-dev.7.md)

- [Manuale elettronica guidata](docs/GUIDED_ELECTRONICS.md)
- [SAL dev.6](docs/SAL_v2.23-dev.6.md)
- [Verifiche dev.6](docs/VERIFICATION_v2.23-dev.6.md)
- [Roadmap dev.6](docs/NEXT_PHASES_v2.23-dev.6.md)

- [Manuale contenitori e collegamenti guidati](docs/GUIDED_BOX_AND_WIRING.md)
- [SAL dev.5](docs/SAL_v2.23-dev.5.md)
- [Verifiche dev.5](docs/VERIFICATION_v2.23-dev.5.md)
- [Roadmap dev.5](docs/NEXT_PHASES_v2.23-dev.5.md)

- [Guida iniziale per principianti](docs/QUICK_START.md)
- [SAL dev.4](docs/SAL_v2.23-dev.4.md)
- [Verifiche dev.4](docs/VERIFICATION_v2.23-dev.4.md)
- [Roadmap dev.4](docs/NEXT_PHASES_v2.23-dev.4.md)
- [Checklist usabilità da eseguire](docs/USABILITY_ACCEPTANCE.md)

- [Manuale modalità guidata](docs/GUIDED_WORKFLOW.md)
- [SAL dev.3](docs/SAL_v2.23-dev.3.md)
- [Verifiche dev.3](docs/VERIFICATION_v2.23-dev.3.md)
- [Roadmap dev.3](docs/NEXT_PHASES_v2.23-dev.3.md)

- [Manuale ispettore parametrico](docs/WORKFLOW_PARAMETER_INSPECTOR.md)
- [SAL dev.2](docs/SAL_v2.23-dev.2.md)
- [Verifiche dev.2](docs/VERIFICATION_v2.23-dev.2.md)
- [Roadmap dev.2](docs/NEXT_PHASES_v2.23-dev.2.md)

- [Manuale editor visuale DAG](docs/WORKFLOW_GRAPH_EDITOR.md)
- [SAL v2.23-dev.1](docs/SAL_v2.23-dev.1.md)
- [Verifiche v2.23-dev.1](docs/VERIFICATION_v2.23-dev.1.md)
- [Roadmap v2.23-dev.1](docs/NEXT_PHASES_v2.23-dev.1.md)

- [Manuale Unified Persistent Workflow](docs/UNIFIED_PERSISTENT_WORKFLOW.md)
- [SAL v2.22-dev.4](docs/SAL_v2.22-dev.4.md)
- [Verifiche v2.22-dev.4](docs/VERIFICATION_v2.22-dev.4.md)
- [Roadmap v2.22-dev.4](docs/NEXT_PHASES_v2.22-dev.4.md)

- [Manuale Unified AI Workflow](docs/UNIFIED_AI_WORKFLOW.md)
- [Manuale Multimodal Evidence](docs/UNIFIED_MULTIMODAL_EVIDENCE.md)
- [SAL v2.22-dev.3](docs/SAL_v2.22-dev.3.md)
- [Verifiche v2.22-dev.3](docs/VERIFICATION_v2.22-dev.3.md)
- [Roadmap v2.22-dev.3](docs/NEXT_PHASES_v2.22-dev.3.md)
- [SAL v2.22-dev.2](docs/SAL_v2.22-dev.2.md)
- [Verifiche v2.22-dev.2](docs/VERIFICATION_v2.22-dev.2.md)
- [Roadmap v2.22-dev.2](docs/NEXT_PHASES_v2.22-dev.2.md)

- [Manuale Unified AI Designer](docs/UNIFIED_AI_DESIGNER.md)
- [SAL v2.22-dev.1](docs/SAL_v2.22-dev.1.md)
- [Verifiche v2.22-dev.1](docs/VERIFICATION_v2.22-dev.1.md)
- [Roadmap v2.22-dev.1](docs/NEXT_PHASES_v2.22-dev.1.md)

- [Manuale Manufacturing Optimization](docs/MANUFACTURING_OPTIMIZATION.md)
- [SAL v2.21-dev.9.3](docs/SAL_v2.21-dev.9.3.md)
- [Verifiche v2.21-dev.9.3](docs/VERIFICATION_v2.21-dev.9.3.md)
- [Roadmap v2.21-dev.9.3](docs/NEXT_PHASES_v2.21-dev.9.3.md)

- [Manuale Manufacturing Analysis](docs/MANUFACTURING_ANALYSIS.md)
- [SAL v2.21-dev.9.2](docs/SAL_v2.21-dev.9.2.md)
- [Verifiche v2.21-dev.9.2](docs/VERIFICATION_v2.21-dev.9.2.md)
- [Roadmap v2.21-dev.9.2](docs/NEXT_PHASES_v2.21-dev.9.2.md)

- [Manuale Lattice Manufacturing](docs/LATTICE_MANUFACTURING.md)
- [SAL v2.21-dev.9.1](docs/SAL_v2.21-dev.9.1.md)
- [Verifiche v2.21-dev.9.1](docs/VERIFICATION_v2.21-dev.9.1.md)
- [Roadmap v2.21-dev.9.1](docs/NEXT_PHASES_v2.21-dev.9.1.md)

- [Manuale reticoli TPMS](docs/TPMS_LATTICE_DESIGNER.md)
- [SAL v2.21-dev.9](docs/SAL_v2.21-dev.9.md)
- [Verifiche v2.21-dev.9](docs/VERIFICATION_v2.21-dev.9.md)
- [Roadmap v2.21-dev.9](docs/NEXT_PHASES_v2.21-dev.9.md)

- [Manuale Organic Combined Assembly](docs/ORGANIC_COMBINED_ASSEMBLY.md)
- [SAL v2.21-dev.8.8](docs/SAL_v2.21-dev.8.8.md)
- [Verifiche v2.21-dev.8.8](docs/VERIFICATION_v2.21-dev.8.8.md)
- [Roadmap v2.21-dev.8.8](docs/NEXT_PHASES_v2.21-dev.8.8.md)

- [Manuale Organic Insert & Access](docs/ORGANIC_INSERT_ACCESS_DESIGNER.md)
- [SAL v2.21-dev.8.7](docs/SAL_v2.21-dev.8.7.md)
- [Verifiche v2.21-dev.8.7](docs/VERIFICATION_v2.21-dev.8.7.md)
- [Roadmap v2.21-dev.8.7](docs/NEXT_PHASES_v2.21-dev.8.7.md)

- [Manuale Organic Fastening](docs/ORGANIC_FASTENING_DESIGNER.md)
- [SAL v2.21-dev.8.6](docs/SAL_v2.21-dev.8.6.md)
- [Verifiche v2.21-dev.8.6](docs/VERIFICATION_v2.21-dev.8.6.md)
- [Roadmap v2.21-dev.8.6](docs/NEXT_PHASES_v2.21-dev.8.6.md)

- [Manuale Organic Ports](docs/ORGANIC_PORTS_DESIGNER.md)
- [SAL v2.21-dev.8.5](docs/SAL_v2.21-dev.8.5.md)
- [Verifiche v2.21-dev.8.5](docs/VERIFICATION_v2.21-dev.8.5.md)
- [Roadmap v2.21-dev.8.5](docs/NEXT_PHASES_v2.21-dev.8.5.md)

- [Manuale Organic Seal & Insert](docs/ORGANIC_SEAL_INSERT_DESIGNER.md)
- [SAL v2.21-dev.8.4](docs/SAL_v2.21-dev.8.4.md)
- [Verifiche v2.21-dev.8.4](docs/VERIFICATION_v2.21-dev.8.4.md)
- [Roadmap v2.21-dev.8.4](docs/NEXT_PHASES_v2.21-dev.8.4.md)

- [Manuale Organic Joint Attachment](docs/ORGANIC_HINGE_ATTACHMENT.md)
- [SAL v2.21-dev.8.3](docs/SAL_v2.21-dev.8.3.md)
- [Verifiche v2.21-dev.8.3](docs/VERIFICATION_v2.21-dev.8.3.md)
- [Roadmap v2.21-dev.8.3](docs/NEXT_PHASES_v2.21-dev.8.3.md)

- [Manuale Organic Closure & Panel Retention](docs/ORGANIC_CLOSURE_DESIGNER.md)
- [SAL v2.21-dev.8.2](docs/SAL_v2.21-dev.8.2.md)
- [Verifiche v2.21-dev.8.2](docs/VERIFICATION_v2.21-dev.8.2.md)
- [Roadmap v2.21-dev.8.2](docs/NEXT_PHASES_v2.21-dev.8.2.md)

- [Manuale Mechanical Mounting Designer](docs/MECHANICAL_MOUNTING_DESIGNER.md)
- [SAL v2.21-dev.8.1](docs/SAL_v2.21-dev.8.1.md)
- [Verifiche v2.21-dev.8.1](docs/VERIFICATION_v2.21-dev.8.1.md)
- [Roadmap v2.21-dev.8.1](docs/NEXT_PHASES_v2.21-dev.8.1.md)

- [Manuale Organic Enclosure](docs/ORGANIC_ENCLOSURE_DESIGNER.md)
- [SAL v2.21-dev.8](docs/SAL_v2.21-dev.8.md)
- [Verifiche v2.21-dev.8](docs/VERIFICATION_v2.21-dev.8.md)
- [Roadmap v2.21-dev.8](docs/NEXT_PHASES_v2.21-dev.8.md)

- [Manuale fluidica avanzata](docs/ADVANCED_FLUIDIC_DESIGNER.md)
- [SAL v2.21-dev.7.1](docs/SAL_v2.21-dev.7.1.md)
- [Verifiche v2.21-dev.7.1](docs/VERIFICATION_v2.21-dev.7.1.md)
- [Roadmap v2.21-dev.7.1](docs/NEXT_PHASES_v2.21-dev.7.1.md)

- [Manuale tubazioni e canali](docs/FLUIDIC_CHANNEL_DESIGNER.md)
- [SAL v2.21-dev.7](docs/SAL_v2.21-dev.7.md)
- [Verifiche v2.21-dev.7](docs/VERIFICATION_v2.21-dev.7.md)
- [Roadmap v2.21-dev.7](docs/NEXT_PHASES_v2.21-dev.7.md)

- [Manuale camere interne](docs/INTERNAL_CAVITY_DESIGNER.md)
- [SAL v2.21-dev.6](docs/SAL_v2.21-dev.6.md)
- [Verifiche v2.21-dev.6](docs/VERIFICATION_v2.21-dev.6.md)
- [Roadmap v2.21-dev.6](docs/NEXT_PHASES_v2.21-dev.6.md)

- [Manuale griglie avanzate CAD e organiche](docs/ADVANCED_SURFACE_GRID.md)
- [SAL v2.21-dev.5.1](docs/SAL_v2.21-dev.5.1.md)
- [Verifiche v2.21-dev.5.1](docs/VERIFICATION_v2.21-dev.5.1.md)
- [Roadmap v2.21-dev.5.1](docs/NEXT_PHASES_v2.21-dev.5.1.md)

- [Manuale guscio organico e griglia parametrica](docs/ORGANIC_SHELL_DESIGNER.md)
- [SAL v2.21-dev.5](docs/SAL_v2.21-dev.5.md)
- [Verifiche v2.21-dev.5](docs/VERIFICATION_v2.21-dev.5.md)
- [Roadmap v2.21-dev.5](docs/NEXT_PHASES_v2.21-dev.5.md)
- [Manuale giunti fisici](docs/PHYSICAL_JOINT_DESIGNER.md)
- [SAL v2.21-dev.4](docs/SAL_v2.21-dev.4.md)
- [Verifiche v2.21-dev.4](docs/VERIFICATION_v2.21-dev.4.md)
- [Roadmap v2.21-dev.4](docs/NEXT_PHASES_v2.21-dev.4.md)
- [Manuale scheletro e cinematica rigida](docs/MESH_RIGGING.md)
- [SAL v2.21-dev.3](docs/SAL_v2.21-dev.3.md)
- [Verifiche v2.21-dev.3](docs/VERIFICATION_v2.21-dev.3.md)
- [Roadmap v2.21-dev.3](docs/NEXT_PHASES_v2.21-dev.3.md)
- [Manuale taglio e riparazione planare](docs/MESH_PLANAR_EDITING.md)
- [SAL v2.21-dev.2.1](docs/SAL_v2.21-dev.2.1.md)
- [Verifiche v2.21-dev.2.1](docs/VERIFICATION_v2.21-dev.2.1.md)
- [Roadmap v2.21-dev.2.1](docs/NEXT_PHASES_v2.21-dev.2.1.md)
- [Manuale segmentazione locale/remota e texture](docs/MESH_SEGMENTATION_TEXTURES.md)
- [SAL v2.21-dev.2](docs/SAL_v2.21-dev.2.md)
- [Verifiche v2.21-dev.2](docs/VERIFICATION_v2.21-dev.2.md)
- [Roadmap v2.21-dev.2](docs/NEXT_PHASES_v2.21-dev.2.md)
- [Manuale Tripo MCP e archivio organico](docs/TRIPO_ORGANIC_INTEGRATION.md)
- [SAL v2.21-dev.1](docs/SAL_v2.21-dev.1.md)
- [Verifiche v2.21-dev.1](docs/VERIFICATION_v2.21-dev.1.md)
- [Roadmap v2.21-dev.1](docs/NEXT_PHASES_v2.21-dev.1.md)
- [Manuale RLC e SPICE](docs/SPICE_RLC.md)
- [Tripo Studio MCP](docs/TRIPO_STUDIO_MCP.md)
- [SAL dev.4.2](docs/SAL_v2.20-dev.4.2.md)
- [Verifiche dev.4.2](docs/VERIFICATION_v2.20-dev.4.2.md)
- [Roadmap dev.4.2](docs/NEXT_PHASES_v2.20-dev.4.2.md)
- [Manuale Manufacturing & DC](docs/MANUFACTURING_DC.md)
- [SAL dev.4.1](docs/SAL_v2.20-dev.4.1.md)
- [Verifiche dev.4.1](docs/VERIFICATION_v2.20-dev.4.1.md)
- [Roadmap dev.4.1](docs/NEXT_PHASES_v2.20-dev.4.1.md)
- [Manuale cablaggi spaziali e case](docs/HYBRID_SPATIAL_WIRING.md)
- [Requisiti Tripo3D e Organic Functional CAD](docs/ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md)
- [SAL dev.3.3](docs/SAL_v2.20-dev.3.3.md)
- [Verifiche dev.3.3](docs/VERIFICATION_v2.20-dev.3.3.md)
- [Roadmap aggiornata](docs/NEXT_PHASES_v2.20-dev.3.3.md)
- [Manuale tagli e approvazione integrati](docs/ROUTING_APPROVAL.md)
- [SAL v2.20-dev.3.2](docs/SAL_v2.20-dev.3.2.md)
- [Verifiche v2.20-dev.3.2](docs/VERIFICATION_v2.20-dev.3.2.md)
- [Prossime fasi](docs/NEXT_PHASES_v2.20-dev.3.2.md)
- [Manuale Routing & Hybrid Electronics](docs/HYBRID_ELECTRONICS_ROUTING.md)
- [SAL v2.20-dev.3](docs/SAL_v2.20-dev.3.md)
- [Verifiche v2.20-dev.3](docs/VERIFICATION_v2.20-dev.3.md)
- [Prossime fasi v2.20](docs/NEXT_PHASES_v2.20-dev.3.md)
- [Manuale Physical Electronics Designer](docs/PHYSICAL_ELECTRONICS_DESIGNER.md)
- [SAL v2.20-dev.2](docs/SAL_v2.20-dev.2.md)
- [Verifiche v2.20-dev.2](docs/VERIFICATION_v2.20-dev.2.md)
- [Prossime fasi](docs/NEXT_PHASES_v2.20-dev.2.md)
- [Manuale ERC e prototipazione multi-basetta](docs/PROTOTYPING_ERC.md)
- [SAL v2.20-dev.1](docs/SAL_v2.20-dev.1.md)
- [Verifiche v2.20-dev.1](docs/VERIFICATION_v2.20-dev.1.md)
- [Prossime fasi v2.20](docs/NEXT_PHASES_v2.20-dev.1.md)
- [Stato del progetto, roadmap e regole di consegna](docs/PROJECT_STATUS.md)
- [Manuale fissaggi e chiusure universali](docs/UNIVERSAL_FASTENERS_CLOSURES.md)
- [Manuale del completamento Quick Lock](docs/QUICK_LOCK_COMPLETION.md)
- [Manuale rete XYZ persistente](docs/PERSISTENT_XYZ_ASSEMBLY.md)
- [Manuale ventilazione, idratazione e sensori](docs/VENTILATION_HYDRATION_SENSORS.md)
- [Manuale arena modulare](docs/MODULAR_OUTWORLD.md)
- [Manuale torre organica 3D](docs/ORGANIC_3D_NEST.md)
- [Manuale Python](docs/PYTHON_SCRIPTING.md)
- [Architettura](ARCHITECTURE.md)
- [Manuale delle chiusure integrate](docs/INTEGRATED_CLOSURES.md)
- [Ultimo rapporto di verifica del codice](docs/VERIFICATION_v2.19-dev.23.1.md)
- [SAL generale aggiornato](docs/SAL_v2.19-dev.23.1.md)
- [Montaggio associativo cartucce su facce](docs/MOUNTED_DOOR_CARTRIDGE.md)
- [Cartuccia-porta universale](docs/UNIVERSAL_DOOR_CARTRIDGE.md)
- [Giunzioni universali con fermo a vite](docs/RETAINED_RAIL_JOINTS.md)
- [Libreria generale delle giunzioni e attacchi rapidi](docs/GENERAL_RAIL_JOINTS.md)
- [Prossime fasi e criteri di accettazione](docs/NEXT_PHASES_v2.19-dev.23.1.md)
- [Manuale chiavi removibili e piano di accoppiamento](docs/REMOVABLE_NEST_CONNECTORS.md)
- [Manuale connettori, idratazione e torre](docs/MODULAR_CONNECTORS_AND_TOWER.md)
- [Manuale pavimenti a livelli differenti](docs/NEST_FLOOR_LEVELS.md)
- [Manuale coperchi incassati, pannello, cornice e rete moduli](docs/RECESSED_LIDS_AND_NEST_NETWORK.md)
- [Manuale pareti organiche](docs/ORGANIC_NEST_WALLS.md)
- [Manuale pareti curve e ingressi multipli](docs/CURVED_NEST_WALLS.md)
- [Manuale angoli, fissaggi e pareti indipendenti](docs/ROUNDED_BOXES_AND_NEST_WALLS.md)
- [Manuale formicaio XY e quattro attacchi](docs/NEST_GRID.md)
- [Manuale labirinto parametrico](docs/NEST_MAZE.md)
- [Manuale formicaio modulare](docs/MODULAR_NEST.md)
- [Manuale scatola con flangia](docs/FLANGED_BOX.md)
- [Manuale transazioni parametriche](docs/PARAMETRIC_TRANSACTIONS.md)
- [Manuale collegamenti CAD/ECAD](docs/ELECTRONIC_PARAMETERS.md)
- [Manuale formule multisorgente](docs/MULTISOURCE_FORMULAS.md)
- [Manuale versionamento classi](docs/CLASS_VERSIONING.md)
- [Manuale collegamenti parametrici](docs/PARAMETER_LINKS.md)

Prototipo locale: la console Python non è isolata. La build completa, SQLModel reale e i test browser restano da verificare.

Local web prototype for integrated electronics and mechanical design for 3D printing. Independent of Floot and no OpenAI API key needed.

## Start
Requires Python 3.11–3.13 (choose a version supported by CadQuery wheels for your OS) and Node.js 20.19+ or 22.12+. First install requires internet access.

**Windows:** run `avvia-windows.bat` from the extracted directory.

**Linux/macOS:** run `sh avvia.sh` from the extracted directory.

Then open http://127.0.0.1:8765. API documentation: http://127.0.0.1:8765/docs.

Manual startup:
```sh
cd backend
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd ../frontend
npm install
npm run build
cd ../backend
python -m uvicorn forma.main:app --host 127.0.0.1 --port 8765
```

Dev frontend (with backend running): `cd frontend && npm run dev`.

## Workbenches
1. Datasheet: upload a PDF, inspect text and dimension/pin candidates by page; create and verify components.
2. Electronics: add instances, position them, connect pins, select PCB/millefori/jumper and run conceptual checks.
3. CAD: generate enclosure from components, draw sketches, create/extrude solids, modify dimensions and cuts, run trusted Python, export selected solids in STL/STEP.
4. Save the project to SQLite (`data/projects.sqlite3`).

## Architecture
FastAPI APIRouter modules -> dependency-injected OOP services -> SQLModel repository and CAD/electronics engines. See `ARCHITECTURE.md` and `AGENTS.md`.

## Tests
From `backend` with dependencies installed: `python -m pytest -q`. Frontend: `npm run check && npm run build`.

## Status and safety
Prototype, not a manufacturing-certified ECAD/MCAD system. Candidate pinouts require verification; Production-grade PCB routing, certified fabrication data, full ERC, true geometric sketch constraints, production-validated fasteners and comprehensive assembly collision detection are not implemented. Python runs with local user permissions, so use only trusted scripts and bind the server to loopback. Do not publish this app on the internet. This release's backend syntax and independent CAD tests were checked; full integration tests and Svelte build require dependencies that were unavailable in the preparation environment.

## v0.3 — Datasheet → LLM → elettronica → 3D

Il workbench **Assistente LLM** accetta fino a 6 PDF con pagine selezionabili. Inserisci l'obiettivo, scegli PCB/millefori/jumper, e genera una proposta JSON. Le pagine possono essere rasterizzate per modelli vision. L'LLM non esegue codice: restituisce solo un modello strutturato. Correggi i dati mancanti, confronta le fonti, valida e visualizza l'assemblaggio, poi applica esplicitamente le reti al progetto. Il CAD esistente rimane invariato. Il workbench Assemblaggio si aggiorna dal progetto elettrico; il workbench CAD permette di generare il contenitore ed esportare solidi.

### LLM agnostico — nessun provider predefinito

Modalità manuale disponibile senza credenziali: esporta `forma-llm-prompt.json`, usa il tuo LLM e importa il JSON di risposta. Per modelli vision allega le pagine originali al tuo LLM. I PDF non vengono inviati automaticamente. Il pacchetto esportato contiene dati dei PDF: trattalo come un documento privato.

Per configurare uno o più provider, copia `llm-profiles.example.json` in `llm-profiles.json`, modifica endpoint e modello, rimuovi i profili non desiderati. Esporta la variabile prima dell'avvio:

```bash
export FORMA_LLM_PROFILES="$(cat llm-profiles.json)"
export FORMA_PROVIDER_KEY="..."  # soltanto se richiesto dal profilo remoto
sh avvia.sh
```

PowerShell:

```powershell
$env:FORMA_LLM_PROFILES = Get-Content llm-profiles.json -Raw
$env:FORMA_PROVIDER_KEY = '...'
.\avvia-windows.bat
```

Scegli il profilo nel frontend. Gli adattatori inclusi supportano il protocollo Chat Completions e, opzionalmente, Ollama. Non tutti i server/modelli supportano immagini o seguono lo schema JSON. Nessun abbonamento ChatGPT è automaticamente collegato al backend; eventuali costi/chiavi dipendono dal provider scelto. Le chiavi restano sul server e non sono incluse nel frontend. Nuovi adattatori implementano `DesignProvider.generate` e si registrano nel composition root (`ProviderRegistry`). Non è necessario modificare i servizi CAD o elettrici.

L'estrazione PDF e il circuito sono proposte da revisionare: i riferimenti pagina non provano che il valore sia corretto, le coordinate mancanti devono essere completate. I componenti 3D sono volumi di ingombro, non modelli STEP del fabbricante; le connessioni sono indicative, senza routing di produzione, DRC completo, ERC completo o verifica di fabbricabilità. Non distribuire su Internet il server locale così com'è: la console Python esegue codice attendibile con i permessi dell'utente locale.

## v0.4 — Realizzazione fisica

Dopo aver importato e revisionato i datasheet (anche tramite LLM esterno), applica la proposta al progetto. Apri **Elettronica** per spostare i componenti o modificare le reti. Apri **Realizzazione**, scegli PCB, millefori o jumper, regola i parametri e premi **Genera layout**. I percorsi risolti sono colorati; quelli non risolti sono tratteggiati in rosso. Esporta la lista connessioni CSV (con lunghezze indicative) o il piano JSON. In **Assemblaggio** visualizza il supporto e i fili in 3D. In **CAD & Stampa**, genera nuovamente il case: ora include il supporto comune e lo spazio necessario al cablaggio. Salva il progetto per mantenere anche le impostazioni del layout.

PCB: dalla v0.9 router ortogonale sperimentale su uno o due strati, ricerca limitata, vias e DRC geometrico di base. Export Gerber/Excellon preliminare solo per footprint e progetti confermati senza errori rilevati. Millefori: controllo griglia e occupazione dei fori, ponticelli isolati inferiori; non modella la saldatura. Jumper: lunghezze stimate da percorsi sopra i moduli; nessun controllo completo delle collisioni o dei connettori. I fili visibili sono riferimenti non stampabili. L'inviluppo del case considera supporto e cablaggi; dalla v0.8 le guide sono integrate nel corpo e il coperchio ha tre modalità di chiusura. I dati dei componenti devono sempre essere verificati.

### Verifiche v0.4
- Test CAD nativi: 2 superati.
- Test servizi layout/design: 8 superati usando temporaneamente `pydantic.BaseModel` per esercitare le DTO non-table, perché SQLModel non era installabile nell'ambiente di preparazione. Questa sostituzione è usata solo nel comando di test locale, non inclusa nel progetto e non dimostra l'integrazione SQLModel.
- Componenti Svelte: compilazione isolata con compilatore Svelte 5.48.0 disponibile localmente. Non equivale a `npm run check` o a una build SvelteKit completa.
- Test FastAPI/SQLModel e build npm completi non verificati per dipendenze mancanti; eseguire i comandi della sezione Tests dopo l'installazione.

## v0.5 — schema elettrico e montaggio

- Apri **Schema elettrico**: clicca due pin dei blocchi per creare una rete o aggiungere un pin a una rete già esistente. Per unire due reti diverse, seleziona la rete e usa il comando esplicito **Unisci reti**. Puoi rinominare, scollegare pin ed eliminare reti. La netlist è il medesimo `Project.nets` usato da layout, assemblaggio e CAD. Dal 31/12/2026 lo schema usa simboli elettrici trascinabili e fili tirati da pin a pin, con la simulazione dal vivo; la vista a blocchi resta come «Elenco pin». Vedi [Schema elettrico](docs/SCHEMATIC_EDITOR.md).
- Apri **Produzione** e premi **Genera report**. Ottieni BOM aggregata per componente effettivamente istanziato, materiali aggiuntivi, elenco collegamenti pianificati/non risolti, lunghezze indicative di taglio e checklist. Esporta CSV, JSON o TXT. Rigenera se il progetto cambia.
- `POST /api/schematic/edit` applica comandi atomici al progetto ricevuto; `POST /api/manufacturing/report` genera un report senza modificare il progetto. Il salvataggio continua a usare il repository esistente.
- Nessun provider LLM viene imposto. Il flusso PDF e i moduli CAD, fisici e di assemblaggio della v0.4 restano disponibili.
- Verifiche v0.5: 19 componenti Svelte compilati singolarmente con Svelte 5.48.0, zero warning/errori; 2 test CAD nativi e 13 test servizi/domain superati (questi ultimi con sostituzione temporanea SQLModel → Pydantic nel solo processo di test). Avvio integrato, ORM reale e build SvelteKit non verificati in questo ambiente. Nessuna certificazione di fabbricabilità; nessun Gerber generato.


## v0.6 — Libreria persistente, KiCad, STEP e assemblaggio

1. Apri **Libreria componenti**, seleziona un componente del progetto (anche creato dall’assistente PDF/LLM) oppure creane uno.
2. Carica un singolo `.kicad_mod` e controlla l’anteprima. Associa i pad per numero: il nome e la funzione elettrica dei pin esistenti sono conservati. I pad non numerati e NPTH non diventano pin. Numerazioni ripetute e pin non corrispondenti bloccano l’associazione automatica. Completa le funzioni elettriche nel workbench Datasheet.
3. Carica `.step` o `.stp`, scegli una rotazione Z, analizza dimensioni e numero di solidi, quindi associa il modello. Il modello viene traslato al centro XY e alla base Z=0. L’ingombro può aumentare: verificare origine, pin e connettori. Non segue riferimenti a file esterni KiCad.
4. Salva nella libreria SQLite e aggiungi/aggiorna la copia nel progetto. La sostituzione in libreria non modifica altri progetti. I file STEP sono memorizzati per hash SHA-256 nel database; salva il database per conservare i modelli, non solo il JSON del progetto. I PDF si caricano nel workbench Assistente LLM oppure Datasheet; non è obbligatorio configurare un provider LLM.
5. In Elettronica inserisci istanze e crea le reti. In Assemblaggio puoi cambiare X, Y, rotazione e visualizzare i modelli reali, i cablaggi e le collisioni. In CAD genera il case e attiva la sovrapposizione dell’assemblaggio elettronico; rigenera il case dopo variazioni del layout. L’elettronica di riferimento è esclusa dall’esportazione per la stampa.

### Limiti v0.6
- Parser KiCad parziale: pad, coordinate, rotazione, dimensioni, forature nominali, layer, contorni supportati; non importa schemi o PCB completi, non interpreta pad custom né offset di foratura e archi completi. I dati dei pad non alimentano ancora un DRC produttivo. Non indovina il pinout o le porte da STEP.
- STEP solidi B-rep con colore uniforme, senza gerarchia e materiali originali, massimo 10 MB per upload. Solo orientamento iniziale Z e centratura automatica: allineamento dettagliato e offset verticali non ancora disponibili. I modelli devono essere verificati prima dell’uso.
- Collisioni componente-componente: confronto di solidi importati con budget limitato, ingombri conservativi negli altri casi. Non valida ancora tutte le interferenze con fili, basetta, involucro, connettori, fissaggi e utensili. Le aperture dipendono dai metadati delle porte confermati; il controllo dei corridoi di accesso è conservativo. Nessuna certificazione di stampabilità o fabbricabilità.
- API e servizi separati; SQLModel non disponibile nell’ambiente di preparazione, quindi i test di persistenza e HTTP richiedono l’installazione locale delle dipendenze. I test di dominio sono stati eseguiti con un shim temporaneo Pydantic solo nel processo di test (non incluso nel codice di produzione). Compilazione individuale Svelte, non build integrata SvelteKit. Nessun provider LLM reale testato.

## v0.7 — Schizzi quotati e timeline CAD

Apri **CAD & Stampa → Timeline → + Corpo parametrico**. Il corpo è salvato in `Project.cad_objects` insieme alla propria timeline, senza duplicare la geometria in un secondo database. Seleziona un corpo dalla lista per modificarlo.

1. Scegli rettangolo, cerchio o poligono. Usa **Disegna** e clicca due punti (rettangolo/cerchio), oppure traccia i vertici e chiudi il poligono. Modifica le coordinate e le quote numeriche. Le dimensioni sono in mm; il cerchio è un profilo B-rep esatto, non una polilinea.
2. Imposta l'altezza di estrusione. Il profilo è sul piano XY locale e viene estruso verso +Z.
3. Aggiungi un foro, una tasca rettangolare, un supporto cilindrico, un raccordo o uno smusso. I fori/tasche possono essere ciechi o passanti. I supporti devono fondersi con il corpo. Le lavorazioni si riferiscono alla sommità globale locale del corpo nella fase corrente; non selezionano una faccia arbitraria. Seleziona gruppi di spigoli per raccordi e smussi.
4. Apri una lavorazione per editarla, sospendila con il comando di visibilità o cambia l'ordine con le frecce. Il kernel rigenera il solido. Una lavorazione impossibile produce un errore esplicito, non un solido apparentemente valido. Correggila o sospendila prima di esportare.
5. In **Oggetti** puoi applicare trasformazioni al corpo, scegliere i solidi da stampare e salvare il progetto. Esporta STL o STEP. Dalla v0.8 il comando **Genera / rigenera case** sostituisce la coppia corpo/coperchio generata dalla v0.8; conserva i corpi manuali. I vecchi case della v0.7 non vengono eliminati automaticamente.

Esempio per la console Python del CAD (API `cad`, non Blender nativo):

```python
cad.clear()
plate = cad.parametric(
    profile={'kind':'rectangle','width':40,'length':24},
    height=3,
    features=[
        {'kind':'fillet','radius':2,'edges':'vertical'},
        {'kind':'hole','x':-14,'y':0,'diameter':3.2},
        {'kind':'hole','x':14,'y':0,'diameter':3.2},
        {'kind':'boss','x':0,'y':0,'diameter':8,'height':5},
        {'kind':'hole','x':0,'y':0,'diameter':2.8,'through':False,'depth':4}
    ], name='Supporto elettronica')
```

La timeline è per corpo, non una timeline globale del progetto. I vincoli di rettangolo e cerchio sono impliciti nella parametrizzazione; non c'è ancora un solver generale di coincidenza/tangenza/parallellismo, né selezione persistente di facce/spigoli, filettature, sketch su facce o vincoli di assieme. Le quote dei supporti e dei fori devono essere verificate in funzione del componente e della stampa. Dalla v0.8 anche il case automatico usa corpi con timeline. L'LLM resta agnostico.

Verifiche v0.7: test delle nuove lavorazioni con CadQuery reale e DTO SQLModel sostituite soltanto nel processo di test con Pydantic; compilazione isolata dei componenti Svelte. La build completa e la persistenza SQLModel reale richiedono le dipendenze del progetto.


## v0.8 — Smart Enclosure Generator

1. Importa e revisiona i datasheet, definisci porte e quote effettive, applica lo schema e posiziona le istanze nel progetto.
2. In **CAD & Stampa**, regola tolleranza, spessore parete, fondo, guide, spazio sopra l'elettronica e coperchio. Scegli chiusura piatta, labbro di centraggio (gioco e altezza) oppure quattro viti (diametro nominale). L'opzione viti allarga il corpo per riservare spazio ai supporti.
3. Se necessario, abilita un passacavo laterale rettangolare aggiuntivo. Le aperture delle porte derivano dalla loro posizione, rotazione, altezza e larghezza; un'apertura che invaderebbe il fondo o supera la fascia della parete è respinta. Verifica fisicamente accessibilità, spine e cavi.
4. Premi **Genera / rigenera case**. Corpo e coperchio sono solidi separati con timeline B-rep e ID stabili. Le guide sono fuse nel fondo. Il coperchio con labbro va capovolto per l'assemblaggio; non è un sistema a scatto. I fori pilota delle colonnine sono indicativi e senza filettatura.
5. Modifica le lavorazioni nel pannello Timeline. Aggiunte/tagli rettangolari o cilindrici XYZ usano un piano di base Z esplicito, non la sommità del corpo. La rigenerazione ricrea quote, trasformazioni, colori e lavorazioni automatiche; mantiene le lavorazioni manuali aggiunte (in coda), i tagli esterni e i corpi indipendenti. Modifiche alle lavorazioni automatiche vengono sovrascritte. Le modifiche manuali incompatibili con la nuova geometria causano un errore, senza sostituire i corpi precedenti.
6. Esporta singolarmente corpo e coperchio in STL o STEP. L'assemblaggio elettronico è una sovrapposizione indipendente e non viene esportato. Se importi un progetto v0.7, elimina manualmente gli eventuali vecchi contenitori duplicati prima di esportare.

Esempio `examples/enclosure-demo/`: due STL, due STEP e JSON del progetto dimostrativo ESP32 + sensore I²C. Quote e pin del catalogo sono indicativi, non convalidati dal produttore. Non è un case pronto per una specifica scheda reale senza misure. Non include sedi per inserti termici, agganci a scatto, raccordi automatici, keepout antenna, collisioni complete con cavi e viti o verifica slicer. Il backend conserva SQLModel; i test dei servizi sono stati eseguiti con DTO Pydantic sostitutivi solo nell'ambiente di test, CadQuery reale, e compilazione isolata Svelte. La build SvelteKit completa e la persistenza SQLModel non sono state validate in questo ambiente.

## v0.9 — PCB Design Studio

1. Importa e associa i footprint `.kicad_mod` nella Libreria. Controlla pin, dimensioni, layer, fori, orientamento e fonte; conferma il componente e aggiorna la copia nel progetto.
2. In Realizzazione seleziona PCB, uno o due strati, larghezza piste, distanza rame e diametro/foro via; genera il layout. Puoi isolare Top e Bottom nella vista 2D. In Assemblaggio le piste sono sulle superfici corrispondenti e le vias sono riferimenti 3D.
3. Correggi tutti gli errori segnalati. L'export Gerber + forature richiede footprint supportati, conferma manuale e tutte le connessioni pianificate. Il backend ricalcola il layout prima di esportare.
4. Apri lo ZIP in un viewer CAM indipendente e confronta i risultati con schema/footprint e regole del fabbricante. Non ordinare sulla sola base del DRC preliminare.

Il pacchetto contiene rame Top/Bottom (se presenti), maschere saldanti nominali (espansione 0,05 mm, via tented), profilo rettangolare, Excellon fori metallizzati, layout JSON e avvertenze. Supporto limitato a pad circolari/rettangolari SMD e through-hole, fori circolari senza offset; non include solder paste, silk, NPTH, asole, impedenza, piani di rame, vincoli termici, controllo di continuità CAM o assemblaggio fisico su faccia inferiore. Le forme non supportate bloccano l'export; i pad senza footprint sono stime e non esportabili. Il routing usa una griglia da 0,5 mm e ricerca limitata, senza rip-and-reroute; non è garantita una soluzione. Il DRC controlla distanze rame, bordo, fori e corona anulare con geometrie 2D, ma non sostituisce un ECAD industriale. `examples/pcb-demo/` contiene un progetto sintetico con una via ed export di prova, non un circuito funzionale.

Verifiche v0.9: 39 test dei servizi/CAD (modelli Pydantic sostitutivi di SQLModel nel solo ambiente di test), 27 componenti Svelte compilati isolatamente senza warning/errori. Test API aggiunto ma non eseguito: SQLModel non disponibile. Build SvelteKit completa, persistenza reale e verifica CAM esterna ancora non eseguite.

## v1.0 — AI Project Designer (incremental design)

**Per partire da zero:** apri `Da PDF a circuito`, carica fino a 6 datasheet (max 16 pagine complessive), descrivi l'obiettivo, scegli la modalità di realizzazione e il provider oppure il prompt manuale. Rivedi pin, misure e riferimenti, genera l'anteprima 3D e conferma esplicitamente la sostituzione del circuito. Anche questa modifica entra nella cronologia AI, senza eliminare il CAD preesistente.

**Per modificare il progetto:** apri `AI Project Designer`. Ad esempio: «Sposta U2 a destra di 10 mm, lascia invariate le connessioni e rigenera il case con pareti da 2 mm e quattro viti». L'assistente riceve il progetto corrente, fino a 12 messaggi recenti, le ultime quattro azioni approvate e, se li alleghi, i PDF selezionati. Le immagini delle pagine sono facoltative per i profili vision. Se il provider è remoto, inviare la richiesta trasmette questi dati al servizio scelto. Nessun provider è selezionato per impostazione predefinita.

1. Scegli un profilo configurato nel server oppure `Manuale / LLM esterno` (configurazione descritta nella sezione v0.3). Nel secondo caso prepara e scarica il pacchetto JSON, fornisci prompt e pagine al tuo LLM, incolla la risposta JSON e importala. Il provider deve restituire lo schema del prompt; non codice Python.
2. Controlla l'elenco delle operazioni. `Calcola anteprima e verifica` ricostruisce l'assemblaggio, il CAD e la lista delle modifiche nel backend, senza alterare il progetto corrente. Usa Elettronica/CAD/Insieme per isolare i modelli. Correggi i bloccanti e valuta tutti gli avvisi, comprese collisioni e collegamenti irrisolti. La verifica non certifica la producibilità.
3. Conferma la revisione e premi `Applica modifiche al progetto`. Il backend ricontrolla base, geometria e approvazione. `Salva progetto` persiste progetto e cronologia in SQLite. L'anteprima è invalidata da modifiche intervenute nel frattempo, anche un salvataggio che modifica la revisione.
4. Puoi annullare l'ultima modifica AI approvata dalla cronologia (fino a otto snapshot). Se sono state effettuate ulteriori modifiche manuali, l'annullamento viene rifiutato per non cancellarle. I messaggi non approvati sono conservati soltanto nella sessione browser; i PDF non sono archiviati come allegati permanenti. Le azioni approvate sono persistite dopo il salvataggio del progetto.

Operazioni supportate: `move_instance`, `add_instance` di un componente già presente, `remove_instance` non connessa, `set_net`, `remove_net`, `set_method`, `set_enclosure`, `generate_enclosure`, `rename_project`. Per aggiungere nuovi tipi di componenti usa la libreria o la revisione PDF. Per creare un nuovo componente da zero e aggiungerlo senza sostituire le reti correnti, usa la libreria; l'assistente incrementale non inventa misure e non importa automaticamente nuove specifiche. La rigenerazione del contenitore conserva le lavorazioni manuali già supportate dalla v0.8. Non implementa un agente che esegue Python, calcola nuovi schemi elettrici certificati o produce PCB senza revisione. Il server rimane locale e non va esposto su internet.

Verifiche v1.0: 47 test CAD, dominio e servizi superati (DTO SQLModel sostituite da Pydantic esclusivamente nell'ambiente di test); 31 componenti Svelte compilati singolarmente senza warning/errori. Test HTTP isolato FastAPI dei router nuovi, con servizi reali e DI sostitutiva: upload PDF facoltativo, anteprima, approvazione, annullamento e schema OpenAPI verificati. Il test di persistenza completo è aggiunto al repository ma non è stato eseguito: SQLModel non disponibile. Build SvelteKit completa, persistenza SQLModel e un provider LLM reale rimangono da verificare in un ambiente con dipendenze installate. Nessuna certificazione elettronica, CAM o stampa.

## v1.1 — Datasheet Intelligence avanzata

1. Apri **Da PDF a circuito** (oppure allega documenti nell'AI Project Designer). Carica uno o più PDF e premi **Visualizza PDF**.
2. Naviga le pagine, scegli il tipo di area (pinnatura, quote meccaniche, specifiche elettriche, altro) e trascina un rettangolo sul documento. In alternativa seleziona una tabella candidata. Le aree includono automaticamente la rispettiva pagina; la prima area sostituisce la selezione implicita delle prime quattro pagine.
3. Seleziona un profilo LLM configurato o la modalità manuale. Abilita vision per includere sia le pagine complete sia i ritagli; il testo e le tabelle candidate sono inclusi anche senza vision. L'anteprima locale non invia dati a provider. Nessun provider predefinito.
4. Genera o importa la proposta JSON. In revisione puoi visualizzare il simbolo logico e l'impronta XY, aprire le fonti di pin, dimensioni, porte e pad e correggere i dati mancanti. Il PDF sorgente deve ancora essere disponibile nella sessione; la verifica SHA-256 identifica il documento, non certifica l'interpretazione.
5. Dopo conferma, il backend costruisce il componente canonico e l'assemblaggio 3D come già previsto. L'eventuale footprint generato da informazioni esplicite nel datasheet è provvisorio: anche se il componente viene marcato verificato, l'export PCB è bloccato finché non viene sostituito con un footprint verificato. Le geometrie 3D da PDF restano modelli d'ingombro, non modelli STEP dettagliati.

Il router `POST /api/datasheets/page` e i servizi `PDFPageReader`, `DocumentContextService`, `ComponentDraftBuilder` sono separati; le nuove DTO sono SQLModel. I dati della fonte persistono nel progetto, non i byte del PDF. Le tabelle possono essere incomplete o interpretate erroneamente. Non viene eseguito OCR automatico. Il modello vision scelto deve interpretare i diagrammi grafici; nessuna interpretazione è considerata verificata automaticamente.

Verifiche v1.1: 52 test di dominio/servizi/CAD superati con sostituzione SQLModel → Pydantic esclusivamente nell'ambiente di test; 33 componenti Svelte compilati singolarmente senza warning/errori. Test HTTP FastAPI isolato con servizi reali e DI sostitutiva: anteprima PDF, pagina fuori intervallo, upload con selezione area, OpenAPI. PyMuPDF reale verificato su un PDF sintetico con tabella e rotazione; test su footprint provvisorio e blocco export. Non sono stati verificati build SvelteKit completa, interazione browser end-to-end, persistenza SQLModel reale o chiamate a un provider LLM effettivo per indisponibilità delle dipendenze/credenziali. Nessun dato di un datasheet commerciale è stato certificato.

## v1.2 — Component Builder

- **Libreria → Componente digitale**: modifica numeri, funzioni, tensioni e coordinate dei pin con tabella e mappa XY. La modifica di numero, posizione o quantità scollega il footprint precedente, evitando che rimangano pad incoerenti. Le connessioni di un progetto esistente sono convalidate quando aggiorni la copia del componente.
- Genera array di pad in fila singola, doppia fila (numerazione in ordine perimetrale) o griglia; passo, distanza file, forma, diametro e strato sono parametrizzabili. Le funzioni dei pin già presenti vengono conservate. La generazione è provvisoria, anche con verifica generale attivata; per l'export PCB serve un footprint importato verificato.
- Modifica le porte (lato, offset, dimensioni, quota Z). La stessa definizione è usata dal generatore del case. Definisci blocchi e cilindri per il corpo componente: il backend produce un compound STEP reale da una ricetta salvata, con PCB e volumi semplificati dei connettori. Premi Mostra modello 3D per aggiornare la vista. Questo non è un modello dettagliato del produttore: non genera automaticamente dettagli interni, forature o terminali 3D. Le zone di rispetto sono volumi di controllo conservativi rispetto agli altri componenti, non un'analisi RF, DRC o collisione completa con pareti e fili.
- Nel workbench Assistente LLM seleziona **Archivia PDF** per conservare il documento originale (operazione esplicita, non automatica); oppure caricalo in Libreria → Documenti sorgente. L'archivio PDF SQLModel usa SHA-256 come chiave, evita duplicati e verifica l'integrità in lettura. Il limite è 12 MB per PDF e 250 MB complessivi, con controllo applicativo. Riapri i documenti o selezionali per una nuova analisi LLM. I riferimenti estratti restano legati all'hash anche quando il file non è ancora archiviato. Per le fonti archiviate, riapri la pagina e l'area originale dalla revisione o dall'editor del componente. I PDF non salvati esplicitamente continuano a essere temporanei.
- Per salvare il componente usa Salva in libreria, oppure Aggiungi / aggiorna progetto per importarne una copia. Le modifiche successive alla libreria non alterano automaticamente i progetti. I dati persistono nel database locale dopo il salvataggio; eseguire un backup del database prima degli aggiornamenti. Nessun provider LLM è predefinito.
- Test v1.2: 56 test di dominio/servizi/CAD con sostituzione SQLModel → Pydantic solo in ambiente test, PyMuPDF e CadQuery reali. 38 componenti Svelte compilati individualmente. Test API aggiuntivo per persistenza PDF presente, da eseguire con SQLModel installato. Build SvelteKit completa, SQLModel reale, browser end-to-end e provider LLM effettivo non verificati in questo ambiente.

## v1.3 — Smart Assembly / package multi-unità (senza LLM)

Nel workbench **Smart Assembly**, selezionare PCB unica, moduli autonomi o configurazione mista. Raggruppare le istanze con il nome del carrier (PCB/millefori), oppure lasciare il nome vuoto per un modulo autonomo. Contrassegnare esplicitamente i pin dei connettori utilizzabili come terminali di cablaggio: una rete che attraversa carrier diversi richiede un terminale su ogni carrier. Le reti logiche restano comuni.

1. Scegliere i supporti.
2. Trascinare i componenti nella pianta o inserire coordinate e rotazioni; bloccare le posizioni che non devono cambiare. Selezionare le porte da mantenere interne.
3. Confrontare le disposizioni deterministiche (compattezza, lunghezza fili, accesso alle porte) e i limiti dimensionali. Nessun LLM necessario. Non applicare candidati con errori, terminali mancanti, porte ostruite o ingombri fuori limite.
4. Applicare la proposta e aprire l'assemblaggio 3D; rigenerare il case nel CAD. L'assistente AI facoltativo può richiamare lo stesso servizio mediante `optimize_placement`.

La ricerca confronta un insieme limitato di layout planari; non è un ottimizzatore globale. I cablaggi usano quote verticali conservative, non percorsi di cavi meccanicamente verificati. Non si verifica automaticamente la compatibilità fisica dei connettori, il verso di innesto, il raggio di curvatura, la portata di corrente o la possibilità di impilare schede. L'export PCB è per singolo carrier e rimane sperimentale; non viene effettuato un export Gerber globale. Il corpo del case e il coperchio sono separati dai modelli elettronici.

Esempi riproducibili in `examples/package-demo/`: PCB unica, configurazione mista PCB+millefori+modulo, moduli separati. Ogni cartella contiene `project.json`, report layout/metriche, ricetta del case, STL del corpo/coperchio e render geometrico. I componenti e footprint sono sintetici: non sono circuiti da fabbricare o alimentare. Le viste sono render offline dalle mesh CAD, non screenshot del frontend.

Verifica in ambiente di sviluppo: 62 test isolati passati (SQLModel sostituito temporaneamente da Pydantic), 41 componenti Svelte compilati singolarmente senza warning. CadQuery reale utilizzato nei test geometrici e negli STL. Build SvelteKit completa, SQLModel reale, browser end-to-end e provider LLM effettivo non verificati.

## v1.4 — Smart Assembly XYZ + Mechanical Studio

All supported mechanical commands share `MechanicalService`; the Svelte wizard and trusted local Python console call the same typed operations as the optional structured AI assistant. The assistant never runs Python scripts. No provider is required.

- **Smart Assembly:** enable multi-level Z, constrain external dimensions, or manually set unit elevation in Carrier Assignment. A carrier shares one elevation, and locked units stay fixed. Compare planar and stacked solutions. Cable paths in XYZ and wall-attached ledges are checked against conservative obstacle envelopes. This is a finite heuristic, not arbitrary 3D orientation or a global optimum. Cables are orthogonal paths; bend radii, actual connector mating, insertion trajectories and mechanical loads are not simulated.
- **Case retention:** enable side stops with clearance and width. Lower rails and upper wall-connected ledges are generated from layout. Stops constrain lateral motion, not vertical retention; warnings identify missing/obstructed stops. Case lid supports flat, centering lip and screws. Verify fits and insertion.
- **Joint Builder:** pick two parametric bodies (local XY coordinates aligned in assembled pose, Z-up) and choose manual coordinates or automatic 1–4 positions. Pin/socket and screw pilot/clearance pairs are checked for material and interference; printed pieces remain separate. This does not model a snap-fit, thread, dovetail, or hinge. Material/strength must be validated physically.
- **Mechanical Wizard:** choose spur gear, nominal gear pair or rack (polygonal involute flank sampling), or generic 4-hole servo/stepper/linear actuator flange. No worm/bevel/helical gears yet; no motor library, load or torque verification. Iris creates independent base, guide ring, driver with swept guide slots, keeper, blades, pivot pins, follower pins and axial spacers (4 + 4 per blade). Supports print, nominal assembled and exploded views and group regeneration. **Not a validated working iris**: motion, retention, actual fit, load and minimum/maximum opening require physical and kinematic validation.
- **Print Split:** select a manual solid, enter X/Y/Z build envelope and margin, dowel diameter/depth and desired number per seam. Axis-aligned exact B-rep clipping generates sections and independent dowels, with material-checked paired blind sockets. Each piece must fit and be a single valid solid. Reject infeasible seams; retain the hidden original. Source or cutter changes invalidate sections (delete the old sections/dowels and re-run). Generated enclosure bodies are excluded in this version. Parts are previewed in assembly coordinates; export each STL separately and arrange/orient in the slicer. No slicer, nesting, supports, or joint strength solver.

### Three entry points

GUI: CAD → Giunzioni tra pezzi / Meccanismi e sezionamento stampa; Smart Assembly → multi-level optimization; CAD → case retention. The mechanism wizard provides preview then explicit apply. Python: `cad.gear`, `cad.motor_mount`, `cad.iris`, `cad.split`, `cad.joint`, `cad.optimize_package`, `cad.generate_enclosure` (last two require the complete project passed by the console). LLM: typed `mechanical` command, `optimize_placement`, `move_instance` with optional elevation, `set_enclosure` retention settings, then `generate_enclosure`. Preview and approval remain mandatory. See `docs/PYTHON_SCRIPTING.md` and `examples/mechanical-demo/python-workflows.py`.

API: `POST /api/cad/mechanical` (`{project,command}`) returns candidate objects, printable IDs and warnings; no persistence occurs until project save. `POST /api/cad/script` optionally accepts the complete project and returns it after trusted Python operations. Local Python executes with user's permissions: never expose it on a public server or execute untrusted code.

Testing in the build environment: actual CadQuery/OpenCascade, PyMuPDF and isolated domain tests; SQLModel unavailable, Pydantic compatibility shim used only during tests; full SvelteKit build, database persistence and external provider calls remain unverified. Frontend components were compiled individually. See test report included with the release.

## v1.4.1 — reusable parametric Python classes

In CAD → **Classi parametriche e istanze**, save a selected autonomous solid as a named class, instantiate it with default or overridden dimensions, update/copy/detach individual bodies, and export/import portable JSON definitions. The class library persists with the project. Python: `Supporto = cad.template('Supporto')`; `a = Supporto(width=50, location=(60,0,0))`; `b = a.copy(height=5)`; `a.update(width=55)`. The optional LLM uses structured `template` commands with approval. All three use the same validated backend service. See `docs/PYTHON_SCRIPTING.md` and `examples/class-demo/`. The definitions are immutable; existing instances are independent. Whole multi-part classes and external Boolean dependency graphs remain future work.

### Full verification
Run `sh verify.sh` or `verify-windows.bat` (network access required for installation). The scripts run the complete backend test suite with real SQLModel, followed by SvelteKit typecheck and production build. `.github/workflows/verify.yml` automates the same checks. Local isolated tests and component compilation are not a substitute for this integration gate; no public release until the integration tests pass.

## v1.4.2 — Multipart class library

Open CAD → Classi di assemblaggio multicomponente. Select solids (including internal boolean tools) or the full native iris/gear group, register a reusable class, instantiate, copy and edit independent parameters. Export/import `.forma-assembly.json`; a parent-child relation propagates XYZ translation only. Each printable member can be exported individually. Python API: `cad.define_assembly`, `cad.define_assembly_generator`, `cad.assembly_class`, `cad.assembly_instance`; see `docs/PYTHON_SCRIPTING.md` and `examples/assembly-class-demo/create_instances.py`. Structured LLM commands use the same validated service. Full production build/persistence still requires verification with installed dependencies.

## v1.5.0 — Parametric relations and interference-aware linear assembly

- Arithmetic formulas on existing numeric class parameters, including multipart bindings; derived values are read-only and recomputed per instance. Safe AST interpreter; no arbitrary Python evaluation for formulas.
- Static CAD interference reports on scene refresh and class operations. AABB pruning followed by exact B-rep volume intersection; incomplete checks are explicit, not treated as clear. GUI highlights confirmed overlaps; Python logs warnings; LLM previews carry warnings. Contact is allowed, and intentional overlaps remain advisory rather than blocking.
- Relative prismatic joints on assembly instances, with axis and bounded travel, parent translation propagation, and discrete 2–9-pose sweep preview. The current pose and joint are persisted in the project. Manual editor, Python and structured LLM commands share services.
- See `docs/PYTHON_SCRIPTING.md` for the API, `examples/interference-demo/` for the generated example, and `docs/VERIFICATION_v1.5.md` for verification status. Continuous collision detection, rotational joints, nested class definitions, complete electronic/mechanical clearance checks, full SQLModel and SvelteKit integration testing remain outstanding.

## v1.6.0 — Bounded rotational joints and assembly clearance

- Terminal assembly rotation about Z with a parent-relative pivot and angular limits; regeneration from the zero pose and parent translation preserve the stored joint state.
- Optional declared driver/follower angular ratios between two revolute instances with the same parent. External and same-direction ratios; invalid follower limits reject the entire operation.
- Static exact B-rep minimum-distance checks and discrete linear or rotational sweeps, including driven groups and incomplete/invalid sample reporting.
- GUI joint controls, Python handles and structured LLM commands share `AssemblyClassService`. See `docs/PYTHON_SCRIPTING.md`, `examples/motion-demo/`, and `docs/VERIFICATION_v1.6.md`.
- No continuous collision certification, arbitrary-axis or general mate solver, automatic gear meshing or iris kinematics. The ordinary LLM advisory check is intersection-only; optional clearance is a GUI/Python scan. Full integration still needs real SQLModel and SvelteKit dependencies.

## v1.7.0 — Parametric anchors and spatial constraints
- Reusable named class points with parameter expressions, persistent translation-only point mates, offsets, chain recalculation and independent copies. Import/export includes points. GUI, Python (`Class.define_anchor`, `instance.mate_to`, `release_mate`) and structured assistant commands share the same service.
- Arbitrary normalized XYZ rotation axes (legacy default Z), rigid orientation composition, bounded terminal revolute joints and declared acyclic same-parent angular chains. Motion scans include all driven descendants; any invalid limit rejects the entire edit.
- Automatic advisory interference checks remain enabled for changed solids. `examples/constraints-demo/` contains actual B-rep STEP exports and an intentionally intersecting arm example. No general mate solver, continuous collision detection, nested moving frames or automatic gear engagement.
- See `docs/PYTHON_SCRIPTING.md` and `docs/VERIFICATION_v1.7.md`.

## v1.8.0 — Smart Joint Studio

- Four paired printable joint recipes: cylindrical peg, screw pilot/through hole, rectangular key and oriented trapezoidal key. Direct application to autonomous parametric bodies, boxes, cylinders and extrusions (local XY/Z, no rotation/scale/external cuts).
- Shared GUI/Python/AI mechanical command; persistent recipe ID on the lower body, atomic paired regeneration, automatic XY candidate search, reusable callable Python presets.
- `prism_add` / `prism_cut` timeline features, exact polygon cavity offset, material and nominal interference checks. See `docs/PYTHON_SCRIPTING.md`, `docs/VERIFICATION_v1.8.md`, and `examples/joint-demo/`.
- Not a general mating solver: no snap-fit, hinge, true longitudinal dovetail, thread, automatic face selection, force analysis or continuous insertion verification yet.

## v1.9 — Box Closure Studio

Four parametric rectangular box/lid recipes: external snap-fit, three-knuckle hinge with separate pin, recessed lid with finger notch, and slide-in lid with rails. Shared mechanical service supports GUI, Python and approved AI operations, reusable generator classes and electronic enclosure settings. Examples and CAD renders in `examples/closure-demo`. Geometry is experimental; arbitrary-face attachment, combined closure types, elastic simulation, pin retention and anti-slide-out lock are not implemented. See `docs/VERIFICATION_v1.9.md`.

## v2.0 — Access & Coupling Studio

Sliding access hatch with integral guide lips, fixed end stop, removable two-screw stop and optional paired round magnet pockets; standalone generator or direct application to an autonomous flat plate. Hollow male/female box portal with optional locking screw; create new rectangular shells or couple matching existing shells. Six local +Z fastener pocket types, optional supported boss, material checks. Shared mechanical wizard, Python bridge and approved AI command dispatcher. Standalone hatch and portal recipes can be instantiated as reusable assembly classes. Examples with real STL/STEP and renders: `examples/access-demo`; documentation: `docs/PYTHON_SCRIPTING.md`. Direct machining is limited to declared planar geometry and does not provide coupled regeneration or arbitrary-face selection. Hardware, force, printability and physical fit remain unvalidated.

## v2.1 — Planar Face Attachment

Select **Selezione faccia per lavorazioni orientate** in the CAD viewport; click a planar face, or enter world point/normal in **Lavorazioni su faccia**. Preview oriented magnet/screw/insert seats, rectangular wall apertures, or a mounted sliding hatch. The B-rep verifies the plane and material; the reference is normalized to the pre-feature local bounding box, not a persistent topological face ID. Hatch panel and stop have separate printable IDs and regenerate from the host feature, following rigid host transforms. Update/remove with the dedicated wizard or documented Python/structured commands. No arbitrary curved faces, face-to-face coupling, generic oriented hinges/snap-fits or physical simulation. Existing v2.0 generators remain available. See `docs/PYTHON_SCRIPTING.md` and `examples/face-demo`.

## v2.2 — Smart Face Coupling

Dal pannello CAD **Accoppia due facce**, attiva il picking, acquisisci la faccia A e poi B, seleziona il tipo di accoppiamento e le dimensioni, calcola l'anteprima e applica. B viene riallineato ad A. Sei stili: perno, rettangolare, trapezoidale, sedi magnetiche, fori vite, portale di comunicazione. La ricetta accoppiata viene salvata in entrambe le timeline, aggiornata o rimossa come coppia. L'interfaccia consente posa nominale o separata. Il kernel controlla materiale, passaggio nel caso portale, interferenze nella posa nominale e in quattro ulteriori campioni di inserimento tra i due corpi. Sono supportati solidi autonomi con facce piane; una coppia per corpo. Dopo ridimensionamenti o spostamenti, usare **Aggiorna / riallinea**. Non ancora un vincolo cinematico continuo. Vedere `docs/PYTHON_SCRIPTING.md`, `examples/coupling-demo` e il report verifiche. La medesima API è disponibile via Python e comandi strutturati LLM.

## v2.3 — Advanced Joint Library

- **Accoppia due facce:** quattro nuove ricette B-rep: cerniera a tre nocche con perno separato, coda di rondine a inserimento laterale, snap-fit a linguetta e scasso sottosquadro, scanalatura rettangolare per guarnizione.
- Stesso servizio per GUI, `cad.face_coupling_preset()` e proposte LLM strutturate. La cerniera mantiene il perno tramite ID di coppia; rimozione coordinata; l'angolo è regolabile 0–90°. La coda di rondine scorre lungo U (separazione in mm) e non ha fermo integrato.
- Esempi realmente generati e sezioni CAD in `examples/advanced-joint-demo/`. Sono prototipi geometrici: snap richiede flessione non simulata; guarnizione non inclusa; no validazione tenuta, carichi, stampa o collisioni continue.
- Rimangono vincoli della v2.2: facce piane, una coppia per corpo autonomo, rigenerazione/riallineamento espliciti, non supportato il salvataggio della coppia applicata come classe multicomponente.

## v2.4 — Composite Joint Engine

Giunzioni multiple compatibili nella posa chiusa, riallineamento esplicito di gruppi collegati e classi multicomponente con coppie e perni rigenerabili. Esempio: scatola con cerniera, snap-fit e due coppie di sedi magnetiche, due varianti indipendenti in `examples/composite-joint-demo/`. Disponibile mediante wizard esistente, API Python e comandi strutturati LLM. Movimento combinato e sgancio reversibile ancora non supportati; build completa e database reale da verificare.

## v2.5 — Advanced Motion Studio

`DriveSettings` + `DriveKernel` add seven bounded recipes: faceted helical and tapered bevel prototypes, rack/pinion, smooth pulley pair with belt reference, three-planet reducer with carrier, sliding rod/housing and dimensioned generic motor flange/envelope. Use Mechanical Wizard → Trasmissioni e attuatori, `cad.drive`, or structured `mechanical` commands. Generator-backed assembly classes expose all recipe fields; nominal B-rep overlap checks run before creation. Motor/shaft and belt references remain visible for collision checks but are excluded from print exports. New optional polygon timeline loft parameters are backwards-compatible with plain extrusion. See `docs/PYTHON_SCRIPTING.md` and `examples/advanced-motion-demo`. This is not a gear meshing, actuator force or dynamic solver; no worm gear or toothed belt yet. Build, real SQLModel and browser verification remain pending.

## v2.6 — Shaft profiles and rack pose (first Mechanism Designer increment)
- Exact round, single-D (including semicircle), double-D, square and hex shaft bores, with independent diameter/across-flats, flat depth, angular orientation and nominal clearance. Supported in gear/drive generators and as a through-cut feature in the CAD timeline.
- Custom bore on planetary sun only; planet/carrier bores remain round. Shared UI/Python/structured AI command schemas.
- Rack-pinion `drive_angle` controls nominal rack position via pitch radius; bounded travel and B-rep overlap check for the requested pose, not continuous motion verification.
- See `docs/PYTHON_SCRIPTING.md` and `examples/shaft-motion-demo`. Existing round-bore defaults unchanged.

## v2.7 — Shaft adapters & lead screw prototype

Keyed and straight-spline bore profiles, blind shaft sockets, rigid two-socket adapter with optional radial unthreaded set-screw holes, and a single-start triangular helical screw/nut prototype. Shared mechanical schema, GUI, Python assembly classes and structured assistant operations. Five demo projects include STEP/STL and actual B-rep renders. Thread collision checks are not reliable certificates: a known OCC false negative for an out-of-phase nut is documented; sparse point probes supplement the nominal pose check. See `docs/VERIFICATION_V2_7.md` and `docs/PYTHON_SCRIPTING.md`. No claim of print fit, load, thread standard or continuous motion validation.

## v2.8 — Timing pulleys & prescribed iris motion

- Pulegge dentate generiche con passo, profondità denti e foro sagomato; cinghia come solo inviluppo non esportabile, nessuna compatibilità dichiarata GT2/HTD.
- Vite e madrevite a profilo triangolare o trapezoidale sperimentale (non ISO/ACME).
- Posa parametrica dell'iride: disco, lamelle e perni attuatori coordinati mediante `actuation` (0–1); area proiettata stimata, non chiusura completa garantita.
- Medesimo dispatcher per GUI, Python e proposte LLM. Esempi e limiti in `docs/PYTHON_SCRIPTING.md`, `examples/timing-iris-demo`.

## v2.9 — Curved Iris Designer

Alternative `blade_profile="curved"` (legacy `classic` default) uses a deterministic bounded polygon search with swept neighbor-pin constraints and a reserved outer envelope. The mechanical preview includes a 21-point projected aperture curve; `cad.iris_curve(steps=21, **recipe)` is read-only. The sample Ø80/Ø40 six-blade iris has zero estimated projected opening at maximum travel and five static B-rep checks with no detected overlap. This is not a continuous collision or optical/physical guarantee; other recipes may retain a nonzero opening. See `examples/curved-iris-demo` and the Python manual. The worm gear, actual toothed belt and unrestricted mechanism solver are not included in this increment.

## v2.10 — Mounting & Iris Drive Interface

Nuove ricette `drive/style=clamp_hub`, `drive/style=bearing_mount` e `iris/drive_post_diameter`. Wizard, API, classi Python e comandi strutturati condividono `MechanicalService`. I riferimenti commerciali sono esclusi dall'export stampabile. Esempi e rendering reali in `examples/mounting-demo/`; consultare `docs/PYTHON_SCRIPTING.md` per quote e limiti. Nessun precarico, verifica elastica o motorizzazione dell'iride implementati in questo incremento.

## v2.11 — Servo Linkage & Motion Prototypes

Servo iris with analytic fixed-length linkage, optional D shaft, generic motor reference and separate guided mount. Optional bearing retainer, standalone toothed belt, and deliberately non-meshing worm/wheel geometry. The Mechanical Wizard can replay five calculated iris poses; `cad.iris_motion` is read-only. See `examples/servo-motion-demo/`, Python manual and verification report. The models are geometric prototypes, not load/continuous-contact certification. The worm wheel is not yet a conjugate crown; belt/pulley meshing and real servo hardware retention are not validated.

## v2.12 — Electronic & Mechanical Package 3D

- In Smart Assembly / Assembly, store arbitrary rigid XYZ poses per entire carrier or standalone module, including a world pivot and translation. Local layout geometry and netlist remain unchanged. The shared assembly preview combines transformed reference meshes with existing CAD B-reps and reports electronics/world bounds, connector centers/normals, and possible envelope intersections with CAD. Synthetic demo in `examples/spatial-package-demo` includes planar, vertical and deliberately overlapping variants; the CAD supports are manually modeled.
- Active spatial poses intentionally suspend planar optimization, automatic enclosure generation and fabrication export. Inter-unit wires are explicitly not routed; no connector mating or mounting verification. Clearing all poses resumes the old workflow. Existing CAD solids are preserved and must be reviewed. Python (`cad.package_pose`, `cad.package_study`), GUI and structured `set_package_pose` share the same service. See `docs/PYTHON_SCRIPTING.md` and `docs/VERIFICATION_v2.12.md`.

## v2.13 — Smart Package Optimizer
- Spatial panel: bounded orthogonal packing of up to ten complete physical units, configurable envelope limits and gap; locked units and CAD fixed. Review proposal before apply. Search objective is global bounding volume, not assembly feasibility. Python `cad.optimize_spatial_package(apply=False, **settings)` and structured LLM `optimize_spatial_package` share the service.
- Static enclosure: `cad.generate_spatial_case` / `generate_spatial_case`, parametric open shell and flat lid in assembled pose. Existing cases explicitly rejected. No supports, connector openings, retention, routing or insertion proof. See `docs/PYTHON_SCRIPTING.md`, `docs/VERIFICATION_v2.13.md` and `examples/package-optimizer-demo`.

## v2.14 — Smart Mounting & Wiring

Appoggi integrati, guide per unità verticali, aperture da porte confermate, analisi di estrazione +Z e collisione di percorsi cavo 3D dichiarati. Esempio: `examples/smart-mounting-demo`, con immagini reali, 2 STL/2 STEP, progetti e report JSON. Studio conservativo, non certificazione di assemblabilità. Vedi `docs/VERIFICATION_v2.14.md` e `docs/PYTHON_SCRIPTING.md`.

## v2.15 — Smart Connector & Cable Routing

Allineamento rigido nominale di porte confermate, ricerca A* ortogonale per cavi con punti liberi dichiarati, salvataggio dei percorsi nel progetto e ricontrollo B-rep; dimensionamento del case anche sui cavi. Esempio `examples/spatial-connector-demo`: tre rendering, quattro progetti JSON, report, due STL e due STEP. Non verifica compatibilità fisica, raggio di curvatura, innesto, connessioni elettriche o montabilità reale. Vedi `docs/PYTHON_SCRIPTING.md` e `docs/VERIFICATION_v2.15.md`.

## v2.16 — Advanced Wiring & Retention

Raccordi circolari tangenti con raggio minimo dichiarato, lunghezza analitica, inviluppi conservativi maggiorati della sagitta, controllo reciproco dei cavi e ricerca A* che considera i percorsi salvati. Guide aperte a U integrate nel fondo del case. Aprire `examples/advanced-wiring-demo`: script, rendering B-rep, progetti JSON, due STL e due STEP. Raggio zero e guide disattivate preservano il comportamento precedente. Non è un simulatore di deformazione o di montaggio; niente ritenzione certificata o routing elettrico automatico. Vedi `docs/PYTHON_SCRIPTING.md` e `docs/VERIFICATION_v2.16.md`.

## v2.17 — Assembly & Dependency Engine
Piano persistente di accoppiamenti, terminali cavo con offset da porte confermate e case gestito; rigenerazione atomica esplicita con controllo dei cicli, protezione delle lavorazioni manuali e segnalazione dello stato obsoleto. Esempio: `examples/dependency-demo`, con progetti JSON, rendering e STL/STEP prima e dopo lo spostamento della scheda. Vedi `docs/PYTHON_SCRIPTING.md` e `docs/VERIFICATION_v2.17.md`. Non è un solver cinematico generale né un simulatore di montaggio.

## v2.18.0-dev.2 — Advanced CAD & Sketch (sviluppo)
Estrusioni orientate, rivoluzioni, loft, sweep polilineari, pattern di utensili estrusi lineari/circolari/specchiati, shell interna e misure B-rep da Python. Vedi `examples/advanced-cad-demo`, `docs/PYTHON_SCRIPTING.md` e `docs/VERIFICATION_v2.18.md`. Non è una beta verificata: solver di sketch, associazione stabile alla faccia, build frontend, API/SQLModel reali e test browser restano da completare.

## v2.18.0-dev.4 — Sketch Constraint Engine (sviluppo)
Solver numerico poligonale, aggiornamento atomico delle quote, riferimenti associativi planari conservativi per estrusioni orientate, misure angolari e guardie condivise per corpi gestiti. Esempio: `examples/sketch-constraint-demo`. Verifiche e limiti: `docs/VERIFICATION_v2.18-dev.4.md`. Non è una beta verificata.

## v2.18.0-dev.4 — Sketch Constraint & Associative Face Engine
Solver SciPy per poligoni chiusi, nove vincoli geometrici e dimensionali, stima locale DOF, aggiornamento atomico in memoria di un corpo autonomo (`sketch_update`), estrusioni additive/sottrattive con riferimento conservativo a una faccia piana, misure delle normali e degli angoli fra piani. Pannelli Svelte aggiornati (build/browser non verificati). Esempio reale in `examples/associative-sketch-demo`. Vedi `docs/VERIFICATION_v2.18-dev.4.md`. Restano da sviluppare archi, tangenze, riferimenti topologici generali, vincoli fra entità indipendenti e classi; persistenza reale, sicurezza e rilascio non certificati.

## v2.18.0-dev.5 — Export integrity
Project-aware STL/STEP stale dependency guard, shared with spatial preview. See `docs/VERIFICATION_v2.18-dev.5.md`.

## v2.18.0-dev.6 — Mixed Sketch Engine
Profili misti con segmenti e archi circolari esatti, oppure una circonferenza autonoma, ID entità stabili, coincidenza, tangenza orientata, raggio e quote. Solver locale SciPy, costruzione B-rep OpenCascade, aggiornamento conservativo tramite `mixed_sketch_update`, API e Python. Editor JSON sperimentale; build SvelteKit/browser non verificati. Esempi in `examples/mixed-sketch-demo`, manuale in `docs/PYTHON_SCRIPTING.md`, verifiche in `docs/VERIFICATION_v2.18-dev.6.md`.

## v2.18.0-dev.7 — Associative Feature Pattern Engine

Ripetizioni lineari, circolari e specchiature della variazione di materiale B-rep di una lavorazione precedente, referenziata per ID stabile (`feature_pattern`). Rigenerazione nella timeline, comando `advanced_cad`, `cad.pattern_feature`, classi Python e selettore sorgente nel frontend. Copie complete obbligatorie; non si tratta di una riesecuzione del comando su una nuova faccia. Esempi e geometrie in `examples/feature-pattern-demo`; [manuale Python](docs/PYTHON_SCRIPTING.md), [verifiche](docs/VERIFICATION_v2.18-dev.7.md). Build SvelteKit, SQLModel reale e browser ancora da verificare.

## v2.18.0-dev.8 — Multi-Contour Sketch Engine

Il profilo `mixed` accetta un contorno esterno e fino a otto contorni interni (`holes`), con ID globalmente univoci e vincoli conservati. Estrusioni di base, orientate, su facce e pattern di utensili estrusi usano wire B-rep esatti. I fori devono essere strettamente interni, disgiunti e non annidati; rivoluzioni, loft e sweep con fori vengono rifiutati esplicitamente. Esempi in `examples/mixed-holes-demo`, [manuale Python](docs/PYTHON_SCRIPTING.md), [verifiche](docs/VERIFICATION_v2.18-dev.8.md).

## v2.18.0-dev.9 — Planar Topological Reference Engine

I nuovi riferimenti alle facce planari usano un ancoraggio locale UV e un descrittore geometrico conservativo; il backend rifiuta riferimenti mancanti o ambigui secondo i criteri documentati. I riferimenti legacy continuano a funzionare con il resolver precedente. Esempio `examples/topological-reference-demo` e [rapporto](docs/VERIFICATION_v2.18-dev.9.md). Non è un sistema universale di identità topologica.

## v2.18.0-dev.10 — Graphical Mixed Sketch Editor

Editor SVG sperimentale per profili misti: segmenti a due punti, archi a tre punti, cerchi centro/raggio, contorni interni, selezione, sette vincoli esistenti, quote, anteprima e applicazione separate. La bozza locale non è una transazione del progetto. Leggere [manuale grafico](docs/GRAPHICAL_SKETCH_EDITOR.md) e [verifiche](docs/VERIFICATION_v2.18-dev.10.md). Build SvelteKit e browser non verificati. Demo in `examples/graphical-sketch-demo`.

## v2.18.0-dev.11 — Planar Reference Repair

Riselezione esplicita di una faccia per estrusioni associative autonome attive: anteprima del prefisso, nuova selezione mondo, rigenerazione completa e applicazione separata. Vedi [manuale](docs/FACE_REBIND.md), [verifiche](docs/VERIFICATION_v2.18-dev.11.md) e `examples/face-rebind-demo`. GUI sperimentale non compilata o verificata nel browser.

## v2.19.0-dev.1 — Cross-instance Parameter Links

Collegamenti affini persistenti fra parametri numerici di istanze multicomponente, risoluzione DAG, rigenerazione coordinata in memoria, protezione fingerprint, comandi Python/API/LLM e pannello Svelte sperimentale. Corretto il remapping delle sorgenti dei pattern associativi nelle istanze. [Manuale](docs/PARAMETER_LINKS.md), [demo](examples/parameter-links-demo/generate.py). Le verifiche complete di GUI e database restano aperte.

## v2.19.0-dev.2 — Composite Class Engine
Definizioni composite annidate con quote pubbliche, formule limitate, componenti riutilizzati e traslazioni locali. Vedi [manuale](docs/COMPOSITE_CLASSES.md), [verifiche](docs/VERIFICATION_v2.19-dev.2.md) ed esempio `examples/composite-classes-demo`. GUI JSON sperimentale; build/browser non verificati.

## v2.19-dev.7 — Modular Nest Engine
Kit parametrico a quattro parti, con camere rettilinee, attacchi maschio/femmina opposti, porte scorrevoli e coperchio avvitato. Accoppiamento di ricette compatibili tramite offset verificato su cinque pose; non vincolo permanente. Vedi `docs/MODULAR_NEST.md` ed `examples/modular-nest-demo`.

## v2.19-dev.8 — Parametric Nest Maze
Camere in serie con passaggi alternati, larghezze nominali in mm e campi individuali nel wizard sperimentale. Vedere [manuale](docs/NEST_MAZE.md) e `examples/nest-maze-demo`.

## v2.19-dev.9 — Modular Nest XY
Griglia di camere con pareti ortogonali modificabili, passaggi per tratto e attacchi indipendenti sui quattro lati in pianta. Vedere [manuale](docs/NEST_GRID.md) e [verifiche](docs/VERIFICATION_v2.19-dev.9.md). GUI sperimentale.

## v2.19-dev.10 — Rounded Boxes & Free Nest Walls
Raggi XY indipendenti per box, colonnine e piloti del formicaio, ingressi individuali, pareti libere rettilinee e diagonali. Controlli CAD per i raccordi anche nelle scatole generiche e nei contenitori elettronici. Vedere [manuale](docs/ROUNDED_BOXES_AND_NEST_WALLS.md) e [verifiche](docs/VERIFICATION_v2.19-dev.10.md). 110 test mirati; GUI sperimentale.

## v2.19-dev.11 — Curved Nest Walls & Multiple Entrances
Pareti rettilinee e ad arco esatto, ingressi multipli quotati lungo la linea mediana, fissaggi visibili nel nuovo pannello. [Manuale](docs/CURVED_NEST_WALLS.md), [verifiche](docs/VERIFICATION_v2.19-dev.11.md). 62 test mirati superati; GUI sperimentale.

[Manuale perno a baionetta](docs/QUICK_LOCK_BAYONET.md)

## Universal XYZ Connections (dev.18)
Attacchi passanti nel fondo, coperchio o pannello; raccordi a doppio innesto e torre con porte superiore/inferiore. Piano esplicito, non collegamento strutturale o rete persistente. [Manuale XYZ](docs/UNIVERSAL_XYZ_CONNECTIONS.md).

- [Manuale Hybrid Electronics](docs/HYBRID_ELECTRONICS.md)


## v2.23-dev.15 — backup spaziale
ZIP v3 conserva piani spaziali coerenti e snapshot con ID nuovo; blocca sorgenti obsolete e riferimenti non migrabili. Porta configurabile mantenuta. Vedere docs/SPATIAL_BUNDLE.md, SAL e verifiche dev.15; ibridi, build/browser e SQLModel reale ancora aperti.
