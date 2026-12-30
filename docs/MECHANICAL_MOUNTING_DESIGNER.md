# Mechanical Mounting Designer — v2.21.0-dev.8.1

## Ripristino della base cumulativa

La base è l'archivio dev.8 fornito dall'utente, verificato con CRC e 2.835 file. Il precedente pacchetto incrementale autonomo è stato recuperato e integrato senza eliminare i file della base. Il generatore CAD indipendente è in `forma.cad.organic_mounting`; il collegamento a cavità, CAD ed ECAD è in `forma.services.organic_mounting`. Non è stata usata la vecchia dev.3 v2.20 come base. Nessuna chiamata a Tripo.

## Cartuccia indipendente B-rep

`CartridgeRecipe`: dimensioni esterne corpo `width_mm`, `depth_mm`, `height_mm`, fondo e pareti `floor_mm`, `wall_mm`, raggio angoli verticali `corner_mm`. Coperchio `lid_mm`; labbro di centraggio `lip_depth_mm` (zero = assente), `lip_wall_mm`, `fit_clearance_mm` gioco per lato. Coordinate XY relative al centro del corpo; fondo esterno Z=0, piano di giunzione Z=height_mm. Il kernel o le validazioni rifiutano quote incompatibili.

`screw_xy_mm`: 2–12 posizioni indipendenti. Diametro torretta `boss_diameter_mm`, foro cieco nel corpo `screw_pilot_mm`, profondità `screw_depth_mm`; passaggio nel coperchio `screw_clearance_mm`, lamatura `head_diameter_mm`, `head_depth_mm` (entrambi zero per disabilitarla). I piloti non sono filettati; scegliere le viti in funzione del materiale e del processo. Torrette ancorate al fondo della cartuccia. `posts`: 0–24 distanziali con posizione XY, diametro, altezza, diametro pilota e profondità individuali (`MountPost`); entrambi i parametri del pilota a zero per post pieno. Le posizioni non derivano automaticamente dai fori di una PCB reale.

`frame_opening_mm`: null per coperchio pieno, altrimenti coppia larghezza/profondità apertura. `panel_overlap_mm`, `panel_thickness_mm`, `panel_clearance_mm`: appoggio sulla cornice, spessore e gioco per lato. Il pannello è separato, poggia nell'incasso dall'alto e **non è trattenuto** da clip o seconda cornice. Nessuna guarnizione. Controllare fissaggio del pannello prima di ogni utilizzo.

```python
from forma.cad.organic_mounting import CartridgeRecipe, MountPost, build_cartridge, export_cartridge
from pathlib import Path
r = CartridgeRecipe(frame_opening_mm=(48,25))
kit = build_cartridge(r)  # solidi CAD body, lid, panel e rapporto
Path('cartridge.zip').write_bytes(export_cartridge(r))
```

Il kit contiene STEP/STL delle parti separate in millimetri, ricetta e rapporto. Controlli effettivi: solidi validi e singoli, intersezione corpo/coperchio/pannello, sonde passaggio viti, interferenza distanziali/labbro, separazione fissaggi, reimportazione STEP/STL con confronto volume. `check_enclosure_fit` confronta soltanto l'inviluppo nominale del precedente vano dev.8; nel demo è stato ricalcolato dal report dev.8 realmente recuperato. La cartuccia standard 80×55×27 mm non entra nel vecchio vano 71,62×28,08×32,15 mm: serve rigenerare il vano dal genitore pieno.

## Sede organica e appoggi integrali

