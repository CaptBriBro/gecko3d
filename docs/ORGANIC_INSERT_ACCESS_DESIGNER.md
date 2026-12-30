# Organic Insert & Access Designer — v2.21-dev.8.7

## Scopo
Incremento locale del pannello Organic Seal & Insert: predisposizione di fissaggi a vite per inserti removibili in gusci già cavi, e sportelli removibili su aperture esistenti con bordo superiore planare. Non crea nuove aperture in pareti curve e non invoca provider remoti.

## Inserto a guide ancorabile
`forma.services.organic_insert.InsertRecipe` accetta il nuovo campo facoltativo `anchors: InsertAnchors`. Se assente o `null`, la geometria precedente resta invariata. Gli snapshot approvati in versioni precedenti devono essere ricalcolati perché la ricetta canonica contiene ora il nuovo campo.

- `center_xy_mm`, `floor_z_mm`, `size_mm`, `plate_mm`, `rail_height_mm`, `rail_width_mm`, `clearance_mm`: come nella dev.8.4. Servono un fondo planare che copra l'intera impronta e un percorso verticale libero; coordinate locali mesh in millimetri.
- `anchors.xy_mm`: 2–12 posizioni delle viti, **relative al centro dell'inserto**, non all'origine mesh.
- `pilot_mm`: diametro pilota 0,8–10 mm; `pilot_depth_mm`: profondità 1–30 mm e almeno pari al diametro pilota.
- `clearance_mm` del blocco anchors: diametro passante CAD maggiore del pilota, diverso dal gioco laterale dell'inserto.
- `head_diameter_mm`, `head_height_mm`: inviluppo nominale della testa, che deve rientrare fra le guide ed entro la loro altezza; non sono generate viti o filettature.
- `land_mm`: margine conservativo di materiale attorno ai piloti e all'impronta delle teste.

Restano obbligatori i controlli preesistenti di copertura del fondo, orientamento, winding e percorso di montaggio. Il motore condiviso dei piloti planari accetta ora normale +Z oltre al precedente -Z. Ricostruisce la sola patch complanare e scava verso l'interno; rifiuta materiale insufficiente o cavità vicine, controlla il bilancio di volume del poligono a 64 lati e sonda i piloti e il fondo cieco. L'intera patch ricostruita assume materiale neutro, gli altri triangoli attivi, UV e materiali rimangono inalterati. I fori nell'inserto sono cilindri CAD esatti con controllo volume e ostruzione. L'inviluppo della testa è verificato in quota contro il CAD. Non sono certificati serraggio, resistenza all'estrazione, spazio per gli utensili, filettatura, scelta della ferramenta o spazio per l'elettronica installata. Rimane il gioco nominale di 0,05 mm dal fondo, non un contatto o precarico fisico. `anchored=false` è volutamente conservato; `fastening_geometry_verified=true` indica soltanto la predisposizione geometrica.

## Sportello per apertura esistente
`forma.services.organic_access.AccessRecipe`:
- `center_xy_mm`: punto che seleziona un solo contorno interno della patch +Z superiore, anche centro della piastra.
- `rim_z_mm`: quota effettiva del bordo superiore planare in mm locali.
- `size_mm`: dimensioni piastra rettangolare 10–300 mm; `plate_mm`: spessore 1–15 mm.
- `overlap_mm`: sovrapposizione minima attorno al poligono dell'apertura reale, 1–20 mm. Nessuna guarnizione generata.
- `anchors`: stesso schema precedente, relativo al centro della piastra. Posizioni anche asimmetriche; testa e margine devono rientrare sia nella piastra sia nel materiale effettivo del bordo.

Il motore unisce i triangoli complanari in poligoni, seleziona il contorno interno esistente, verifica la copertura con sovrapposizione richiesta e che la piastra non sporga dal bordo effettivo o copra altre aperture. Rifiuta contorni assenti/ambigui, piano non superiore, margini insufficienti, fori fuori materiale o profondità eccessive. Sonda winding al centro dell'apertura. Verifica la rimozione verticale della piastra nel caso conservativo del piano superiore, con viti rimosse. Non prova l'accessibilità con mani/utensili a un componente sottostante, non è un coperchio a tenuta o in pressione, non è un taglio nuovo su un corpo chiuso. Gioco nominale piastra 0,05 mm. Sorgente GLB statico e autosufficiente, trasformazioni rigide e limiti del motore Mesh Editing, originale immutato.

