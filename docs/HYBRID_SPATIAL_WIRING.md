# Spatial Wiring & Enclosure — v2.20.0-dev.3.3

## Scopo e unità
Studio spaziale di una ricetta HybridRecipe già completa elettricamente. Netlist, PCB, terminali e fili approvati restano invariati. Tutte le quote in mm, Z verso l'alto. Riuso di compile_hybrid, PrototypeService, ERCService, CableCurve e della timeline EnclosureRecipe/CadQuery. Nessuna nuova dipendenza runtime. Le basette possono essere sovrapposte a quote Z indipendenti, con rotazioni planari ortogonali già supportate; orientamento arbitrario nello spazio non aggiunto. Gli inviluppi AABB sono nominali e devono essere completi e corretti. I corpi dei componenti inseriti soltanto come pin manuali non sono automaticamente modellati.

## Studio e approvazione
```python
from forma.domain.hybrid_spatial import HybridSpatialSettings
from forma.services.hybrid_spatial import plan_spatial, apply_spatial_case
settings = HybridSpatialSettings(diameter=1, clearance=.5, bend_radius=3,
    max_length=500, case_clearance=3, wall=2, floor=2, lid=2,
    max_outer=(300,300,150), supports=[], openings=[])
report = plan_spatial(project, recipe, settings)
if report['status'] == 'complete' and not report['case']['provisional']:
    # Esaminare lo studio prima di approvarlo.
    approved = apply_spatial_case(project, recipe, settings,
        report['snapshot'], confirmed=True)
```
HTTP: POST /api/schematic/hybrid/spatial con {project,recipe,settings}; POST /api/schematic/hybrid/spatial/apply con gli stessi dati, snapshot e confirmed=true. L'applicazione ricalcola lo studio, rifiuta snapshot obsoleto, case parziale/provvisorio e duplicati. Restituisce una copia del progetto con corpo e coperchio aggiunti, non salva nel DB né sostituisce il CAD preesistente. Non sono verificate le collisioni con geometrie CAD indipendenti già presenti. Pannello Svelte sperimentale: proiezioni XY/XZ/YZ, impostazioni JSON, esportazione studio, progetto CAD autonomo o copia combinata previa approvazione. Build/browser non verificati.

## Percorsi
- Precondizioni: continuità completa, geometria valida, nessun errore ERC. Avvisi ERC restano da esaminare. Max 64 collegamenti espliciti. Il rame interno del PCB non viene convertito in fili tridimensionali.
- `diameter` nominale del filo, `clearance` spazio radiale, `bend_radius` raggio dei raccordi tangenti maggiore del raggio filo; `max_length` limite sviluppato nominale. Nessuna calibrazione su materiale, isolamento, flessibilità o tensione del filo. Endpoint sul lato di accesso dichiarato; filo parte verticalmente dalla faccia. Ponti di stagno trattati come brevi collegamenti locali con `bridge_diameter` e `max_bridge_span`, non come cavi curvati.
- Candidati ortogonali deterministici, raccordati con CableCurve; controllo degli inviluppi dei componenti e delle basette, dei cavi precedenti, del raggio e della lunghezza, con discretizzazione conservativa delle curve. Contatto con la propria basetta ammesso nel tratto terminale; ponti locali possono toccare la basetta di appartenenza. Terminali coincidenti possono rendere il cablaggio non instradabile anche se la continuità elettrica è valida.
- `max_candidates` (fino a 2000 per filo), tetto globale 12000 tentativi; ricerca greedy finita, non completa o ottima. Non modifica automaticamente i fili elettrici, non sposta componenti, non trova automaticamente nuovi terminali, non garantisce accessibilità reale. `blocked`, `partial`, `routed` (percorsi riusciti, case rifiutato), `complete` (studio e case nominali riusciti).
- `allow_unmodeled=false` blocca corpi non modellati; se true, studio provvisorio, non applicabile. Lunghezze sviluppate geometriche senza riserva per crimpatura, spellatura, service loop o tolleranza di montaggio.

## Case CAD parametrico
Cavità rettangolare dimensionata intorno agli inviluppi elettronici e del cablaggio più `case_clearance`. Pareti, fondo, coperchio indipendenti; `max_outer` limite XYZ. Corpo con appoggi integrali opzionali. Appoggio: board, x/y locali, width/length, eventuale pilot_diameter/pilot_depth solo se confirmed_hole=true; non fora la basetta e non assume automaticamente l'esistenza di un foro meccanico. Verifica sagoma, interferenze con altri corpi/appoggi/cavi e fondo residuo. `openings`: lato left/right/front/back, offset dal centro, z rispetto al fondo interno, width/height; verifica bordo e sovrapposizioni. Non genera automaticamente fili che escono dal case. Coperchio semplicemente appoggiato, niente ritenzione automatica, tenuta o resistenza garantita. Solidi B-rep verificati con kernel esistente. Approvazione produce ID deterministici per corpo/coperchio e non sostituisce un case ibrido esistente. Nessun aggiornamento automatico dopo una modifica elettronica; ricalcolare e gestire la sostituzione esplicitamente.

## Demo riproducibile
Dalla radice, con dipendenze backend installate:
`PYTHONPATH=backend python examples/hybrid-spatial-demo/generate.py`
`python examples/hybrid-spatial-demo/render.py`
La demo riutilizza examples/hybrid-electronics-demo/generate.py; il progetto/ricetta/settings/report JSON inclusi permettono di ripetere lo studio anche senza rigenerare il fixture. Quattro supporti elettronici, breadboard sovrapposta al PCB a Z=18, tre fili, un appoggio con pilota confermato nel fixture sintetico, un'apertura laterale, due solidi STL/STEP. Non è un progetto elettronico costruttivo: terminali, fori, appoggi e ingombri sintetici; supporto singolo non è un fissaggio meccanicamente verificato. Il PNG usa STL reali del case e ingombri AABB/centerline del report. I cavi e le basette non sono solidi CAD produttivi esportati. Vedi cad-verification.json e VERIFICATION_v2.20-dev.3.3.md.
