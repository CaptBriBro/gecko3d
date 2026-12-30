# Mesh Editor — taglio planare e riparazione (v2.21.0-dev.2.1)

## Obiettivo
Operazioni locali, offline e non distruttive sui GLB statici importati da Tripo o da file locali. Conservare il genitore e l'hash originale; archiviare ogni lavorazione come asset `processed` con la scala e il riferimento al genitore. Non convertire la mesh in B-rep; nessuna chiamata MCP in queste operazioni. La segmentazione locale e il percorso remoto MCP delle release precedenti rimangono disponibili.

## Interfaccia
Organic & Tripo: scegliere un asset e visualizzarlo con texture. Se contiene più mesh attive, isolare prima una parte. Nel pannello Taglio planare e riparazione, Analizza topologia restituisce numero di triangoli, vertici geometrici usati, bordi aperti, spigoli non-manifold, orientamento incoerente, degeneri, duplicati e volume orientato nelle unità locali al cubo. Il volume di una superficie aperta non è un volume fisico. La chiusura sugli spigoli è un controllo topologico limitato, non prova di solido valido.

Piano `n·p = offset`: n è normalizzata dal backend; offset e coordinate sono nel riferimento **locale della mesh**, prima delle trasformazioni del nodo e della scala mm/unità. Esempio: normale (0,0,1), offset 0.013 taglia il modello dimostrativo. Per una mesh senza trasformazioni, offset 0.013 con 30 mm/unità equivale a 0.39 mm. Se il piano passa troppo vicino a un vertice o non attraversa la superficie, spostarlo leggermente. Il motore calcola entrambi i lati, ma la route archivia solo il lato scelto. Per ottenere l'altro selezionare nuovamente il genitore, mantenere il piano, scegliere il lato opposto. È possibile ripetere i tagli sul derivato.

Chiudi bordi planari: chiude contorni orientati semplici complanari. Può chiudere un foro che si desiderava lasciare aperto; perciò l'operazione è esplicita, produce un derivato, e non modifica il genitore. Non riempie automaticamente tagli di segmentazione non planari. Contorni ramificati, intersecanti, difetti di orientamento o triangoli degeneri/duplicati vengono rifiutati.

## Python
```python
from forma.services.mesh_editing import CutPlane, analyze_glb, cut_glb, repair_glb
from pathlib import Path
original = Path('original.glb').read_bytes()
print(analyze_glb(original))
a, b, report = cut_glb(original, CutPlane(normal=(0, 0, 1), offset=0.013))
Path('positive.glb').write_bytes(a)
Path('negative.glb').write_bytes(b)
# Su un asset con contorni aperti complanari:
# fixed, repair_report = repair_glb(open_glb)
```

Route POST multipart `/organic/analyze-mesh`, `/organic/cut`, `/organic/repair-planar`, con `project_id` e `asset_id`. Cut riceve `nx,ny,nz,offset,side` (`positive` o `negative`). Restituisce asset, report di entrambe le metà, lato archiviato. Repair restituisce asset e report prima/dopo. Accesso mediante archivio del progetto esistente. Report restituiti alla GUI; non è ancora una timeline parametrica persistente. Le tre route riusano OrganicArchive; nessun invio al provider.

## Geometria e texture
- Clipping triangoli contro semispazio; intersezioni calcolate con ordinamento canonico degli estremi per saldare geometricamente le seam senza fondere UV. Interpolazione lineare UV, colori, normali/tangenti (normalizzazione vettori e rifiuto handedness discordante); attributi originali e buffer mantenuti nel GLB. Conservazione dei materiali e immagini incorporate originali. Le nuove facce hanno materiale neutro separato, non UV generata. Il rendering PBR reale non è collaudato.
- Exact weld delle coordinate FLOAT32 per topologia; conteggio spigoli, orientamento e volume orientato. Contorni estratti dai bordi orientati, proiettati sul piano, classificati per annidamento; triangolazione Delaunay vincolata Shapely >= 2.1 / GEOS >= 3.10 (Shapely era già dipendenza, minimo aggiornato). Fori interni preservati nella triangolazione. Verifica chiusura degli spigoli delle due metà e bilancio volume entro 1e-5 relativo (o tolleranza cubica). Se non riesce, nessun asset archiviato.
- Una scena ad albero, una mesh attiva (anche più primitive/materiali), GLB statico standard non compresso, max 100.000 triangoli e 600.000 vertici processati; max 128 contorni, 4096 vertici per contorno, 16384 spigoli totali di contorno; vincoli archive 64 MiB/asset e 8 MiB JSON. Attributi FLOAT non sparsi POSITION/NORMAL/TANGENT/TEXCOORD_0/1/COLOR_0. No skin, animazioni, morph, estensioni, Draco, attributi quantizzati o personalizzati. Limiti conservativi, nessuna approssimazione nascosta quando fallisce.
- Non controlla tutte le autointersezioni, orientamento di singole shell disgiunte, manifold ai vertici, spessori, continuità volumetrica, accessibilità o stampabilità. Non crea offset interni o gusci; non ripara buchi curvi o triangoli difettosi. STL di esempio prodotti con Trimesh (strumento demo opzionale), non export generalizzato nell'API. GLB contiene anche buffer originali non più referenziati, quindi può crescere.

## Demo riproducibile
Con dipendenze backend installate e, solo per generazione/preview demo, Trimesh, Pillow e Matplotlib:
```bash
PYTHONPATH=backend python examples/mesh-planar-edit-demo/generate.py
PYTHONPATH=backend python examples/mesh-planar-edit-demo/render.py
```
GLB sintetico precedente: 5.640 triangoli, texture 1024×512. Taglio a z=0.013, lato positivo 2.998 triangoli, negativo 3.118; 118 facce cap per lato, zero bordi aperti. Rimuovendo il cap positivo: 120 spigoli aperti; repair chiude con 118 nuove facce. Tre STL dimostrativi con scala dichiarata 30 mm/unità, reimportati indipendentemente. Nessun STEP, B-rep o prova fisica. `report.json` contiene misure e verifiche effettive.

## Prossimo
Skeleton & Rigging Designer: scheletro locale editabile e importazione rig remoto, pivot e gerarchia, collegamenti rigidi per parti segmentate, mantenendo skin deformabile distinta dai giunti fisici. Conservare residui: segmentazione semantica locale, misure/spessori, riparazione volumetrica, tessitura nuove superfici, OAuth MCP live e collegamento GUI. Gusci, camere e fluidica seguono nelle fasi dev.5–8.
