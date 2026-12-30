# Hybrid PCB & Multi-board Assembly — v2.20.0-dev.3.2

## Modello e convenzioni

`Project.nets` resta la sola netlist canonica. `HybridRecipe` è una variante fisica JSON separata, non modifica Project e non è ancora salvata automaticamente nel DB. Combina fino a 32 supporti, 400 pin complessivi, 800 fili. Le basette `boards`, `placements` e `mounts` mantengono le convenzioni dev.3.1; `carriers` aggiunge PCB e moduli. Ogni istanza appartiene a un solo carrier o a una sola assegnazione su basette. Un carrier ha fino a 100 pin esplicitamente ordinati e tutti devono corrispondere ai pin reali dichiarati nel progetto. `origin` è la traslazione XYZ del riferimento locale, `rotation` è 0/90/180/270 attorno a Z. Quote in mm.

### PCB

`kind='pcb'` seleziona un insieme di istanze e usa le loro coordinate e rotazioni planari Project. Il servizio crea un sottoprogetto isolato, conserva gli ID delle reti con almeno due pin locali, ricalcola piste e via mediante LayoutService e BoardRules, rifiuta errori DRC/ERC locali, footprint stimati, componenti non confermati e piste interne incomplete. Le reti che attraversano più supporti non sono fuse per il solo nome o ID. I gruppi conduttivi PCB sono derivati da connessioni `planned` con rame effettivamente generato e dai loro endpoint. Questa è la continuità del modello del router, non misurazione di un circuito reale o estrazione indipendente da Gerber. Una rete con un solo pin locale non richiede una pista interna. La superficie superiore del PCB è a Z=origin[2]; il terminale saldabile è sul fondo. Il modello gestisce il PCB generato da Forma, non importazioni arbitrarie di schede instradate esternamente. Rimane il limite 1/2 strati del motore precedente.

### Modulo commerciale

`kind='module'` contiene una sola istanza, con dimensioni e coordinate dei pin della definizione Component. L'origine è il centro del piano superiore nominale; l'ingombro si estende verso -Z per l'altezza dichiarata. Non deduce collegamenti interni al modulo, né il suo comportamento. Per usare un modulo reale, dichiarare pin e dimensioni dal datasheet verificato, e tipo di terminazione effettivo. Il modello non certifica compatibilità di connettori o terminazioni.

### Terminali

`terminals` elenca tutti i pin del carrier in ordine stabile, `mode='internal'` esclude il cablaggio esterno; `solder` indica una terminazione saldabile; `plug` un terminale ad innesto dichiarato sul modulo. Su PCB `solder` richiede un pad THT con footprint verificato; i pad SMD possono essere interni ma non esposti direttamente. I connettori a innesto su PCB non sono ancora modellati: usare terminale THT saldabile e verificare la ferramenta reale. I terminali espliciti hanno capacità nominale di un filo esterno ciascuno, oltre alla mappatura del pin.

Gli estremi `first`/`second` dei fili usano `board`, `row`, `column`; per i carrier la riga è 0 e la colonna è l'indice del terminale. `first_terminal`/`second_terminal` devono contenere anche l'endpoint canonico quando l'estremo è un carrier. Il backend rifiuta un riferimento incoerente dopo un riordino. Per fori ordinari usare `null` o omettere il campo. I fili nuovi sono generati con entrambi i riferimenti. Una terminazione `plug` ↔ `plug` usa `jumper`; `solder` ↔ `solder` usa `soldered_wire`; mista usa `hybrid_wire`. Ponti di stagno soltanto sulle basette saldabili, non sui carrier PCB/modulo. I tagli stripboard restano disponibili con le opzioni esistenti. Il modello interno `terminal_block` è un generico grafo di contatti espliciti e non è una prova di un PCB; `HybridRecipe` lo rifiuta come basetta fornita dall'utente, perché i carrier sono derivati dal servizio.

## Python / API

```python
from forma.domain.hybrid import HybridRecipe
from forma.services.hybrid import check_hybrid, route_hybrid, approve_hybrid
from forma.domain.prototyping import PrototypeRoutingOptions
from forma.domain.models import Project
from pathlib import Path
p = Project.model_validate_json(Path('project.json').read_text())
r = HybridRecipe.model_validate_json(Path('before.json').read_text())
opts = PrototypeRoutingOptions()
check = check_hybrid(p, r)
proposal = route_hybrid(p, r, opts)
# Dopo revisione esplicita da parte dell'utente:
if proposal['status'] == 'complete':
    approved = approve_hybrid(p, r, opts, proposal['approval_token'], confirmed=True)
    Path('after.json').write_text(HybridRecipe.model_validate(approved['recipe']).model_dump_json(indent=2))
```

HTTP POST `/api/schematic/hybrid/check`, `/route`, `/approve` (prefisso `/api/schematic/hybrid` per tutte). Check e route ricevono `{project,recipe,options}` (options opzionali). Approve aggiunge `approval_token`, `confirmed:true`, `allow_partial` opzionale. Il token è hash di coerenza dello snapshot, non autenticazione, non firma, non protezione della concorrenza DB. Non modificare la netlist per chiudere una rete aperta. `status`/`physical.complete` descrivono la continuità, `geometry.valid` la geometria nominale, `erc` è separato e deve essere esaminato. Una proposta parziale può essere approvata solo esplicitamente. Il backend usa il planner esistente per rispettare fili/tagli manuali e rollback.

## Interfaccia e demo

Pannello Schema > Assemblaggio elettronico ibrido: aggiunta dei carrier dagli ID istanze, modifica/import/export JSON, verifica, proposta e approvazione. I modi dei terminali e il posizionamento avanzato si modificano nel JSON; le opzioni di routing dal pannello ibrido usano i default, l'API consente le opzioni dev.3.1. Nessuna persistenza automatica o build/browser verificata. La demo `examples/hybrid-electronics-demo` contiene progetto, ricetta prima/dopo, proposta con layout PCB, generatore e render. Eseguire `PYTHONPATH=backend python examples/hybrid-electronics-demo/generate.py` e `python examples/hybrid-electronics-demo/render.py`. Esempio sintetico: 4 supporti (PCB, breadboard, millefori, modulo), 6 pin, 2 reti, una connessione in rame e 3 fili (2 ibridi, 1 jumper), continuità nominale completa. La figura è derivata dal report, i tratti di filo indicano solo connessioni, non un percorso reale. Nessun STL/STEP nuovo.

## Limiti

Ingombri AABB: l'inviluppo PCB include la sua altezza massima, conservativo e non rappresenta singoli ostacoli. Solo rotazione Z ortogonale; nessun percorso tridimensionale, curvatura, connettori certificati, distinta materiali o case automatico. Il router greedy può restituire proposte parziali anche se esiste una soluzione. Nessuna misura fisica, prova di saldatura o simulazione SPICE. Il PCB interno non viene esportato come nuovo bundle Gerber da questo pannello; il motore legacy di fabbricazione resta invariato. Ricette indipendenti in JSON, salvataggio/varianti nel Project e DB ancora residui.
