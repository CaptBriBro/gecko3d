# Organic Closure & Panel Retention Designer — v2.21-dev.8.2

## Chiusura del guscio organico: sedi contrapposte

Il servizio `forma.services.organic_closure` estende il flusso Mechanical Mounting dev.8.1 senza riscrivere i motori precedenti. Si parte dalla **sorgente piena originale**, non dall'asset già svuotato. Il backend ricalcola la cartuccia, i suoi eventuali appoggi organici e lo studio ECAD/CAD, costruisce il vano sigillato e aggiunge sedi cilindriche sigillate che attraversano il piano di separazione Z. Il taglio successivo apre ogni cilindro su entrambe le metà, lasciando i fondi ciechi. Il modello completo archiviato conserva la texture e le primitive esterne del sorgente; le sezioni conservano gli UV esterni interpolati e le facce di taglio sono neutre.

`ClosureRequest` contiene `mounting` (MountingRequest dev.8.1), `seats` (2–12 ClosureSeat), `land_mm` (margine di materiale richiesto, 1–20 mm). Ogni sede comprende `xy_mm` nel frame XY della cartuccia, `kind=pin|magnet`, diametro nominale hardware `diameter_mm`, `lower_depth_mm`, `upper_depth_mm`, `radial_clearance_mm` per lato e `axial_clearance_mm`. L'asse è Z locale; il motore applica la rotazione e traslazione della cartuccia. Il diametro della sede è diametro nominale + 2*gioco radiale. Per il perno il modello CAD ha lunghezza pari alla somma delle profondità meno due giochi assiali; per i magneti sono due dischi nominali recessi del gioco assiale rispetto al piano, senza modellare materiale magnetico, adesivo o ritenzione. Un perno libero non trattiene le metà in Z. I magneti sono riferimenti STEP da sostituire con hardware commerciale verificato, **non magneti stampabili**. Non è un sistema di chiusura certificato. Tenere i magneti fuori da zone sensibili a campi magnetici e verificare la compatibilità con componenti elettronici e dispositivi medici.

Il controllo conservativo AABB del motore Cavity verifica i margini da tutte le superfici della sorgente derivata e fra sedi. Le sonde winding sulle due metà verificano apertura, fondo cieco e materiale attorno a quattro direzioni radiali; entrambe devono essere chiuse, orientate, con volume positivo e una sola componente di superficie. Non è una misura continua di spessore né prova di montabilità, tenuta, carichi, forza magnetica o ritenzione assiale. Rifiuta anche configurazioni possibili vicino a superfici inclinate per conservatività. Vincoli precedenti (sorgente statica, scala mm/unità, mesh singola con superficie connessa, trasformazioni rigide, limiti topologici) restano validi. Il motore non modifica direttamente una precedente sede archiviata e non integra sedi in un guscio già cavo.

```python
from pathlib import Path
from forma.services.organic_mounting import MountingRequest
from forma.services.organic_closure import (ClosureRequest, ClosureSeat,
    study_closure, preview_closure, apply_closure, export_closure)
p = Path('examples/organic-mounting-demo')
m = MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text())
r = ClosureRequest(mounting=m, land_mm=2, seats=[
    ClosureSeat(xy_mm=(-65,0), kind='pin'),
    ClosureSeat(xy_mm=(65,0), kind='magnet')])
src = (p/'original.glb').read_bytes()
report = study_closure(src,110,r)
Path('closure-preview.glb').write_bytes(preview_closure(src,110,r))
# Solo dopo revisione esplicita del report:
Path('closure-kit.zip').write_bytes(export_closure(src,110,r,report['snapshot'],True))
```

Il kit include `organic-body.glb/stl`, `organic-lid.glb/stl`, `closed-sockets.glb`, `REFERENCE-only.glb`, ricetta e rapporto, e riferimenti `hardware-reference/` STEP/STL del perno e STEP dei dischi magnetici. STEP/STL sono reimportati e verificati. Il GLB reference non è stampabile. I pezzi della cartuccia restano quelli della dev.8.1: esportarli con il precedente kit usando la stessa ricetta di mounting. Coordinate STL/STEP in mm locali della mesh, non world. Lo snapshot vincola dati, scala e ricetta; le azioni apply/export richiedono conferma esplicita e ricalcolo; l'asset derivato ha parent_id. Il payload progetto è snapshot client, non sincronizzato automaticamente con DB.

