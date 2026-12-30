# Manufacturing Analysis — v2.21-dev.9.2

## Drenaggio automatico assiale

Estende il motore `mesh_lattice.LatticeOptions` senza modificare il contratto dei drenaggi manuali. `auto_drain` è facoltativo e alternativo a `drains`; `target_removed_fraction` rimane riservato al reticolo sigillato. Le coordinate sono sempre locali all'asset in millimetri. Non occorre passare per un reticolo già generato: rigenerare dalla sorgente precedente al reticolo, perché si deve distinguere tra nuovi vuoti e cavità originali.

```python
from pathlib import Path
from forma.services.mesh_lattice import LatticeOptions, AutoDrain, lattice_glb, export_lattice
source = Path('examples/lattice-demo/source.glb').read_bytes()
opts = LatticeOptions(period_mm=16, voxel_mm=1, skin_mm=3,
    auto_drain=AutoDrain(diameter_mm=6, max_ports=12,
        directions=['-z','+z','-x','+x','-y','+y']))
result, report = lattice_glb(source, 20, opts)
Path('automatic.glb').write_bytes(result)
Path('automatic-kit.zip').write_bytes(export_lattice(source, 20, opts))
```

Il planner ordina le componenti dei nuovi vuoti per dimensione. Per ciascuna non ancora collegata prova segmenti rettilinei paralleli agli assi locali, ordinati da una stima della lunghezza dal primo materiale e dalla distanza discreta dalla parete interna. Si selezionano al massimo 8 linee distinte per direzione/componente, 96 tentativi totali e 128 componenti iniziali. Le direzioni indicano il lato esterno di provenienza; il loro ordine è utilizzato per dirimere i pari merito. `max_ports` 1–16, diametro 6 voxel minimo, massimo 30 mm. Non è un ottimizzatore globale né un planner curvilineo. Può non trovare una soluzione esistente. Rifiuta per default qualunque nuovo vuoto non connesso; `require_all_drained=False` è l'opt-in esplicito per risultato parziale, sempre dichiarato nel report. Rifiuta anche un risultato senza alcun drenaggio valido.

Ogni candidato passa per `_drain_geometry`, estratto dal motore manuale: inizio fuori dall'inviluppo, fine nel nuovo vuoto, attraversamento di un solo intervallo di materiale sorgente, diametro minimo, bocca singola, separazione dagli altri imbocchi, vecchi vuoti chiusi e keepout, budget di lavorazione. Poi si ricontrollano continuità del materiale e connettività a 6 vicini, e la protezione dei vecchi vuoti anche a 26 vicini. L'esportatore esegue nuovamente tutti i controlli manuali e la ricostruzione finale. Dichiarare sempre le cavità aperte e gli elementi funzionali attraverso `keepouts`: il motore non sa riconoscerli semanticamente. La ricerca è deterministica sulla stessa configurazione; non garantisce il minor numero di porte, il diametro effettivo continuo, la rimozione fisica di resina o polvere o l'idoneità a uno specifico processo. Il derivato viene ricostruito e perde le texture attive; sorgente immutata.

`report['automatic_drainage']` contiene strategia, tentativi, componenti iniziali, porte, voxel residui, ID delle componenti per cui un tentativo non è riuscito, lista dei segmenti. Questi ID non implicano necessariamente che le componenti siano ancora isolate dopo ulteriori forature; usare `unconnected_voxels` e `drainage` finali. I segmenti possono essere riprodotti in modalità manuale impostando `auto_drain=None` e `drains=report['automatic_drainage']['drains']`.

## Analisi non distruttiva di producibilità

`forma.services.manufacturing_analysis.AnalysisOptions` e `analyze_manufacturing(data,mm_per_unit,options)` lavorano su un GLB statico, chiuso, orientato, con una mesh attiva e trasformazione rigida (come Mesh Editing). Non cambiano la geometria. Usano il raster orientato preesistente con limiti di 4 milioni di voxel, 250 mila raggi e 8 milioni di prove; il volume raster deve essere entro il 10% del volume mesh. Per le geometrie ricostruite che allineano raggi e vertici, si prova al massimo tre fasi di campionamento predefinite, solo in caso di intersezioni ambigue; non si ignorano intersezioni non orientate. La fase effettiva è riportata. Scala 1e-6–1e6 mm/unità, passo 0,1–5 mm. Soglia spessore almeno 3 voxel e massimo 100 mm.

