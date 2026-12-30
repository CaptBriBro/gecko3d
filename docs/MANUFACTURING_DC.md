# Manufacturing & SPICE — dev.4.1

## Pacchetto di revisione per variante
Il progetto e la netlist canonica restano immutati. `ProductionRequest` riceve `project`, una `recipe` PrototypeRecipe o HybridRecipe, `spatial` opzionale (soltanto HybridRecipe), `slack` (frazione 0–1, default 0,15) e `allowance_mm` (extra per ciascuna estremità, default 5 mm). I carrier terminal_block non sono accettati nelle ricette prototype autonome: devono essere compilati dal motore ibrido.

Il backend ricalcola continuità, ingombri, ERC e layout PCB. Se richiesto, ricalcola anche lo studio spaziale dal progetto e dai parametri correnti; non accetta un report client come prova di validità. `ready_for_review` indica solo una variante nominalmente completa, senza errori rilevati, con tutti i pin e le istanze assegnati. È volutamente conservativo anche per NC non assegnati. Controllare anche avvisi, corpi non modellati e componenti non verificati: non equivale a un'autorizzazione alla produzione o all'alimentazione.

```python
from forma.domain.production import ProductionRequest
from forma.services.production import production_report, export_production
from pathlib import Path
req = ProductionRequest.model_validate_json(Path('hybrid-request.json').read_text())
r = production_report(req)
Path('review.zip').write_bytes(export_production(req))
```

Lo ZIP contiene `report.json`, `recipe.json`, `README.txt`, `bom.csv` (per istanza), `purchase-bom.csv` (quantità per componente), `materials.csv` (supporti e tipologie di collegamenti), `pinmap.csv`, `wires.csv`, `cuts.csv`, `maps/<id>-top.svg`, `maps/<id>-bottom.svg`. Per il PCB interno exportabile e solo se `ready_for_review`, include `pcb/<id>.zip` con l'esportatore esistente (Gerber/Excellon e layout). Non include il progetto originale né le impostazioni dello studio in un file separato: conservarli insieme alla ricetta. `snapshot` è un hash dei dati in ingresso, non una firma o autorizzazione. L'export ricalcola il report.

I riferimenti dei fori sono riga/colonna zero-based. Nelle mappe bottom X è specchiata rispetto al rettangolo locale, Y resta invariata; la colonna è numerata secondo il riferimento logico originale. I tagli stripboard sono tra colonna e colonna successiva; la mappa visualizza le strisce native interrotte, non inventa il rame dei gruppi custom. Le linee W indicano collegamenti nominali, non il percorso fisico dei cavi. Per i PCB e i moduli le mappe mostrano i terminali; non sono layout di rame. La posizione dei pin manuali non descrive gli ingombri dei corpi. Le mappe non sono dime in scala.

`straight_mm` è la distanza rettilinea nominale tra terminazioni. `path_mm` è la lunghezza sviluppata del percorso ricalcolato, se trovato. `cut_estimate_mm` è arrotondata per eccesso al decimo: path × (1+slack) + 2 × allowance_mm. Si ottiene solo da studio completo, non dal semplice segmento rettilineo, e non per ponti di stagno. CSV non riporta stime di taglio se la variante non è pronta per revisione. Non determina lunghezza commerciale dei jumper, sezione, tipo di isolamento, terminazioni reali, raggi del materiale o tolleranze di montaggio. Il materiale va verificato fisicamente. Gerber ereditano i limiti dell'esportatore sperimentale 1/2 strati, niente certificazione o verifica indipendente CAM. Il sistema può non esportare un PCB che non soddisfa i criteri locali del router.

## Calcolo DC e SPICE
`DCRecipe` contiene `ground_net_id` (ID della rete di riferimento, nodo 0), `elements`: una dichiarazione per ogni istanza. Ogni dichiarazione indica `instance_id`, `kind` (`resistor`, `voltage`, `current`), `positive_pin`, `negative_pin`, `value` in ohm/volt/ampere. I pin devono essere esattamente i due pin dichiarati e appartenere a reti distinte. Non si presume alcun valore o modello dai nomi, pinout o datasheet. Il modello non è legato alla geometria e non certifica il cablaggio. Massimo 200 bipoli e 400 nodi non di riferimento.

```python
from forma.domain.models import Project
from forma.domain.production import DCRecipe
from forma.services.dc_simulation import simulate_dc
p = Project.model_validate_json(Path('dc-project.json').read_text())
r = DCRecipe.model_validate_json(Path('dc-recipe.json').read_text())
report = simulate_dc(p, r)
Path('circuit.op.cir').write_text(report['spice'])
```

Il solver NumPy risolve MNA per il punto di lavoro DC, con equilibratura delle righe, controllo del condizionamento e del residuo; rifiuta nodi flottanti, bipoli non modellati, pin mancanti, cortocircuiti dei bipoli e sistemi singolari. Corrente positiva dal pin positivo al negativo; potenza positiva assorbita. Sorgenti ideali indipendenti e resistori ideali; niente diodi, transistor, op-amp, C/L, modelli commerciali, AC/transitori, temperatura o tolleranze. Il file SPICE testuale `.op` usa nomi e nodi generati, mai label arbitrarie o direttive utente; non esegue shell, include o codice SPICE. Ngspice non disponibile in ambiente: deck non eseguito da un simulatore esterno. Il prossimo incremento dovrà validare un adapter ngspice controllato e ampliare i modelli, senza esecuzione di direttive arbitrarie.

## API e UI
POST `/api/manufacturing/variant/report` e `/api/manufacturing/variant/export` con ProductionRequest; POST `/api/manufacturing/dc` con `{project,recipe}`. UI sorgente nel workbench Manufacturing, ricette JSON importabili, verifica, ZIP e export `.cir`, invalidazione report quando cambia input. Build/browser e database non verificati. L'API storica ManufacturingService resta invariata.

## Esempio verificato
`examples/manufacturing-dc-demo/generate.py` genera il pacchetto della variante spaziale dev.3.3: 4 supporti, 6 istanze, 3 fili, lunghezze 49,722 / 66,370 / 95,722 mm; stime con slack 15% ed extra 5 mm a estremità: 67,2 / 86,4 / 120,1 mm. Un PCB exportabile e 8 SVG. Partitore ideale 10 V, R1=R2=1 kΩ: 5 V in uscita, 5 mA, 25 mW per resistenza, bilancio 0 W. Stripboard sintetica con 6 pin, tre reti e un taglio; i corpi sono assegnati manualmente (nessuna verifica meccanica). `render.py` crea PNG dalle mappe SVG (Pillow/CairoSVG facoltativi). Non sono stati prodotti nuovi solidi CAD o eseguite prove hardware.
