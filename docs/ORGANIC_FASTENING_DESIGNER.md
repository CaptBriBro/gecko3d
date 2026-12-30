# Organic Fastening Designer — v2.21.0-dev.8.6

## Obiettivo
Questo incremento combina, nello stesso assemblaggio organico, la cartuccia CAD/ECAD, la gola perimetrale, le due porte idrauliche a U, la predisposizione a viti dei raccordi e le sedi contrapposte per perni di centraggio o magneti. Le nuove opzioni sono facoltative: le ricette precedenti senza i nuovi campi mantengono le geometrie della dev.8.5. I fingerprint degli studi precedenti vanno ricalcolati dopo l'aggiornamento. Non implica serraggio reale, tenuta o idoneità alla pressione. Nessuna chiamata a Tripo.

## Ricetta parametrica
`PortRequest` accetta `fastening: PortFastening | None` (default None). Con l'opzione attiva, ciascuna flangia è attraversata da due fori paralleli a Z, disposti simmetricamente lungo Y locale rispetto al centro della porta. Quattro piloti ciechi sono ricavati nel fondo piano, con le stesse coordinate XY. Il diametro flangia precedente da 16 mm non basta per la ferramenta nominale dell'esempio: usare 26 mm e controllare l'interasse.

| Campo `fastening` | Default | Significato |
|---|---:|---|
| `pitch_radius_mm` | 8,5 | Distanza asse vite dal centro della porta |
| `clearance_mm` | 3,2 | Diametro foro passante in flangia |
| `pilot_mm` | 2,4 | Diametro pilota cieco nel corpo |
| `pilot_depth_mm` | 5 | Profondità utile del pilota, non lunghezza effettiva di ingaggio filettato |
| `head_diameter_mm` | 5,5 | Diametro massimo nominale della testa, controllo radiale |
| `head_height_mm` | 2 | Altezza nominale dichiarata della testa, conservata nella ricetta; non entra nel calcolo CAD, spazio assiale da verificare separatamente |
| `land_mm` | 1 | Margine geometrico richiesto per la lavorazione dei piloti e della flangia |

Il controllo verifica che il foro non invada la gola anulare, che la testa non oltrepassi il bordo né interferisca radialmente con l'ugello e che i piloti siano più piccoli dei passaggi e sufficientemente profondi. Non seleziona viti o inserti commerciali; non modella filettature, teste o viti nel kit. Le geometrie di flangia sono B-rep; i piloti sono cilindri poligonali da 64 lati. Il motore ricostruisce solo il cap planare inferiore, mantiene tutti i triangoli e gli attributi delle zone non lavorate e verifica il bilancio volumetrico, winding dei piloti e fondi, topologia chiusa, margini AABB conservativi dalle cavità, canali e superfici. Il controllo può rifiutare soluzioni realizzabili. Non è un solver di tolleranze o una prova di carico. Le quote sono mm locali della mesh, non coordinate world.

`SealRequest` accetta `closure_seats` (default lista vuota; se attivo, 2–12 `ClosureSeat` come dev.8.2). Posizioni XY relative al frame della cartuccia, fuori dalla gola con margine; diametri, profondità e giochi individuali. Vengono ricavate come volumi CAD nel corpo ancora unito, dopo la gola e prima del taglio. Viene verificata la separazione da superfici, gola, cavità precedenti e fra sedi; dopo la separazione si controllano bocche e fondi ciechi su entrambe le metà. Il report include `closure_geometry_verified`, `closure_seats` e i riferimenti; `removed_mm3` del report Seal continua a essere il solo volume della gola. I magneti sono due dischi nominali recessi, i perni sono riferimenti liberi; non si assume ritenzione assiale o forza magnetica sufficiente. Una sede con posizione troppo vicina alla gola viene rifiutata. I magneti non sono stampabili e richiedono hardware, adesivo e valutazione dei rischi per l'elettronica. Le sedi sono facoltative anche quando non ci sono porte.

