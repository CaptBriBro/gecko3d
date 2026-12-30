# Local & Remote Mesh Segmentation — v2.21.0-dev.2

## Scelta del metodo
Il workbench Organic & Tripo consente di scegliere Locale (offline) o Tripo MCP (remoto). L'originale GLB non è sovrascritto; derivati e parti hanno hash, ID, genitore e scala ereditata. Non servono crediti per il servizio locale. Non usare il numero di parti come misura di accuratezza anatomica.

| Metodo | Parametri | Significato |
|---|---|---|
| connected | nessuno | Componenti connessi sul grafo di adiacenza dei triangoli, per primitiva. |
| crease | angle 1–180° (45° default) | Ignora gli spigoli oltre l'angolo tra normali. |
| geodesic | regions 1–24 (4), curvature_weight 0–30 (4) | Farthest-point seeds e regioni di Voronoi su distanze del grafo ponderate da distanza dei baricentri e curvatura. Minimo una regione per isola, parametro per primitiva. |
| Tripo MCP | schema del tool live | Segmentazione semantica/granularità fornita dal servizio esterno. |

Algoritmi locali NumPy/SciPy reali, deterministici, non ML. Le posizioni esattamente coincidenti sono unite solo nel grafo: preserva seam UV, ma può unire superfici a contatto su un intero spigolo. Non connette primitive di materiali diversi, né istanze di mesh diverse. Gli spigoli con oltre due facce sono barriere; triangoli degeneri rifiutati. Distanza geodetica approssimata sul grafo delle facce, non distanza esatta continua; prima delle trasformazioni del nodo. Nessun riconoscimento anatomico o garanzia di un numero esatto di parti per l'intero modello. CGAL Shape Diameter Function (https://doc.cgal.org/latest/Surface_mesh_segmentation/index.html) è una possibile estensione, non implementata. Non sono introdotti binding C++ o modelli IA locali.

## Texture e materiali
Il motore mantiene il BIN originale byte per byte e conserva accessori, materiali, UV, immagini, texture, sampler e attributi dei vertici, incluse mappe PBR se presenti (baseColor, normal, metallicRoughness, occlusion, emissive). Aggiunge nuovi indici per ogni gruppo; ogni triangolo compare esattamente in una parte. Mantiene nodi, trasformazioni e scala: aggiunge figli Part_001... con le mesh separate. Non ricampiona o genera texture. L'originale non cambia. I tagli non hanno facce di chiusura o UV nuovi. Le parti hanno ancora gli accessor condivisi (dimensione non necessariamente ridotta); usare esclusivamente vertici riferiti dagli indici per ingombri, future booleane e conversione. Le facce della mesh non vengono decimate.

Il visualizzatore OrganicViewport (Three.js GLTFLoader/OrbitControls) carica il blob dall'archivio del progetto, non da URL remoto. Modalità Texture/materiali originali, Colori per mesh, Reticolo, isolamento parte e inquadratura sulle posizioni indicizzate. Modalità texture predefinita. Il renderer mostra il GLB originale, anche un derivato Tripo se compatibile; niente riproduzione animazione o editing rig in questo incremento. Gli asset senza texture mantengono materiale/colore esistente. Three.js interpreta le mappe standard; non è un confronto cromatico certificato. Sorgente GUI non compilata o provata nel browser in questo ambiente.

## Uso locale dalla GUI
1. Importare GLB statico e autosufficiente nell'archivio, con scala mm/unità corretta.
2. Scegliere modello e Visualizza modello; scegliere Texture, Colori o Reticolo. Selezionare una parte e attivare Isola parte.
3. Selezionare Locale, algoritmo, parametri e Segmenta e archivia derivato. Il backend usa il modello scelto e crea un nuovo asset. Non altera il genitore.
4. Selezionare una parte nell'elenco del derivato locale e Archivia singola parte; ottenere un nuovo GLB. L'elenco è recuperabile alla riapertura di una segmentazione locale già archiviata.
5. Scaricare GLB dell'asset o della parte. Copiare l'archivio organic nei backup.

## Uso remoto
Selezionare Tripo MCP nella GUI. Scaricare GLB selezionato e usare il client autorizzato della dev.1 (`PYTHONPATH=backend python -m forma.services.tripo_local`). Comandi `upload-model PATH`, `schema tripo_import_model`, `schema tripo_segment_model`, `schema tripo_export_model`; usare `call TOOL {JSON}` con argomenti dal catalogo effettivo, approvare espressamente, controllare task via poll/recover e scaricare GLB tramite import-download, oppure importarlo dalla GUI come segmento Tripo del genitore. Il pulsante Prepara importazione risultato Tripo precompila stadio, genitore e scala: verificare scala/coordinate del risultato remoto. Nessun invio remoto automatico dalla GUI. OAuth/SDK live e consumo crediti non verificati. Il provider può cambiare UV e texture; il file remoto viene conservato integralmente, non si presume l'identità delle UV come per il locale. Tripo può anche generare texture tramite `tripo_texture_model` e mappe PBR tramite `tripo_generate_pbr`, secondo schema live e crediti. Riferimento: https://www.tripo3d.ai/product-doc/studio/mcp/mcp-guide .

## API e Python
POST /api/organic/segment con form project_id, asset_id, method, angle, regions, curvature_weight; risposta asset e report (triangoli, nodi, materiale, UV, bordi originali, non-manifold). POST /api/organic/parts per elenco di segmenti archiviati locali e /api/organic/isolate con node per archiviare parte. Tutte le route riutilizzano controllo progetto e hash archivio.

```python
from forma.services.mesh_segmentation import segment_glb, SegmentOptions, isolate_part
from pathlib import Path
original=Path('original.glb').read_bytes()
segmented,report=segment_glb(original,SegmentOptions(method='geodesic',regions=5))
Path('segmented.glb').write_bytes(segmented)
part,name=isolate_part(segmented,report['parts'][0]['node'])
Path(name+'.glb').write_bytes(part)
```

## Limiti e prossimi passi
GLB 2.0 statico indicizzato o non indicizzato, triangoli float32 POSITION, scena singola completa, nessun rig/skin, morph, animazione, estensione o compressione (Draco/meshopt/KTX2 non decodificati). 64 MiB/asset, 8 MiB JSON, max 200000 triangoli, 600000 vertici processati (incluse istanze), 256 parti, 128 asset per progetto come da archivio dev.1. Rifiutare asset non compatibili; esportare GLB standard. Validazione geometrica/strutturale mirata, non completa su ogni accessor/materiale né certificazione manifold/auto-intersezioni. Le statistiche dei bordi riguardano il grafo originale per primitiva. I segmenti possono essere aperti, non necessariamente solidi stampabili. Prima di gusci/cavità/canali/giunti: taglio planare manuale, chiusura dei bordi, repair non distruttivo e controlli di spessore. Nessuna conversione B-rep automatica, STL/STEP nuovi, simulazione idraulica o prove fisiche.

## Demo riproducibile
`examples/textured-segmentation-demo/generate.py` genera una forma organica sintetica con immagine UV 1024×512. 5640 triangoli, un componente connesso, una regione a 40° (superficie liscia), cinque regioni geodetiche; `part-001.glb` contiene 1927 triangoli. Tutti i 5 GLB reimportati con trimesh, visual.kind texture. `render.py` rasterizza la texture baseColor con interpolazione UV e ombreggiatura semplice; PNG con originale, regioni colorate e vista esplosa illustrativa. Non è un render PBR completo né un output Tripo. Eseguire con PYTHONPATH=backend e NumPy, SciPy, Pillow; matplotlib per il render e trimesh per il controllo indipendente opzionali.
