# Organic Joint Attachment Designer — v2.21-dev.8.3

## Obiettivo
Montare una cerniera CAD esterna sulle due metà di un involucro organico contenente la cartuccia dev.8.1. Opzionalmente aggiungere un ponte di chiusura removibile con due viti nominali. Il nuovo servizio non fonde la cerniera nel materiale: crea i fori nel guscio, fornisce adattatori separati e allinea i passaggi. La ferramenta reale, il serraggio e la ritenzione non sono verificati. Non si tratta di una cerniera già collaudata o di una chiusura impermeabile.

## Ricetta, coordinate e limiti
`AnchoredHingeRequest` contiene `mounting` (MountingRequest dev.8.1), `face_x_mm`, `hinge_y_mm`, `dimensions` (HingeSpec), `pilot_mm`, `pilot_depth_mm`, `pad_width_mm`, `land_mm`, `barrel_gap_mm`, `opening_deg` (0–90°), `bridge` (opzionale). Coordinate locali mesh in mm; nessun cambio implicito d'asse. La sorgente deve essere piena, chiusa, a superficie connessa, prima delle cavità, con una mesh statica e trasformazione rigida. Verificare mm/unità. Il fianco viene ottenuto con un taglio piano +X, mantenendo x<=face_x_mm; deve rimanere un unico corpo e almeno il 65% del volume del sorgente. Questo limite non è un'ottimizzazione di forma o una garanzia strutturale. La texture e le UV sulle superfici non lavorate sono conservate, mentre il fianco piano, i cap e i nuovi piloti sono neutri. L'originale non cambia. Per ora un solo fianco +X e una cerniera, asse parallelo a Y locale. Non usare questa lavorazione su un derivato con camere già aperte o chiuse, né su un derivato dev.8.2: occorre rigenerare dalla sorgente piena con la ricetta mounting. Le sedi per magneti/perni e le clip dev.8.2 non vengono combinate automaticamente.

`HingeSpec` mantiene diametro perno, gioco radiale/assiale, spessore barilotto, lunghezza delle nocche e delle foglie, spessore foglia, diametro foro di montaggio. Il nuovo supporto aggiunge due adattatori rettangolari con fori passanti coassiali con le foglie. Il barilotto rimane esterno al fianco piano di almeno `barrel_gap_mm` nominale; l'asse ha quota Z pari alla separazione della cartuccia. Le foglie utilizzano un foro di montaggio ciascuna. I nuovi piloti devono essere più piccoli dei passaggi, con materiale sufficiente lateralmente e in profondità. I piloti mesh hanno contorno a 64 lati, diametro nominale sul cerchio circoscritto, non filettatura. Le viti reali, il tipo di filetto, la lunghezza, il serraggio, il materiale e la ritenzione del perno vanno selezionati e verificati a parte.

`ClosureBridgeSpec` opzionale: `y_mm` nel frame mesh, `half_spacing_mm` (distanza asse vite dal piano di separazione, uguale sopra/sotto), `width_mm`, `thickness_mm`, `clearance_mm` passaggio vite, `pilot_mm`, `pilot_depth_mm`. La piastra attraversa la giunzione del guscio, ha un foro passante per metà e due piloti nel guscio. Il backend controlla distanza dalla cerniera, passaggio libero, collisione CAD in posa chiusa, materiale e area di appoggio. La piastra è progettata per essere rimossa con le viti prima di aprire il guscio, non è uno sgancio rapido o una serratura certificata. Non fa parte delle pose in apertura. Non è integrata alcuna guarnizione.

## Algoritmo
1. Taglia la sorgente con il piano X, conserva il lato negativo; verifica volume e componente unica.
2. Ricalcola l'intero mounting (cartuccia, appoggi, inviluppi ECAD e CAD), sottrae il vano con i controlli preesistenti e separa corpo/coperchio.
3. Individua i triangoli complanari al fianco +X su ciascuna metà, verifica che il quadrato di appoggio espanso dal margine sia contenuto nella regione materiale piana. Rimuove la sola triangolazione piana. Esclude conservativamente gli AABB dei triangoli non complanari dall'inviluppo del foro espanso; verifica winding materiale. Inserisce il contorno circolare poligonale e rigenera il cap con constrained Delaunay, poi parete e fondo ciechi. Verifica topologia, orientamento, volume asportato rispetto al poligono analitico. Il resto della superficie mantiene i suoi attributi. Il controllo può rifiutare soluzioni geometricamente possibili; non certifica l'assenza globale di autointersezioni.
4. Costruisce i solidi B-rep cerniera, perno, adattatori, eventuale ponte. Controlla interferenze volumetriche CAD in pose fino a 90°, intervallo massimo 15°. Confronta gli AABB dei componenti con i semispazi conservativi del corpo e del coperchio, anche nel frame ruotato del coperchio. Per il guscio idealizzato nel frame della cerniera, la metà fissa sta a x<=0, y<=-stand e la mobile a x>=0, y<=-stand; una rotazione positiva fino a 90° porta la metà mobile nel semispazio x>=0. Questo evita la sovrapposizione volumetrica nominale delle due metà; non è una simulazione continua di tutti gli hardware, cablaggi o deformazioni.
5. Produce un fingerprint SHA-256 su sorgente, scala e ricetta; richiede revisione esplicita e ricalcolo prima di esportare. La route non modifica l'asset né il progetto; le metà restano file indipendenti. L'elettronica della ricetta è uno snapshot ricalcolato, non una transazione DB.