- Screening spessore: apertura morfologica mediante sfera discreta di diametro soglia. Un centro è eleggibile se nessun centro voxel vuoto cade entro il raggio. I voxel materiali non coperti da alcuna sfera eleggibile sono segnalati. Una parete obliqua, uno spigolo convesso o un dettaglio possono essere segnalati anche se funzionali. Non è una misura dello spessore continuo, né un limite inferiore garantito. Un voxel non segnalato non certifica la resistenza.
- Screening supporti: per il verso di crescita selezionato, un voxel dello strato successivo è segnalato se nello strato immediatamente precedente non c'è materiale entro `voxel_mm*tan(overhang_deg)` nel piano. Primo strato materiale escluso. Angolo da verticale 0–75°. Non si calcolano supporti reali, traiettorie, ponti, adesione, materiale, processo o collisioni della stampante. Il report include anche il precedente confronto angolare per sei assi, con criterio sulla normale e area dei triangoli; è distinto dalla misura a strati.
- Cavità: componenti a 6 vicini della regione vuota non connessa alla cella esterna di riferimento; volume approssimato mediante voxel. Non prova l'accessibilità fisica di un liquido o di una polvere.
- Mappa di sezione: X/Y/Z, quota automatica centrale o manuale in mm locali. La quota effettiva è il centro voxel più vicino. La mappa è limitata a 160 campioni per asse mediante decimazione, che può omettere dettagli; gli indicatori globali usano l'intera griglia. Codici: 0 vuoto, 1 materiale non segnalato, 2 spessore, 3 supporto, 4 entrambi. `section.axes` e `origin_mm`, `step_mm` individuano i centri dei campioni; codice `[i][j]` corrisponde a origine più passo per indice. Non confondere volume dei voxel segnalati con materiale da rimuovere o volume dei supporti.

```python
from forma.services.manufacturing_analysis import AnalysisOptions, analyze_manufacturing
import json
analysis = analyze_manufacturing(result, 20, AnalysisOptions(
    voxel_mm=1, minimum_thickness_mm=3, build_axis='+z',
    overhang_deg=45, section_axis='y', section_mm=0))
Path('manufacturing-analysis.json').write_text(json.dumps(analysis,indent=2))
```

## API e interfaccia

- Route esistente `POST /organic/lattice`: nuovo campo `auto_drain`, invariati study/preview/save/export e sezioni. Selezionare modalità Drenaggio automatico assiale nel pannello Reticoli volumetrici. Modificare diametro, massimo porte, direzioni e zone protette. Calcolare rapporto, riesaminare i segmenti; si possono copiare alla modalità manuale. Derivato neutro e kit 3MF/STL/GLB come dev.9.1.
- Nuova route `POST /organic/manufacturing-analysis` multipart `project_id`, `asset_id`, `options_json`. Il progetto/asset sono risolti nell'archivio; restituisce JSON senza salvare un nuovo asset. Pannello Analisi di producibilità con parametri, mappa a quattro categorie di materiale, confronto orientamenti e download JSON. Invalidazione rapporto dopo modifica dei parametri. TypeScript mirato al modello e client API; il pannello Svelte non è collaudato nel browser.

## Demo riproducibile

`PYTHONPATH=backend python examples/manufacturing-analysis-demo/generate.py` e poi `PYTHONPATH=backend python examples/manufacturing-analysis-demo/render.py`. Sorgente organica sintetica delle versioni precedenti, scala 20 mm/unità, Gyroid periodo 16 mm, voxel 1 mm, pelle richiesta 3 mm, soglie .35/.35. Stessa ricetta per sigillato e automatico salvo `auto_drain`. 3 vuoti iniziali, 2 porte automatiche Ø6 mm, 2 tentativi; 4.318 voxel TPMS e 601 aggiuntivi per le porte, nessun nuovo vuoto intrappolato. Il riferimento manuale della dev.9.1 utilizzava 3 porte e 799 voxel aggiuntivi. Non è un confronto a parità di percorso o prestazione. Sigillato 4.210,00 mm³ rimossi (11,2444%); drenato 4.872,62 mm³ rimossi (13,0142%), includendo approssimazione della superficie. Analisi originale/sigillato/drenato: spessore soglia 3 mm con voxel 1 mm, +Z e 45°; rispettivamente 59/1.821/1.890 voxel segnalati per spessore, 83/164/204 per supporto. I passi sono nominali e le sezioni dell'analisi possono avere fasi differenti. Due kit, dieci file geometrici reimportati, incluse due sezioni di taglio effettive. Il rendering è CPU dei GLB e mappe reali, non screenshot del browser.

## Residui

Rimangono spessore continuo e minimo delle strozzature, routing libero con curve, ottimizzazione target insieme al drenaggio, rinforzi locali automatici, trasferimento UV, integrazione slicer e materiali, prove fisiche/FEA. Conservare tutti i residui meccanici, idraulici e Tripo delle release precedenti. Nessuna chiamata a Tripo o credito consumato.
