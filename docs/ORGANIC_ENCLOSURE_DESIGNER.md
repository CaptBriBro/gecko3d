# Organic Enclosure Designer — v2.21-dev.8

## Scopo e prerequisiti

Integra un asset GLB organico locale (anche importato da Tripo) con una ricetta elettronica ibrida già verificata. Non modifica lo schema, le basette, i cablaggi o il progetto CAD corrente. Il backend ricalcola lo studio spaziale, la continuità, ERC e i controlli nominali esistenti: non accetta un report client come prova di validità. Per ora richiede `status=complete` del motore spaziale (anche il controllo dei limiti del case rettangolare), nessun corpo non modellato e ricetta senza appoggi/aperture del case rettangolare. I supporti del precedente case non vengono trasferiti automaticamente. I carrier PCB e commerciali comprendono i rispettivi inviluppi nominali, non un modello dettagliato di ogni parte.

## Parametri

- `project`: snapshot completo del progetto con componenti, netlist e oggetti CAD.
- `recipe`: `HybridRecipe` verificata; recuperabile dal workbench Schema, pannello Hybrid, esportazione JSON.
- `settings`: `HybridSpatialSettings` con `allow_unmodeled=false`, `supports=[]`, `openings=[]`.
- `placement.center_mm`: centro desiderato dell'intero assemblaggio nel riferimento **locale della mesh**, in millimetri, non coordinate scena GLB.
- `placement.angle_deg`: rotazione comune attorno a Z locale; il centro originario dell'inviluppo viene portato nel centro desiderato.
- `placement.clearance_mm`: gioco su ciascuna faccia del vano (0,5–15 mm); `wall_mm`: margine richiesto dalla superficie e dalle cavità preesistenti (controllo conservativo).
- `placement.cad_ids`: fino a 16 solidi indipendenti visibili del progetto, non riferimenti elettronici, non linee. Le dipendenze obsolete bloccano la selezione CAD. Il motore genera i B-rep usando il kernel esistente, controlla eventuali sovrapposizioni degli AABB con gli altri elementi. Un AABB sovrapposto può causare un rifiuto anche in assenza di vera collisione. Non sono ancora supportati contatti intenzionali, sedi o fissaggi.
- `placement.split`: se attivo, crea un piano Z locale sopra tutti gli ingombri, entro il gioco superiore del vano. Richiede una sola superficie connessa nel sorgente, così non si aprono automaticamente camere chiuse preesistenti. Non garantisce che una forma con fori passanti preesistenti resti funzionalmente invariata dopo il taglio: rivedere le sezioni. Se disattivo, genera solo il vano sigillato. 

Il vano è un unico parallelepipedo ruotato (inviluppo comune dei supporti, corpi, cavi con margine di campionamento e solidi CAD selezionati), non una sottrazione a forma di singoli componenti. Il motore Cavity preserva le primitive esterne, i buffer originali, UV e materiali. Le superfici interne e di taglio usano materiale neutro. I vincoli AABB del motore possono rifiutare soluzioni realizzabili; non equivalgono a un controllo globale di spessore. GLB statico standard autosufficiente, una mesh attiva, senza skin o estensioni, limiti del motore Mesh Editing/Cavity.

## GUI

1. Aprire Organic, scegliere un asset (scala verificata) e aprire il nuovo pannello Contenitore organico da assemblaggio ECAD/CAD.
2. Importare la ricetta JSON salvata dal workbench Schema, oppure incollarla. Se si importa uno studio con `recipe` e `settings`, il pannello copia i parametri di routing ed esclude esplicitamente gli appoggi/aperture rettangolari.
3. Impostare centro, rotazione, gioco, parete, eventuali CAD e separazione. Calcolare lo studio. Verificare dimensioni, volume rimosso e piano di separazione. Correggere una configurazione rifiutata, non aggirare i controlli.
4. Se la separazione è attiva, visualizzare il corpo con riferimenti 3D. Il modello di anteprima comprende scatole nominali per supporti/corpi, cavi approssimati da segmenti cilindrici e tassellazione dei solidi CAD. Non è un modello da stampare.
5. Approvare esplicitamente e archiviare il vano completo come derivato del sorgente o scaricare il kit. La GUI invalida lo studio se cambiano progetto, ricetta, asset o parametri. Il backend controlla SHA-256 e ricalcola la proposta su ogni applicazione/esportazione. Il progetto inviato è lo snapshot corrente del client, non una transazione con il DB: la sincronizzazione automatica con progetti salvati resta da sviluppare.