### Esempio verificato
```python
from pathlib import Path
from forma.services.organic_seal import SealRequest
from forma.services.organic_closure import ClosureSeat
from forma.services.organic_ports import PortRequest, PortSpec, PortFastening, study_ports, export_ports
p = Path('examples/organic-seal-demo')
s = SealRequest.model_validate_json((p/'seal/recipe.json').read_text())
s.hydraulic = None  # il percorso U sostituisce il vecchio condotto sigillato
s.closure_seats = [ClosureSeat(xy_mm=(-80,0), kind='magnet'),
                   ClosureSeat(xy_mm=(80,0), kind='pin')]
r = PortRequest(seal=s, ports=PortSpec(flange_diameter_mm=26), fastening=PortFastening())
data = (p/'original.glb').read_bytes()
q = study_ports(data, 110, r)
# Dopo revisione esplicita, ricalcolo e roundtrip delle geometrie.
Path('fastening-kit.zip').write_bytes(export_ports(data,110,r,q['snapshot'],True))
```
Il modello di prova ha due porte Ø4 mm, interasse 36 mm, passaggio raccordo Ø2 mm, quattro fori passanti Ø3,2 mm e quattro piloti Ø2,4 × 5 mm. Flange Ø26 mm, interasse viti 17 mm, rimozione aggiuntiva piloti 90,3325 mm³. Il condotto utile è 90,8496 mm, lume CAD nominale 1141,6492 mm³; compressione della guarnizione perimetrale 20%, riempimento 78,125%; guarnizioni raccordi 20%/87,5%. Due coppie di sedi contrapposte Ø6,5 mm, profondità 5 mm per lato, nominale hardware Ø6 mm, un perno e due dischi magnetici. Integrazione con 11 riferimenti CAD/ECAD conservati. Il taglio fondo è permanente sul derivato e sottrae molta materia; il report `body_removed_mm3` comprende taglio, lume e nuovi piloti ma non conteggia le sedi già ricavate a monte. L'originale non cambia.

## Interfaccia e API
Le route `/organic/ports` e `/organic/seal-insert` conservano le azioni study, preview, export. Il pannello Organic Ports ha due comandi che inseriscono gli esempi di ricetta di foratura e sedi di chiusura, modificabili nell'editor JSON; il pannello Seal/Insert aggiunge l'opzione sedi anche senza raccordi. Adattare le coordinate alla forma e alla scala. Ricalcolare lo studio prima di esportare, verificare gli ingombri, confermare esplicitamente; snapshot include sorgente, scala e ricetta. `REFERENCE-only.glb` è solo anteprima, non stampare. Gli STL e STEP sono reimportati e verificati. `REFERENCE-closure/` contiene STEP di ingombri nominali (magneti e perni); `REFERENCE-gasket/` contiene proxy, non guarnizioni qualificate. Non sono incluse viti. I riferimenti elettronici sono inviluppi nominali, non un montaggio certificato.

Riproduzione demo: `PYTHONPATH=backend python examples/organic-fastening-demo/generate.py` poi `python examples/organic-fastening-demo/render.py`. Il rendering usa le mesh esportate e le texture attive, non è uno screenshot della GUI. Il kit e il report `verification.json` contengono 12 STEP, 11 STL, 5 GLB (incluse due sezioni dimostrative). 

## Residui
Non ancora combinata cerniera/ponte con gola, perni e raccordi. Restano ancoraggi dei supporti nei gusci già cavi, sportelli di manutenzione, orientamento libero dei giunti e delle porte, clip integrate, ferramenta reale e filettature, pressione, portata, tenuta, resistenza, isolamento elettrico effettivo e collaudo fisico. Nessuna qualifica per impianti in pressione, acqua potabile o uso con elettronica alimentata. Restano i limiti storici di UV dei derivati volumetrici, Tripo live, ngspice live, SQLModel reale, build SvelteKit/browser e regressione integrale. Prossimo incremento dev.8.7 per completare chiusure/ancoraggi e accessi; poi manufacturing e reticoli/gyroid.
