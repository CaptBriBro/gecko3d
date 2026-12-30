# Manufacturing Optimization — v2.21-dev.9.3

## Compatibilità e workflow

Le griglie superficiali e i motori di reticolo sigillato/drenato delle release precedenti rimangono disponibili. Nuovi campi facoltativi di `LatticeOptions`: `reinforcements`, `final_target_removed_fraction`, `drain_probe_diameter_mm`. I default mantengono le lavorazioni precedenti. Coordinate locali della mesh in millimetri, scala presa dall'archivio. L'originale non viene sovrascritto; l'azione save crea un derivato con parent_id. Rispettare limiti raster, mesh, porte e budget di ricerca precedenti. Non usare l'anteprima in sezione come pezzo da produrre.

## Rinforzi graduati

Fino a 16 `ReinforcementZone`, ognuna definita con `center_mm`, `size_mm`, `transition_mm` e `threshold_boost`. La regione centrale è una scatola; all'esterno il contributo diminuisce con smoothstep della distanza euclidea dalla scatola, fino a zero alla distanza `transition_mm`. Le regioni sovrapposte combinano il massimo (non la somma) dei contributi. Alla soglia base, eventualmente graduata lungo un asse, si aggiunge il contributo locale limitando il totale a 1. Soglia più alta conserva più materiale. Il valore è una soglia del campo normalizzato, non uno spessore in millimetri, una densità reale o un parametro di resistenza. Il motore mantiene le verifiche di connettività, topologia, margini e volume. Il rapporto `reinforcement_regions` registra voxel alleggeribili, voxel TPMS rimossi, frazione dei voxel alleggeribili trattenuti e ulteriori voxel rimossi dai drenaggi all'interno di ciascuna scatola. Le regioni possono sovrapporsi: non sommare questi conteggi. Un rinforzo graduale non impedisce un drenaggio di attraversarlo: per la protezione rigida dei fissaggi usare `keepouts`, con i margini conservativi esistenti. Non è un algoritmo automatico di ottimizzazione strutturale; l'utente sceglie le zone e controlla i risultati. La modalità sigillata conserva texture e primitive esterne.

## Target finale con drenaggio

`final_target_removed_fraction` è una frazione tra 0 e 0,9 del volume originale esatto (0,11 significa 11%). `target_tolerance` è una tolleranza assoluta in frazione (0,003 = 0,3 punti percentuali). Richiede drenaggio esplicito o automatico, `require_all_drained=True`, soglie base uguali e nessun `target_removed_fraction` sigillato. Le due modalità target rimangono distinte e retrocompatibili. Il nuovo metodo prova soglie base da 0,15 a 0,9, partendo dal valore fornito, poi campionando e raffinando intervalli, fino a **12 ricostruzioni complete**. Ricalcola i vuoti, le porte automatiche o la validità dei drenaggi espliciti, la connettività, le cavità preesistenti e la topologia ad ogni tentativo. Misura il volume finale della mesh ricostruita, non una stima del solo reticolo: include asportazione dovuta alle porte e scostamento raster della superficie. I tentativi non validi non sono selezionabili. Accetta la prima soluzione entro tolleranza; non assume monotonicità del drenaggio automatico e non garantisce di trovare tutte le soluzioni. Se fallisce, restituisce errore, senza archiviare un risultato fuori target. Il report `final_target` include soglia risolta, percentuale ottenuta, errore, elenco dei tentativi, ricetta originale. Per riprodurre la soluzione usare la soglia risolta come `threshold_low` e `threshold_high`, disattivare il target e, se si desidera fissare le porte, usare i drenaggi restituiti disattivando `auto_drain`. Per dati volumetrici drenati la texture attiva non è trasferita. La geometria finale è approssimata anche sulle superfici non forate.

## Sonda di accessibilità delle cavità