## Fermapannelli CAD

`forma.cad.panel_retention.PanelRetentionRecipe` accetta una `CartridgeRecipe` con `frame_opening_mm`, due clip opposte sui bordi ±X della sede pannello. Parametri `clip_width_mm`, `clip_thickness_mm`, `overlap_mm`, `pilot_mm`, `pilot_depth_mm`, `clearance_mm`, `screw_offset_mm` misurato dal bordo del pannello. La cornice viene lavorata con due piloti ciechi e le clip con fori passanti. Controlli B-rep: materiale disponibile nel telaio, compatibilità piloti, assenza di intersezione volumetrica nella posa nominale, interferenza intenzionale con il pannello al sollevamento verticale di 0,2 mm, posizione nominale lontana dalle viti del coperchio. Non è una prova di ritenzione in tutte le direzioni, di accessibilità utensili, filettatura, serraggio o resistenza. Viti non incluse. Le clip sporgono sopra il piano superiore: **non vengono inserite automaticamente nella sede organica dev.8.1** e possono richiedere rigenerazione del vano e controllo della sequenza di montaggio. Il kit esporta corpo, cornice, pannello, clip sinistra e destra, ognuno STEP/STL, più ricetta nel rapporto e note. Reimportazione obbligatoria.

```python
from forma.cad.panel_retention import PanelRetentionRecipe, build_retained_panel, export_retained_panel
r = PanelRetentionRecipe()
parts, report = build_retained_panel(r)
with open('retained-panel.zip','wb') as f:f.write(export_retained_panel(r))
```

## Workbench e API

Pannello OrganicClosurePanel nel workbench Organic, selezionare un asset e modalità. In modalità closure importare la ricetta MountingRequest o ClosureRequest JSON, adattare coordinate e scala, calcolare studio, visualizzare, confermare esplicitamente prima di archiviare/esportare. Il pannello invalida lo studio alla modifica di asset/progetto/ricetta. `POST /organic/closure`, multipart `project_id`, `asset_id`, `recipe_json`, `action=study|preview|apply|export`, `snapshot`, `confirmed`. In modalità panel importare PanelRetentionRecipe e scaricare kit tramite `POST /organic/retained-panel-kit` (`project_id`,`recipe_json`). Le API sono testate; pannello Svelte nei sorgenti, browser non verificato. Nessun provider remoto.

## Demo

`PYTHONPATH=backend python examples/organic-closure-demo/generate.py` e `python examples/organic-closure-demo/render.py`. Sorgente texturizzata dev.8.1, scala 110 mm/unità, cartuccia 94×58×48 mm con undici riferimenti ECAD/CAD; due sedi Ø6,5 mm, profondità 5 mm per lato, perno nominale Ø6×9,4 mm, due dischi nominali Ø6×4,7 mm; margine richiesto 2 mm, piano Z=-30,5 mm. Rimozione aggiuntiva mesh 663,265 mm³. Demo separata cornice 80×55 mm, pannello 52×29 mm, due clip spesse 2 mm, pilota Ø2×1,8 mm. 4 GLB, 8 STEP (inclusi 2 dischi nominali), 8 STL reimportati. `verification.json` e report dei kit registrano volumi. Immagine CPU dei triangoli reali, non screenshot del browser.

## Residui

Dev.8.2 è un primo incremento delle chiusure, non completamento dei giunti. Restano ancoraggi reali delle cerniere/guide e altri giunti alle mesh, viti passanti del guscio esterno, guarnizioni, interfacce idrauliche, verifica fisica e accessi, ritenzione reale del pannello e fissaggio hardware, supporti nei vuoti esistenti, integrazione delle clip nella cartuccia organica e verifiche dinamiche. Non cancellare i residui precedenti. Prossimo incremento dev.8.3: giunti con piastre di fissaggio e verifica di sedi di ancoraggio, accessi e protezione idraulica; poi dev.9 manufacturing e reticoli. Nessuna chiamata a Tripo. Nessuna certificazione di stampabilità, tenuta, pressione, montabilità o resistenza. Build Vite, browser, SQLModel, ngspice e Tripo MCP live restano aperti.