`MountingRequest` include `cartridge`, `center_mm` (centro dell'intero assemblato cartuccia in mm locali mesh), `angle_deg` (rotazione Z locale), `installation_clearance_mm` gioco per lato (0,5–15), `organic_wall_mm` margine dalla superficie (controllo conservativo AABB). La sorgente deve essere una mesh statica chiusa, orientata, positiva e a superficie connessa, con trasformazione rigida: utilizzare il modello pieno **prima** delle cavità sigillate. Il motore ricava il vano dal corpo organico, preservando primitive, UV e buffer esterni, e separa corpo/coperchio con piano Z nella parte alta del gioco. Non è conversione B-rep dell'intera forma; le superfici interne e di taglio sono neutre. Il piano non garantisce di preservare funzioni di fori passanti preesistenti. Non si aggiungono materiale o supporti a un vuoto già esistente.

`anchor_height_mm` positivo e `anchors` dichiarati insieme, fino a 12 ancoraggi `MountingAnchor`. Ogni ancoraggio: `xy_mm` nel frame cartuccia, `diameter_mm`, `pilot_mm`, `pilot_depth_mm`, `clearance_mm` del passaggio nel fondo, `head_diameter_mm`, `head_height_mm` per riserva ingombro della testa. Il motore lascia materiale integrale nel fondo organico (post cilindrico), genera pilota cieco e foro passante corrispondente nel fondo cartuccia. L'altezza del post è comune; deve lasciare margine sotto il pilota. La sommità nominale del post coincide con il fondo esterno della cartuccia. Le sonde winding controllano la cavità, l'anello di materiale, la profondità cieca e la quota di sommità sul GLB effettivo; le sonde CAD verificano il passaggio, l'appoggio e l'ingombro della testa. Vengono respinti fori sovrapposti, troppo vicini alle pareti o a torrette/distanziali e interferenze con la testa dichiarata. Con appoggi, altezza sede = altezza assemblato + altezza appoggi + gioco superiore; senza appoggi, altezza assemblato + due giochi. Il report `anchor_geometry_verified` significa solo controlli geometrici nominali, non prova del fissaggio fisico. `organic_attachment_verified` rimane false: hardware, resistenza, filettatura e accesso utensili non verificati.

## Elettronica opzionale

Dichiarare `electronics` come `OrganicEnclosureRequest` esistente (progetto, ricetta HybridRecipe, impostazioni spaziali, eventuali ID CAD) e `electronics_center_mm` come centro dell'inviluppo dell'assemblaggio nel riferimento **cartuccia**, XY centrato e fondo Z=0. Il backend ricalcola lo studio spaziale dev.8, rifiuta cablaggi incompleti, corpi non modellati e riferimenti CAD invalidi. Per riusare i controlli dev.8, calcola anche una cavità di studio senza split centrata nella sede organica; questa condizione conservativa può respingere un layout altrimenti possibile. Le pose precedenti del vano sono sostituite; i riferimenti CAD scelti sono mantenuti.

Gli ingombri ECAD e CAD (AABB, incluso ciascun cablaggio) sono traslati nel frame cartuccia, controllati contro limiti interni, solidi effettivi di corpo/coperchio/pannello e riserve per teste degli ancoraggi mediante intersezioni CAD. Il report `nominal_envelopes_clear` indica che tali verifiche statiche sono passate; non prova l'installazione, l'appoggio di ogni PCB su un distanziale, l'accesso a connettori, la posa fisica dei cavi, il serraggio o la dissipazione. I cavi nell'overlay sono approssimati; l'elettronica è rappresentata da inviluppi, i CAD selezionati da tessellazioni. Non esporta i CAD elettronici come pezzi della cartuccia; sono riferimenti nell'overlay. L'assemblaggio non si aggiorna automaticamente quando cambia il progetto.

## Flusso e API

Workbench Organic: selezionare un asset con scala nota, pannello Cartuccia meccanica e appoggi organici. Due modalità: cartuccia indipendente (esporta ZIP), oppure sede organica. Editare JSON, importare ricetta completa, cartuccia o richiesta Organic Enclosure; l'elettronica nella GUI viene ricostruita sul progetto corrente. Impostare dimensioni, centro, angolo, giochi e appoggi, calcolare studio, visualizzare anteprima, approvare esplicitamente, archiviare derivato o esportare il kit. La GUI invalida lo studio se cambiano progetto, asset o ricetta; il backend controlla il fingerprint SHA-256 di sorgente, scala e ricetta completa e ricalcola la geometria. Il progetto nel payload è uno snapshot client, non una transazione DB. Le azioni esistenti dev.8 rimangono inalterate.

- `POST /organic/cartridge-kit`: form `project_id`, `recipe_json` (CartridgeRecipe). ZIP.
- `POST /organic/mounting`: form `project_id`, `asset_id`, `recipe_json` (MountingRequest), `action=study|preview|apply|export`, `snapshot`, `confirmed`. Study report; preview GLB non stampabile; apply archivia vano completo e mantiene parent_id; export ZIP con parti separate. Si controlla l'ID del progetto elettronico se presente.

```python
from pathlib import Path
from forma.services.organic_mounting import MountingRequest, study_mounting, preview_mounting, export_mounting
p = Path('examples/organic-mounting-demo')
req = MountingRequest.model_validate_json((p/'integrated'/'recipe.json').read_text())
src = (p/'original.glb').read_bytes()
scale = 110  # scala dell'esempio, non valore universale
report = study_mounting(src, scale, req)
Path('reference.glb').write_bytes(preview_mounting(src, scale, req))
# Solo dopo approvazione esplicita:
Path('integrated.zip').write_bytes(export_mounting(src, scale, req, report['snapshot'], confirmed=True))
```

## Kit e demo effettivi

`examples/organic-mounting-demo/generate.py` genera e reimporta le due cartucce standalone e il kit integrato con elettronica reale del progetto dimostrativo dev.8, poi crea una sezione dimostrativa passante per i due piloti. `render.py` crea il rendering delle cartucce; `render_integrated.py` usa triangoli GLB/STL e z-buffer CPU, non screenshot del browser. Da root eseguire `PYTHONPATH=backend python examples/organic-mounting-demo/generate.py`, poi i due script render.

Esempio integrato: cartuccia 94×58×48 mm, sede 96×60×54 mm, rotazione 15°, appoggi 2 di Ø7 mm e alti 5 mm, piloti Ø2,6×3 mm, passaggio fondo Ø3,4, quattro torrette coperchio e quattro distanziali interni. 4 supporti elettronici, 3 corpi, 3 cavi, 1 riferimento CAD (11 elementi) con inviluppo 69,62×26,08×30,15 mm. Margine organico richiesto 2 mm. Forma deliberatamente grande (scala 110 mm/unità); non ottimizzata per massa o volume. Rimozione circa 310.687,20 mm³. La sezione organica di apertura è Z=-30,5 mm. Sede e guscio ricavati dal genitore originale, non dalla cavità precedente troppo piccola.

- `organic-pocket.glb`: vano sigillato derivato, ricetta/fingerprint negli extras, texture esterna conservata.
- `organic-body.glb/stl`, `organic-lid.glb/stl`: metà separate.
- `cartridge-body`, `cartridge-lid`, `cartridge-panel`: STEP/STL trasformati nelle stesse coordinate locali organiche (mm); il corpo comprende i due passaggi fondo; nessun componente elettronico incorporato nelle parti stampabili.
- `REFERENCE-only.glb`: solo visualizzazione, corpo con cartuccia aperta ed elettronica nominale; non usare per stampa o lavorazioni successive.
- `anchor-section.glb`: sezione dimostrativa nel folder demo, non parte del kit funzionale.
- `recipe.json`, `report.json`, `verification.json`: parametri, studi e controlli. STEP/STL reimportati prima dell'export; i GLB demo sono stati reimportati. Per stampare, disporre separatamente i pezzi sul piano e verificarli nel slicer.

## Residui e condizioni di utilizzo

Restano: ritenzione del pannello e del coperchio organico esterno, filettature/inserto/vite commerciale, supporti in gusci già cavi, appoggi automatici derivati da fori reali PCB, giunti orientabili ancorati alle superfici e accessi/tubazioni nello stesso assemblaggio, guarnizioni, prova di montaggio, carichi, tenuta, dissipazione, stampabilità, riduzione di materiale. Nessuna certificazione di sicurezza. Il controllo nominale non prova la resistenza di un supporto. Per acqua ed elettronica servono isolamento e prove fisiche indipendenti prima di alimentare. Vite non installato, GUI non collaudata nel browser, SQLModel reale assente; test mirati con shim esterno. Tripo live e ngspice live non collaudati. Conservati tutti i residui storici. Prossimo incremento dev.8.2 per ancoraggi dei giunti, chiusure esterne e integrazione idraulica; poi dev.9 Print & Manufacturing, gyroid/TPMS.
