# Organic Seal & Insert Designer — v2.21-dev.8.4

## Guarnizione perimetrale e canale idraulico separato

Il servizio `forma.services.organic_seal` parte dalla sorgente piena GLB e dalla ricetta `MountingRequest` della dev.8.1. Ricalcola la cartuccia, gli appoggi integrali opzionali e lo studio ECAD esistente; non si applica direttamente al derivato della cerniera o alle metà già separate. Non modifica l'asset sorgente. Crea una gola anulare rettangolare continua sul piano di separazione, con due recessi contrapposti, e genera i riferimenti CAD della guarnizione libera e del suo ingombro installato. Le superfici originali e gli UV sono conservati nelle zone non lavorate; le nuove superfici sono neutre.

`SealRequest` contiene `mounting`, `gasket` e `hydraulic` (facoltativo). Le quote della guarnizione sono nel frame XY della cartuccia; il centro è quello della cartuccia. `GasketSpec`:

| Campo | Significato |
|---|---|
| `centerline_mm` | dimensioni X/Y del rettangolo medio, mm |
| `groove_width_mm` | larghezza gola, mm |
| `lower_depth_mm`, `upper_depth_mm` | profondità sui due lati del piano, mm |
| `free_width_mm`, `free_height_mm` | sezione rettangolare nominale guarnizione libera, mm |
| `land_mm` | margine minimo nominale da altri vuoti e superficie |

Compressione geometrica = 1 − (profondità inferiore + superiore)/altezza libera. Riempimento nominale = volume libero/volume gola. Il riferimento installato assume conservazione di volume e sezione rettangolare uniforme; non è una simulazione di un elastomero. Il filtro 5–35% di compressione e ≤90% di riempimento è un limite geometrico scelto per il prototipo, **non** una prescrizione normativa o una raccomandazione di tenuta per materiali reali. Il profilo ha angoli retti, senza raccordi. Non è un O-ring commerciale né una guarnizione qualificata.

Il motore controlla che la gola racchiuda il vano con margine; controlla i quattro inviluppi espansi nel frame cartuccia rispetto alle superfici triangolate della sorgente già lavorata, usa winding per verificare il materiale pieno, aggiunge il volume CAD tessellato invertito, verifica bilancio volume e topologia, separa al piano e verifica con sonde i recessi e i fondi. Il controllo è conservativo, subordinato alla validità della mesh, e può rifiutare soluzioni realizzabili. Non dimostra assenza globale di autointersezioni o spessori continui.

Il campo `hydraulic` riutilizza `FluidRecipe` dev.7 (rete ad albero, diametro uniforme, nodi in mm locali **della mesh**, non della cartuccia). La rete deve rimanere sotto il piano di apertura, inclusi raggio e margini. È generata dopo il vano e prima della gola; i controlli dei due motori evitano l'intersezione con le cavità, il guscio e la gola. Il canale resta **sigillato** con porte soltanto nominali: non è un circuito utilizzabile, non è collegato a raccordi o pompe e non ha una verifica di tenuta. Nessun collegamento tra elettronica e fluido è autorizzato dalla geometria. Non è la modalità passante voxel della dev.7.1.

```python
from forma.services.organic_seal import SealRequest, study_seal, preview_seal, export_seal
from forma.services.organic_mounting import MountingRequest
from pathlib import Path
root = Path('examples/organic-seal-demo')
req = SealRequest.model_validate_json((root/'seal/recipe.json').read_text())
source = (root/'original.glb').read_bytes()
report = study_seal(source, 110, req)
Path('reference.glb').write_bytes(preview_seal(source, 110, req))
# Solo dopo revisione esplicita:
Path('seal-kit.zip').write_bytes(export_seal(source, 110, req, report['snapshot'], confirmed=True))
```