`drain_probe_diameter_mm` (almeno 2 voxel, massimo 30 mm) abilita un controllo indipendente sulla griglia finale: si calcola una trasformata di distanza euclidea dall'occupazione materiale e si selezionano i centri dei voxel vuoti compatibili con il raggio; si calcola quali sono connessi all'esterno a 6 vicini. La sonda considera i nuovi vuoti TPMS, non tutti i volumi d'aria né il volume delle bocche. Riporta centri eleggibili, accessibili, non raggiunti e voxel sotto soglia. `accessible_center_fraction` ha denominatore i soli centri eleggibili, non tutti i nuovi vuoti; se non ce ne sono è null. Non è una misura continua del diametro minimo, né una verifica idraulica o della possibilità fisica di rimuovere resina/polvere. Un esito sfavorevole è segnalato nel rapporto, non viene interpretato come una bocca chiusa, e non cambia la geometria. Il planner automatico resta assiale e non ottimizza la sonda. Non dichiarare reticoli pronti per stampa con resine o polveri solo perché tutti i voxel vuoti comunicano con l'esterno. Il budget sonda è di 6 milioni di voxel inclusa la fascia esterna aggiunta.

## Preparazione per slicer (geometria, non slicing)

Nel workbench Organic, selezionare il modello finale e aprire il pannello Preparazione geometrica per slicer. Definire uno dei sei assi locali di costruzione, piatto rettangolare `bed_mm` (larghezza, profondità, altezza), `edge_margin_mm`, ugello, strato e materiale indicativi. Il backend ruota il verso scelto in +Z con una trasformazione rigida propria, centra il pezzo nel rettangolo utile e porta il minimo Z a zero. Il pezzo viene rifiutato se oltrepassa dimensioni o margini XY. Non controlla clip del piatto, cinematica, forma non rettangolare, brim, supporti, tolleranze reali o compatibilità del profilo. L'origine è l'angolo inferiore del piatto. Il report contiene la matrice locale-mm → piatto, bounds, volume e screening angolare. L'asset selezionato non cambia. `print.3mf` (3MF Core mesh in mm) e `print.stl` (mm) sono reimportati per verificare geometria e volume. `process-hints.json` è un elenco di suggerimenti, non un profilo nativo di PrusaSlicer, OrcaSlicer o Cura; non viene applicato automaticamente. Importare il 3MF o STL nello slicer effettivo, scegliere profilo di stampante/materiale e verificare posizione, supporti, pareti e anteprima strati. Alcuni slicer ricentrano automaticamente. Nessuno slicer è stato eseguito, nessun G-code generato. Il 3MF non contiene texture o materiali applicati, supporti o percorsi utensile.

## API e Python

Le route `/organic/lattice` esistenti accettano i nuovi campi. Nuova route multipart `POST /organic/print-job` con `project_id`, `asset_id`, `options_json`, `action=study|export`. Il backend recupera l'asset e la scala e non modifica il progetto. Limite ricetta 30.000 caratteri. I nuovi controlli GUI sono integrati nei sorgenti, ma non collaudati nel browser.

```python
from pathlib import Path
from forma.services.mesh_lattice import LatticeOptions, AutoDrain, ReinforcementZone, lattice_glb
from forma.services.manufacturing_optimization import PrintJobOptions, export_print_job
src = Path('examples/lattice-demo/source.glb').read_bytes()
options = LatticeOptions(period_mm=16, voxel_mm=1, skin_mm=3,
    auto_drain=AutoDrain(), final_target_removed_fraction=.11,
    target_tolerance=.003, drain_probe_diameter_mm=3,
    reinforcements=[ReinforcementZone(center_mm=(0,0,0), size_mm=(12,12,12),
        transition_mm=5, threshold_boost=.35)])
derived, report = lattice_glb(src, 20, options)
Path('final.glb').write_bytes(derived)
Path('print-job.zip').write_bytes(export_print_job(derived, 20,
    PrintJobOptions(build_axis='-x', bed_mm=(220,220,250), material='PETG')))
```

La ricetta di esempio è valida per la forma sintetica dimostrativa, non automaticamente per altri modelli. Riprodurre il demo con `PYTHONPATH=backend python examples/manufacturing-optimization-demo/generate.py` e poi `PYTHONPATH=backend python examples/manufacturing-optimization-demo/render.py`. Leggere `report.json` per i risultati esatti. Nessuna chiamata a Tripo o credito consumato.

## Residui

Ricerca non assiale, ottimizzazione delle strozzature, validazione strutturale e rinforzo automatico guidato dai carichi, UV nei derivati voxel, profili nativi e slicer reale, prove fisiche, misure continue e qualità di processo restano da sviluppare. Persistono i residui meccanici, ECAD e fluidici registrati nelle release precedenti. Non dichiarare resistenza, tenuta, drenaggio o producibilità certificati.
