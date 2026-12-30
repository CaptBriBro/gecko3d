# Internal Cavity Designer — v2.21.0-dev.6

## Scopo
Ricavare più vani CAD definiti in millimetri in un corpo organico statico GLB chiuso, con pareti divisorie, ingombri componenti, distanziali e fori pilota. Il provider Tripo non è necessario e non viene chiamato. Il corpo esterno originale è conservato (primitive, buffer, UV, immagini, materiali, trasformazioni); le facce interne nuove sono neutre e ottenute tessellando solidi CAD di sottrazione. Il modello risultante ha cavità sigillate: il taglio planare separato le rende accessibili, non implica un assemblaggio fattibile.

## Ricetta parametrica
`CavityOptions`: `wall_mm` margine minimo nominale dalla superficie sorgente (anche cavità preesistenti), `partition_mm` separazione minima tra vani della stessa ricetta, `cavities` da 1 a 16 elementi. Ogni `CavitySpec` ha ID univoco, nome, `kind` box/cylinder, `center_mm` centro nominale del componente, `size_mm` ingombro XYZ, `clearance_mm` gioco radiale/laterale e in altezza, `angle_deg` rotazione Z. Per cilindri X=Y (diametro), Z altezza. Assi locali della mesh, non coordinate mondo. Verificare sempre mm/unità.

Per vano rettangolare, `support_height_mm` positivo e `posts` (fino a 16) dichiarati insieme. `xy_mm` posizione relativa al centro, nel frame prima della rotazione, `diameter_mm`, `pilot_mm` e `pilot_depth_mm` (entrambi zero per assenza di foro). Con supporti, il pavimento si trova sotto la faccia inferiore nominale del componente di `support_height_mm`, la sommità dei distanziali coincide con la faccia inferiore nominale; gioco laterale e superiore invariati. Il foro pilota è cieco, non filettato, nominale; non significa che l'hardware reale sia montabile. Verificare posizione, diametro e fori della scheda e accesso utensili.

## Esempio verificato
Da root: `PYTHONPATH=backend python examples/internal-cavity-demo/generate.py`.
La ricetta effettiva è `examples/internal-cavity-demo/recipe.json`, con corpo originale texturizzato a 20 mm/unità, vano PCB 12×15×5 mm, gioco 0,5 mm, due distanziali da 3 mm alti 3 mm e un foro pilota Ø1,2 profondo 2 mm. Vano sensore cilindrico Ø6×6 mm e gioco 0,5 mm. Margine nominale 2 mm, divisoria richiesta 2 mm; separazione delle AABB dei due vani 3,5 mm. La sezione Y=2,3 mm mostra entrambe le cavità; le metà reimportate sono chiuse. Non contiene un PCB reale né un sensore reale.

```python
from forma.services.mesh_cavity import CavityOptions, cavity_glb
from pathlib import Path
root = Path('examples/internal-cavity-demo')
options = CavityOptions.model_validate_json((root/'recipe.json').read_text())
new_glb, report = cavity_glb((root/'original.glb').read_bytes(),20,options)
Path('my-cavities.glb').write_bytes(new_glb)
```

## Interfaccia e API
Workbench Organic: selezionare originale statico, adattare la ricetta JSON alle dimensioni locali, calcolare anteprima (sezione X/Y/Z opzionale), quindi archiviare il risultato solo dopo revisione. Ricetta e SHA256 del genitore salvati negli extras GLB; l'asset derivato mantiene parent_id e scala. Per modificare, ricalcolare dal genitore con ricetta modificata; nessuna timeline mesh generale. `POST /organic/cavity` multipart: `project_id`, `asset_id`, `options_json`, `save` (default false), `section_mm` opzionale solo anteprima, `section_axis` x/y/z (default z). Anteprima GLB, salvataggio asset+report. Le sezioni non sovrascrivono il modello. La UI presenta un editor JSON, non ancora un manipolatore 3D di componenti.

## Algoritmo e limitazioni
- Valida topologia a spigoli e volume orientato positivo, GLB statico standard non compresso, una mesh attiva, trasformazioni rigide. Non certifica tutte le autointersezioni del genitore.
- Genera in CadQuery/OpenCascade i volumi da rimuovere; i distanziali sono materiale lasciato in sede, i piloti sono volume aggiunto al vuoto. Controlla solidi validi e triangolazione chiusa, bilancio del volume e limite triangoli/vertici.
- Un inviluppo AABB del vano espanso del margine non deve sovrapporsi a nessuna AABB di triangolo del genitore. Test di winding al centro dell'inviluppo: materiale orientato con winding 1. Questo è conservativo, condizionato alla validità della mesh; può rifiutare vani possibili soprattutto presso pareti oblique e concave. Non permette riempire/modificare un vuoto già presente; per ricavare vani indipendenti partire da una forma piena o da zone ancora in materiale. Non sostituisce la funzione guscio uniforme.
- Distanza tra AABB dei nuovi vani almeno partition_mm. Per cavità preesistenti vale wall_mm. Non un solver di ottimizzazione di layout.
- Appende facce interne orientate verso il vuoto, senza riscrivere primitive esterne. I vani curvi tessellati non sono B-rep nel GLB. STEP dimostrativi sono solo i solidi di sottrazione, non il corpo organico convertito in STEP. Il volume mesh viene confrontato con CAD (tolleranza 1% o 0,1 mm³).
- Nessuna verifica fisica, stampa, resistenza, tenuta, collisioni dinamiche, montabilità, accesso viti/cavi, reale libreria ECAD o collegamenti idraulici. Le camere chiuse vanno aperte; si possono conservare due metà tramite taglio planare, ma aperture, coperchi, guarnizioni e ancoraggi restano da integrare. Supporti in gusci già cavi, pareti divisorie aggiunte, assemblaggio con griglie e porte/accessi sono residui. Compatibilità con griglia organica voxel non garantisce il recupero texture perso in quella lavorazione.