Il kit contiene il derivato sigillato `sealed-gland.glb`, corpo e coperchio GLB/STL, cartuccia separata STEP/STL nelle coordinate locali mesh, `REFERENCE-gasket/` con modelli nominali liberi/installati (NON guarnizioni funzionali da stampare), overlay `REFERENCE-only.glb`, ricetta e rapporto. Lo snapshot vincola sorgente, scala e ricetta; l'esportatore ricalcola e verifica i file prima della consegna. Per ora non archivia automaticamente il derivato nell'archivio asset. Importare manualmente GLB compatibili se necessario, conservando la ricetta e il genitore. Non importare gli overlay come solidi lavorabili.

## Inserto a guide in un guscio già aperto

`forma.services.organic_insert.InsertRecipe`: centro XY, quota `floor_z_mm`, dimensioni XY, spessore piastra, altezza/larghezza delle due guide e gioco laterale. Tutte le quote sono mm locali della mesh. Selezionare un asset chiuso topologicamente ma con vano accessibile dall'alto e fondo piano. La mesh sorgente non viene fusa o alterata; il supporto è un B-rep removibile separato.

Il motore verifica l'inviluppo verticale di inserimento (proiezione dei triangoli dopo clipping alla quota superiore del fondo, con gioco laterale), copertura del fondo tramite unione delle proiezioni planari e nove coppie di sonde materiale/vuoto sopra/sotto il fondo. Il supporto ha gioco nominale 0,05 mm dal fondo, per tolleranza numerica: non è una struttura già fissata. Possono essere rifiutati appoggi possibili, soprattutto su superfici irregolari. Non verifica altri componenti non contenuti nella mesh, ritenzione, accesso utensili, deformazioni, carichi, montaggio reale o stabilità. Il kit esporta STEP/STL del solo supporto, overlay e ricetta/rapporto; gli STL sono in mm locali. Il generatore è indipendente dalla ricetta della cartuccia.

```python
from forma.services.organic_insert import InsertRecipe, study_insert, export_insert
req = InsertRecipe.model_validate_json((root/'insert/recipe.json').read_text())
source = (root/'insert-source.glb').read_bytes()
report = study_insert(source, 70, req)
Path('insert-kit.zip').write_bytes(export_insert(source,70,req,report['snapshot'],confirmed=True))
```

## API e interfaccia

Workbench Organic → Guarnizioni e inserti removibili. Selezionare la modalità, importare o modificare la ricetta JSON, calcolare lo studio, visualizzare l'overlay, confermare ed esportare. Gli esempi iniziali devono essere adattati al modello effettivo. Una modifica invalida lo studio; l'API verifica lo snapshot e ricalcola. `POST /organic/seal-insert` multipart: `project_id`, `asset_id`, `kind=seal|insert`, `recipe_json`, `action=study|preview|export`, `snapshot`, `confirmed`. Nessuna chiamata a Tripo. GUI sorgente, non collaudata nel browser.

## Demo e residui

Da root `PYTHONPATH=backend python examples/organic-seal-demo/generate.py` e `python examples/organic-seal-demo/render.py`. Demo guarnizione 108×72 mm sulla linea media, gola 4 mm, 1,8+0,2 mm profondità, sezione libera 2,5×2,5 mm; compressione 20%, riempimento 78,125%, gola 2880 mm³. La cartuccia 94×58×48 mm con 11 riferimenti CAD/ECAD resta invariata. Canale Ø3, lunghezza 30 mm, 211,93 mm³ sottratti nella mesh, sigillato sotto la cartuccia. Demo inserto separato 30×15 mm, piastra 2 mm, guide 5×3 mm, volume 1800 mm³, su corpo aperto della dev.8.

Residui: raccordi degli angoli e profili guarnizioni commerciali, compressione non lineare e serraggio, chiusure/clip combinate nella stessa ricetta, ancoraggio/fusione dei supporti nei gusci cavi, porte idrauliche verso l'esterno e raccordi, tenuta e pressione, verifica elettrica e termica, orientamento libero dei giunti. Conservare tutti i residui precedenti, tra cui gyroid, griglie conformali, UV dei derivati voxel, SQLModel reale, Vite/browser, Tripo MCP live e regressione integrale. Nessuna prova fisica o certificazione.