## Python

```python
from pathlib import Path
from forma.services.organic_enclosure import (
    OrganicEnclosureRequest, EnclosurePlacement, study_enclosure,
    preview_enclosure, apply_enclosure, export_enclosure,
)
# project e recipe sono oggetti Project e HybridRecipe già esistenti
req = OrganicEnclosureRequest(
    project=project, recipe=recipe,
    placement=EnclosurePlacement(center_mm=(0, 0, -35),
        angle_deg=15, clearance_mm=1, wall_mm=2, split=True),
)
source = Path('original.glb').read_bytes()
scale = 70  # mm per unità; usare la scala effettiva del modello
report = study_enclosure(source, scale, req)
Path('reference.glb').write_bytes(preview_enclosure(source, scale, req))
# Solo dopo revisione esplicita:
kit = export_enclosure(source, scale, req, report['snapshot'], confirmed=True)
Path('organic-enclosure.zip').write_bytes(kit)
```

API `POST /organic/enclosure`, multipart `project_id`, `asset_id`, `recipe_json`, `action=study|preview|apply|export`, `snapshot` e `confirmed` per apply/export. La route verifica il progetto e l'asset nell'archivio e la corrispondenza dell'ID progetto nel payload. Nessuna chiamata a Tripo.

## Kit e controllo

- `enclosure.glb`: derivato con vano sigillato, texture esterna conservata.
- `body.glb`, `lid.glb`, `body.stl`, `lid.stl`: due metà con il vano accessibile se `split=true`. Gli STL sono nelle coordinate locali mesh in mm; non applicano le trasformazioni della scena. Reimportazione STL e controllo orientamento, chiusura, volume obbligatori.
- `REFERENCE-only.glb`: **solo anteprima**, non stampare; contiene i riferimenti elettronici e CAD sovrapposti al corpo. Non archiviare come geometria da lavorare.
- `CAD-references/cad-NN.step`: solidi CAD indipendenti, trasformati nello stesso riferimento locale in mm, nell'ordine degli elementi CAD del report. Reimportazione STEP, validità e volume verificati. Non sono fusi o ancorati al contenitore.
- `recipe.json`, `report.json`: snapshot completo per riproducibilità; il derivato archiviato conserva hash, parent, riferimenti, posa e fingerprint nei metadati. Non aggiorna automaticamente le geometrie derivate quando cambia il progetto.

Demo: `PYTHONPATH=backend python examples/organic-enclosure-demo/generate.py` e `.../render.py`. Forma sintetica texturizzata delle release precedenti, scala 70 mm/unità, rotazione 15°, quattro supporti, tre inviluppi corpo, tre cavi e un distanziatore CAD indipendente. Inviluppo 69,62 × 26,08 × 30,15 mm, gioco 1 mm/faccia, margine parete 2 mm, 64.649,23 mm³ sottratti. Il piano Z=-19,4243 mm apre il vano sopra l'inviluppo. La forma esterna è intenzionalmente grande: non è un contenitore alleggerito ottimizzato, ma una verifica d'integrazione. Quattro GLB, due STL e uno STEP reimportati. Preview CPU delle mesh esportate e texture base-color campionata; non screenshot del browser.

## Residui e sicurezza

Non sono implementati ancoraggio CAD/mesh, appoggi automatici, inserimento in un guscio già cavo, arresti, coperchi con viti, guarnizioni, interfacce idrauliche, cablaggi passanti, verifica di sequenza di montaggio o simulazione strutturale. Il piano è geometrico, non una prova di accessibilità reale. Non vengono certificati resistenza, tenuta, dissipazione, compatibilità elettrica o stampabilità. Necessaria prova fisica. Il vecchio motore idraulico e tutti i residui Tripo/texture, griglie, gyroid e giunti restano indipendenti. Nessuna chiamata o spesa remota. Build Vite, SQLModel reale, browser e test integrali restano aperti.