## Uso e API
Workbench Organic: selezionare il corpo già aperto, scegliere **Guarnizioni, inserti e sportelli removibili**. Per l'inserto premere **Aggiungi fissaggi inserto (esempio)** e adattare la ricetta JSON; per lo sportello scegliere **Sportello per apertura esistente**. Calcolare lo studio, visualizzare se desiderato l'anteprima, approvare ed esportare. La sorgente non viene sovrascritta o sostituita automaticamente. Per operazioni successive importare `anchored-shell.glb` del kit inserto con la stessa scala, quindi calcolare lo sportello sul derivato. Conservare il CAD dell'inserto dal primo kit. Ricalcolare l'approvazione per ogni sorgente/ricetta.

API multipart esistente `POST /organic/seal-insert`: `project_id`, `asset_id`, `recipe_json`, `kind=seal|insert|access`, `action=study|preview|export`, `snapshot`, `confirmed`. `access` è nuovo. Hash sorgente, scala e ricetta normalizzata sono vincolati allo snapshot; export richiede consenso esplicito. L'anteprima è un GLB di riferimenti non stampabile. Verificare sempre componenti, ingombri, accessibilità.

```python
from pathlib import Path
from forma.services.organic_insert import InsertRecipe, study_insert, export_insert
from forma.services.organic_access import AccessRecipe, study_access, export_access
from io import BytesIO
from zipfile import ZipFile
source = Path('examples/organic-seal-demo/insert-source.glb').read_bytes()
r = InsertRecipe(floor_z_mm=-51.07566541587857,size_mm=(30,15),
                 anchors={'xy_mm':[[-8,0],[8,0]],'pilot_depth_mm':4})
report = study_insert(source,70,r)
# Only after review:
kit = export_insert(source,70,r,report['snapshot'],True)
with ZipFile(BytesIO(kit)) as z:
    body = z.read('anchored-shell.glb')
a = AccessRecipe(rim_z_mm=-19.42433476448059,size_mm=(100,70),
                 anchors={'xy_mm':[[-44,0],[44,0],[0,-29],[0,29]],'pilot_depth_mm':4})
report = study_access(body,70,a)
Path('access-kit.zip').write_bytes(export_access(body,70,a,report['snapshot'],True))
```

## File esportati
Kit inserto: `support-insert.step/stl`, se presenti i fissaggi `anchored-shell.glb/stl`, `REFERENCE-only.glb`, ricetta e rapporto. Kit sportello: `service-cover.step/stl`, `access-shell.glb/stl`, `REFERENCE-only.glb`, ricetta e rapporto. STEP/STL reimportati e verificati per validità, orientamento e volume secondo il formato. I corpi organici sono mesh STL, non convertiti a STEP esatto. Parti CAD indipendenti in mm locali. UV conservate sulle superfici non lavorate; patch forate neutre. Non stampare i file REFERENCE.

Demo `examples/organic-access-demo/generate.py`: corpo aperto reale dev.8, riutilizzato da dev.8.4, scala 70 mm/unità. Lo sportello parte dal derivato con i due piloti dell'inserto, mantenendo tutti e sei i fori. Volume di intersezione CAD fra inserto e sportello nullo; sonde winding su tutti i sei piloti verificano che i fondi restino pieni. Inserto 30×15×7 mm, volume 1767,8301 mm³; due piloti Ø2,4×4 mm, asportazione 36,1330 mm³. Sportello 100×70×3 mm, apertura esistente 2010,7792 mm², quattro piloti Ø2,4×4 mm, asportazione 72,2661 mm³; volume piastra CAD 20903,4903 mm³. Tutti i sei passanti delle piastre Ø3,2 mm. Totale asportazione aggiuntiva ~108,3991 mm³. Entrambi i kit, un riferimento combinato non stampabile e una sezione reale sono reimportati. Rendering CPU dei modelli esportati, non screenshot del browser. Esempio nominale, senza componenti ECAD effettivamente fissati all'inserto. Non è il precedente assemblaggio fluidico; non dedurre che i fori siano verificati su quello.

## Residui
Cerniera/ponte con guarnizione e porte, orientamento libero dei giunti, apertura di nuove finestre in superfici curve, ritenzione reale e dimensionamento hardware, integrazione sportello con elettronica e circuiti idraulici, prove fisiche. Prossimo incremento dev.8.8, poi dev.9 manufacturing/TPMS mantenendo il backlog. Nessuna certificazione di tenuta, resistenza, montabilità o vita a fatica. Vite/browser, SQLModel reale, ngspice e Tripo MCP live restano da verificare. Nessun credito remoto.
