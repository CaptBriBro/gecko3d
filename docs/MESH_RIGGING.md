# Skeleton & Rigging Designer — v2.21-dev.3

## Locale e remoto
Il motore locale `forma.services.mesh_rigging` crea cinematica di parti rigide: ogni nodo mesh attivo è associato a un'articolazione con parent, pivot, asse e limiti. Non calcola pesi di skin, non deforma elasticamente la superficie, non genera giunti fisici e non verifica collisioni. Tripo MCP resta il percorso remoto per rigging semantico/skinning: usare il client `forma.services.tripo_local`, scoprire lo schema `tripo_rig_model`, autorizzare il task e importare il GLB derivato (stage rig, source tripo, genitore originale). Non inviare dati né spendere crediti senza consenso. Nessuna chiamata live in questa release.

## Uso GUI
Organic & Tripo: scegliere un asset statico segmentato (oppure un modello con nodi mesh distinti). Selezionare Locale e Proponi gerarchia locale. La radice di default è la parte con più facce (pareggio per indice); l'albero MST connette centri AABB dei soli vertici effettivamente indicizzati. Pivot iniziali al centro radice e al punto medio dei centri adiacenti: non rappresentano contatti reali. Modificare la ricetta JSON per parent, pivot, asse, min/max; slider per angoli. Calcola anteprima senza archiviare; Archivia posa salva un derivato GLB collegato al genitore. Ispeziona/riapri su un rig locale recupera la ricetta dal GLB e la verifica rispetto al genitore. L'overlay Scheletro mostra nodi e legami in posa di riferimento anche per skin glTF importate compatibili. Modalità texture/parti/wire mantenute. La GUI richiede collaudo browser.

## Python
```python
from forma.services.mesh_rigging import suggest_rig, pose_rig, inspect_rig
from pathlib import Path
original = Path('segmented.glb').read_bytes()
proposal = suggest_rig(original) # root=ID nodo opzionale
recipe = proposal['recipe']
recipe['joints'][1]['axis'] = [0,1,0]
recipe['joints'][1]['angle'] = 30
posed, report = pose_rig(original, recipe)
Path('posed.glb').write_bytes(posed)
print(inspect_rig(posed))
```
Una sola radice, tutti i nodi mesh una volta, genitori esistenti, niente cicli. `source_sha256` vincola la ricetta ai byte sorgente. Angoli in gradi, pivot e assi nel sistema XYZ della scena di riposo (unità GLB, non mm); per dimensioni fisiche moltiplicare le coordinate per `mm_per_unit`. Asse normalizzato, min/max inclusivi e contenenti zero. La posa è calcolata in cascata: il nodo joint è traslato rispetto al pivot del genitore; la mesh figlia ha matrice bind relativa al pivot, quindi in posa zero coincide con la sorgente. Conservazione dei buffer BIN, UV, immagini, materiali e primitive; nuova gerarchia di scena, extras con ricetta. Non sono presenti skin o animazioni nei GLB rigidi locali; il movimento è rappresentato mediante trasformazioni di nodo.

## API
POST form `/organic/rig-suggest`: project_id, asset_id, root opzionale. `/organic/rig-pose`: project_id, asset_id (sorgente statica), recipe_json, save=false (GLB anteprima) o true (asset/report). `/organic/rig-inspect`: project_id, asset_id. L'archivio mantiene scala e genitore. I rig locali vengono modificati dalla sorgente, non riggando di nuovo il derivato. Le operazioni usano la sessione e l'archivio già esistenti.

## Limiti
GLB 2.0 autosufficiente, scena unica completa, 4096 nodi, 256 parti, 200k triangoli e 600k vertici processati. Locale statico senza estensioni, skin, animazioni, morph, camere, trasformazioni singolari o shear nella scena appiattita. Non conserva i nodi non geometrici originali nella gerarchia derivata; il sorgente resta immutato. Le skin remote sono ispezionate soltanto in posa di riferimento compatibile (nessuna verifica dei pesi o animazione). I segmenti aperti possono separarsi/compenetrarsi durante la posa; i giunti fisici e il controllo delle interferenze sono una fase distinta. Rendering demo CPU con colore campionato dalle UV, non screenshot del browser.
