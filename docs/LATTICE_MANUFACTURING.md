# Lattice Manufacturing — v2.21-dev.9.1

Estende il motore TPMS di dev.9; non sostituisce Surface Grid. Tutti i punti e le dimensioni sono in millimetri locali della mesh. Il sorgente GLB rimane immutato e il derivato mantiene la relazione parent nell'archivio. I limiti di validità, scala, griglia, triangoli, periodo e pelle della dev.9 rimangono in vigore.

## Modalità sigillata con densità target

`LatticeOptions.target_removed_fraction` è la frazione di **volume originale totale** da rimuovere, non la frazione di riempimento dello slicer o la densità del materiale in g/cm³. Valore strettamente tra 0 e 0,9. `target_tolerance` è una tolleranza assoluta in frazione (0,001–0,05, cioè 0,1–5 punti percentuali; default 0,01). La modalità target è uniforme: `threshold_low == threshold_high`; il valore dichiarato viene sostituito dalla soglia calibrata nel calcolo. Non ammette contemporaneamente drenaggi o gradiente. Mantiene pelle, zone protette e superfici originali.

La ricerca valuta il volume della superficie marching cubes dei vuoti, agli estremi della soglia 0,15–0,9 e con al massimo 12 iterazioni di bisezione. Filtra le componenti sottorisolte come dev.9; se l'obiettivo è fuori dall'intervallo stimato o la geometria finale non supera i controlli/tolleranza, rifiuta. Non promette un'ottimizzazione globale: un'altra soglia/risoluzione potrebbe riuscire quando quella scelta non supera i controlli topologici. Il rapporto `target` include requested_fraction, tolerance_fraction, solved_threshold, estimated_range, estimated_fraction, achieved_fraction, error_fraction e threshold_trials. La frazione trattenuta nel modello totale è `1 - removed_fraction`. La sezione vera si genera con la route di anteprima esistente.

```python
from pathlib import Path
from forma.services.mesh_lattice import LatticeOptions, lattice_glb, export_lattice
source = Path('examples/lattice-manufacturing-demo/source.glb').read_bytes()
opt = LatticeOptions(pattern='gyroid', target_removed_fraction=.15, target_tolerance=.005)
result, report = lattice_glb(source, 20, opt) # usare la scala effettiva del modello
Path('target-kit.zip').write_bytes(export_lattice(source, 20, opt))
```

## Drenaggi espliciti — geometria sperimentale

`drains`: 1–16 segmenti con `start_mm`, `end_mm` e `diameter_mm` (almeno 6 voxel, al massimo 30 mm). L'estremo iniziale deve essere esterno anche all'inviluppo della mesh, con margine; l'estremo finale deve ricadere nel nuovo vuoto TPMS sulla griglia. Il segmento entra una sola volta nel materiale sorgente. Il taglio voxel è una capsula con raggio nominale; verifica una sola apertura risolta per drenaggio, non sovrapposta alle aperture precedenti, materiale connesso, percorso di vuoto connesso a 6 vicini, distanza conservativa dalle vecchie cavità chiuse e dalle scatole protette. Controlla che l'esterno non raggiunga i vecchi vuoti chiusi nemmeno a 26 vicini. Le vecchie camere già comunicanti con l'esterno vanno protette **esplicitamente** con keepout; non vengono identificate automaticamente come camere funzionali.

`require_all_drained` (default true) rifiuta risultati con voxel dei nuovi vuoti non raggiungibili dall'esterno; false permette esplicitamente un risultato parziale, con numero di regioni e voxel intrappolati nel report. Il report include connettività, diametri nominali, coordinate, voxel delle aperture, numero di voxel del taglio aggiuntivo, vecchi vuoti chiusi, bilancio voxel e scostamento ricostruzione. Il modello non misura la strozzatura minima lungo tutto il percorso e non garantisce drenaggio reale, lavaggio, assenza di residui, resistenza, tenuta o idoneità a processi SLA/SLS. Le aperture interrompono localmente la pelle. **La mesh drenata è ricostruita integralmente e ha materiale neutro, senza UV/texture attive**; il sorgente rimane nell'archivio. Anche altre superfici possono approssimarsi alla risoluzione scelta; il margine continuo non viene certificato. `conditional_clearance_lower_mm=null`, `bands=[]` per il derivato drenato. `removed_fraction` è la differenza di volume fra sorgente e mesh ricostruita, include l'errore di discretizzazione; consultare anche `removed_voxel_mm3` e `reconstruction_delta_mm3`.