## Python e API
```python
from pathlib import Path
from forma.services.organic_mounting import MountingRequest
from forma.services.organic_hinge import (
    AnchoredHingeRequest, ClosureBridgeSpec,
    study_hinge_attachment, preview_hinge_attachment, export_hinge_attachment,
)
p = Path('examples/organic-mounting-demo')
src = (p/'original.glb').read_bytes()
m = MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text())
r = AnchoredHingeRequest(mounting=m, face_x_mm=65, hinge_y_mm=0,
    pilot_mm=2.4, pilot_depth_mm=5, opening_deg=90,
    bridge=ClosureBridgeSpec(y_mm=32))
report = study_hinge_attachment(src, 110, r)
Path('reference.glb').write_bytes(preview_hinge_attachment(src, 110, r))
# Solo dopo revisione del rapporto e del modello:
Path('hinge-kit.zip').write_bytes(export_hinge_attachment(src, 110, r, report['snapshot'], True))
```
POST `/organic/hinge-attachment`, multipart `project_id`, `asset_id`, `recipe_json`, `action=study|preview|export`, `snapshot` e `confirmed` obbligatori per export. Nel workbench Organic, pannello Cerniera ancorata su fianco piano: importare ricetta mounting o hinge, modificare JSON, calcolare studio, vedere anteprima, approvare taglio e ricetta, esportare. Il progetto ECAD corrente sostituisce lo snapshot precedente nel pannello prima del ricalcolo. Non ancora editing diretto 3D o posa dinamica nel browser. Nessuna chiamata a Tripo.

## Kit e demo
`organic-body/lid.glb` e `.stl` (due parti con quattro piloti nella demo), `hinge/` (fixed, moving, pin, adapter-fixed, adapter-moving e closure-bridge opzionale, STEP/STL), `cartridge/` (corpo, coperchio, pannello se presente, STEP/STL) tutti in mm locali per STEP/STL. `REFERENCE-only.glb` mostra il corpo senza coperchio, con ingombri ECAD e CAD posizionati: **non stampabile**. `report.json`, `recipe.json`, README. Reimportazione di ogni STEP e STL con controllo validità, singolo corpo, volume; GLB demo reimportati. `PYTHONPATH=backend python examples/organic-hinge-demo/generate.py` genera il kit; `python examples/organic-hinge-demo/render.py` crea il rendering CPU da geometrie effettive, con posa di apertura 90° e ponte rimosso. I riferimenti elettronici sono nominali e le viti assenti.

Esempio: scala 110 mm/unità, fianco X=65 mm, split Z=-30,5 mm, asse (70,75; 0; -30,5) mm. Cartuccia 94×58×48 mm con 11 riferimenti ECAD/CAD, sede 96×60×54 mm. Cerniera Ø5 mm perno, gioco radiale 0,25 mm, 2 piloti Ø2,4×5 mm. Ponte 8×28×3 mm, passaggi Ø3,4 mm, 2 piloti Ø2,6×5 mm. Il taglio del fianco asporta 536.130,84 mm³; i quattro piloti 98,174 mm³ aggiuntivi. Il taglio è visibilmente esteso, non ottimizzato. La forma demo è volutamente grande rispetto all'assemblaggio e non implica idoneità strutturale.

## Residui
Servono prove fisiche, scelta e ritenzione di viti/perno, apertura continua con tutti gli accessori, carichi, fatica, tenuta, dissipazione, stampabilità, accessi utensili. Dev.8.4: guarnizioni e sedi, supporti in gusci già cavi, collegamento idraulico/ECAD, integrazione clip e precedenti sedi, ancoraggio di altri giunti e scelta orientabile del fianco. Conservare tutti i moduli precedenti. Vite/browser, SQLModel reale, MCP live e regressione integrale aperti.
