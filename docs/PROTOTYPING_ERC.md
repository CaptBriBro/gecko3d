# ERC e prototipazione multi-basetta — v2.20.0-dev.1

## Una netlist, più realizzazioni fisiche
`Project.nets` resta la sola fonte delle connessioni logiche. I progetti legacy PCB, millefori e jumper, anche con più carrier, mantengono le API esistenti. Il nuovo verificatore è indipendente dal layout meccanico: una ricetta JSON separata permette varianti fisiche senza modificare il progetto. Per ora la ricetta non è persistita nel database Project; salvarla con il progetto. Non è ancora possibile usare un PCB instradato come parte della stessa ricetta di continuità: questa integrazione è prevista.

## Ricetta
- `boards`: da 1 a 32 basette, ID univoci, `rows`, `columns`, `pitch` in mm, `origin` XYZ opzionale. Max 5000 fori per basetta, 20000 totali. Le coordinate dei fori sono `(row,column)` zero-based.
- `breadboard`: `split` indica la prima colonna del gruppo destro; ogni riga ha due gruppi conduttivi indipendenti. Il passo è uniforme nel modello, non rappresenta necessariamente la distanza fisica della fessura centrale.
- `perfboard`: ogni foro isolato per default. `stripboard`: tutte le colonne della stessa riga sono collegate per default.
- `groups`: override completo e disgiunto delle connessioni native per qualsiasi tipo; i fori non elencati sono isolati. Usarlo per rail di alimentazione separati, tagli della stripboard, disposizioni non standard. Verificare sempre la basetta reale; non esiste una libreria di modelli commerciali verificati.
- `placements`: fino a 400 associazioni `endpoint: {instance_id,pin}`, `hole: {board,row,column}`. Il riferimento deve esistere nella netlist/progetto; uno stesso pin non può essere assegnato due volte.
- `wires`: fino a 800 collegamenti espliciti `first`, `second`, `kind`. Jumper anche fra basette; `soldered_wire` solo fra basette saldabili; `solder_bridge` solo tra fori ortogonalmente adiacenti della stessa basetta saldabile. Un jumper verso millefori richiede una terminazione reale appropriata, non modellata. Nella breadboard un foro ospita un solo terminale o jumper; sulla millefori è ammesso saldare fili allo stesso foro di un pin, senza verifica meccanica.

## Python
```python
from forma.domain.models import Project
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototyping import PrototypeService
from forma.services.erc import ERCService
from pathlib import Path
p = Project.model_validate_json(Path('project.json').read_text())
r = PrototypeRecipe.model_validate_json(Path('recipe.json').read_text())
print(ERCService().check(p))
print(PrototypeService().check(p, r))
```
HTTP: `POST /api/schematic/erc` con Project; `POST /api/schematic/prototype/check` con `{project, recipe}`. Servizi e client aggiornati, trasporto HTTP completo non verificato. Pannello Schema sperimentale: modifica JSON, importa/salva, mostra pin e verifica ERC/continuità. Non è un editor grafico drag-and-drop.

## Controlli
ERC nominale: conflitti fra output dichiarati, alimentazione positiva su massa, più sorgenti, differenze di tensione nominale, ingressi senza driver dichiarato, pin sconosciuti, alimentazioni non confermate/non collegate, nomi reti ambigui e componenti non verificati. Gli ultimi controlli sono avvisi, non diagnosi definitive. La semantica dei pin esistente non distingue open-drain, tri-state, analogico e NC; non simula correnti, tensioni reali, limiti assoluti o timing. `CircuitService` riutilizza ERC, conserva i controlli fisici storici e le connessioni concettuali.

Continuità fisica: union-find per gruppi nativi e fili, corti tra net ID distinti, pin non posizionati, gruppi disconnessi, occupazione multipla e contatti non previsti. `complete` indica solo la topologia, non la sicurezza o il superamento ERC. Le lunghezze rettilinee sono limiti inferiori teorici, non lunghezze di taglio o percorso reale. Non verifica footprint, geometria, collisioni, capacità di saldatura, corrente, resistenza, qualità delle connessioni e CAD/ECAD. La ricetta si ricontrolla dopo ogni modifica dello schema.

## Esempio verificato
`examples/prototyping-demo`: 2 breadboard di formati diversi e una millefori, 6 pin, 3 reti, 3 jumper e 1 ponte di stagno. Verifica topologica positiva; rimuovendo un jumper una rete resta aperta. Il modello LED è didattico, componenti non verificati e nessuna prova di funzionamento. Non è un progetto costruttivo certificato.

Aggiornamento dev.2: posizionamento fisico nominale e footprint THT ora disponibili nel nuovo manuale [Physical Electronics Designer](PHYSICAL_ELECTRONICS_DESIGNER.md). I limiti dev.1 descritti sopra sono storici; non ancora routing, PCB ibrido o persistenza integrata.

Aggiornamento dev.3.2: integrazione PCB generato e moduli in HybridRecipe, vedi [Hybrid Electronics](HYBRID_ELECTRONICS.md). La ricetta rimane separata da Project e non è un percorso 3D.