Per riutilizzare una soglia target in un reticolo drenato, ripartire dallo stesso sorgente e copiare `solved_threshold` in entrambe le soglie, togliere il target, dichiarare drenaggi e ricalcolare. Non si apre direttamente un reticolo sigillato preesistente. Il volume finale non è più vincolato al target precedente.

```python
import json
from forma.services.mesh_lattice import LatticeOptions, export_lattice
# coordinate valide soltanto per l'esempio, non per qualsiasi asset
opt = LatticeOptions(period_mm=16, voxel_mm=1, skin_mm=3,
    drains=json.loads(Path('examples/lattice-manufacturing-demo/drains.json').read_text()))
Path('drained-kit.zip').write_bytes(export_lattice(source, 20, opt))
```

## Screening producibilità

`manufacturing` nel rapporto contiene bounding box in mm locali, volume, area totale e sei orientamenti (±X, ±Y, ±Z). Per ciascuno, altezza lungo l'asse e area dei triangoli con normale rivolta verso il basso oltre una soglia angolare di 45°, escludendo facce interamente sul piano di base. Le superfici interne sono incluse. `lowest_downward_area_axis` è soltanto il minimo di questa metrica su sei orientamenti; non è il migliore orientamento di stampa in senso assoluto. Non genera supporti, non considera ponti, isole, tempi di stampa, spessore locale o qualità di superficie. Nessun algoritmo FEA o slicer.

## Esportazione 3MF

Tutti i kit TPMS della dev.9.1 comprendono `lattice.glb`, `lattice.stl`, `lattice.3mf`, `report.json`, `README.txt`. 3MF Core mesh (riferimento pubblico: https://3mf.io/spec/core-v1-3-0/), una risorsa oggetto e un item build, unità millimeter, topologia indicizzata, pacchetto OPC ZIP con relazioni e content types. Reimportazione mediante Trimesh, controllo volume, orientamento, chiusura e bounding box; non è certificazione formale di conformità o prova di compatibilità con uno slicer. Nessuna estensione 3MF per texture, materiali, reticolo nativo, supporti o G-code. Coordinate locali come STL, nessun riposizionamento automatico sul piatto, anche coordinate negative: lo slicer deve collocare il pezzo. GLB sigillato conserva le texture; 3MF e STL sono solo geometria. Le sezioni dei demo sono illustrative, non file di produzione.

## GUI e API

Route multipart precedente `/organic/lattice` invariata: `project_id`, `asset_id`, `options_json`, `action=study|preview|save|export`, sezione opzionale solo preview. I nuovi campi sono opzionali, la ricetta precedente resta valida. L'anteprima non archivia; save crea un derivato con parent_id. Pannello Organic: scegliere soglia/gradiente, target o drenaggi, inserire ricetta e calcolare rapporto; configurare la sezione e archiviare/esportare esplicitamente. Per target le soglie vengono rese uguali dal client; in modalità drenaggio almeno un segmento richiesto. I pannelli Svelte sono sorgenti non collaudati nel browser.

## Demo riproducibile

`PYTHONPATH=backend python examples/lattice-manufacturing-demo/generate.py` e `PYTHONPATH=backend python examples/lattice-manufacturing-demo/render.py` dalla root. Sorgente organica della dev.9, volume 37.440,8655 mm³; target Gyroid 15% -> 15,0654%, Schwarz P 10% -> 9,9161%; Gyroid drenato con periodo 16 mm, voxel 1 mm, pelle richiesta 3 mm e tre bocche nominali Ø6 mm, tutti i nuovi voxel vuoti connessi all'esterno, zero intrappolati. Variazione di volume finale 13,5319% (include approssimazione esterna). 6 GLB, 6 STL, 3 3MF reimportati, incluse sezioni geometriche effettive. Rendering CPU dei modelli, non screenshot del browser.

## Limiti e prossimi sviluppi

Densità target e drenaggi combinati con controllo di volume finale, routing automatico dei drenaggi, misura delle strozzature, trasferimento UV, stima spessori locali e nervature, orientamenti continui, supporti e slicer, materiali e prove fisiche restano aperti. Conservare tutti i residui meccanici, ECAD, fluidici, provider e GUI. Nessun credito remoto.
