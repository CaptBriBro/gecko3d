# Routing & Hybrid Electronics — Forma Maker Studio v2.20.0-dev.3

## Scopo e contratto
`Project.nets` è la netlist canonica. `PrototypeRecipe` resta una realizzazione fisica separata, composta da breadboard, perfboard e stripboard (fino a 32 basette, 20.000 fori, 400 pin fisici, 800 fili). Il nuovo servizio `route_prototype` è puro rispetto a progetto e ricetta: restituisce una proposta JSON validata; non scrive il progetto, non rimuove o riscrive fili manuali. PCB resta nel motore LayoutService separato: nessun collegamento elettrico persistente diretto PCB/basette in questa release.

## Procedura
1. Definire le reti nello schema e controllare ERC. Misurare e dichiarare topologia e coordinate delle basette reali; posizionare tutti i pin. Gli ingombri di istanze con placements manuali non sono modellati.
2. Verificare la ricetta con `PrototypeService().check`. Errori di geometria nominale, pin non posizionati, contatti imprevisti e cortocircuiti non risolti bloccano la proposta. Solo i gruppi aperti vengono collegati. L'opzione tagli consente una prova non distruttiva di rimozione dei cortocircuiti nativi sulla stripboard.
3. Calcolare una proposta senza applicare. Ispezionare `added`, `cuts_added`, `diagnostics`, `before`, `after`. `complete` indica continuità nominale e assenza di errori rilevati; `partial` indica reti aperte rimanenti; `blocked` conserva la ricetta originale. Il risultato non certifica ERC né la fattibilità fisica.
4. Solo dopo verifica, applicare la ricetta proposta e salvarla insieme al progetto. Il pannello locale espone un'applicazione esplicita, anche per proposte parziali. Il progetto non viene salvato automaticamente. Ricontrollare ERC, continuità, dimensioni e ingombri reali.

## Tipi di collegamento
| Tipo | Significato |
|---|---|
| `jumper` | Collegamento tra breadboard; i vecchi jumper misti già dichiarati restano compatibili. |
| `hybrid_wire` | Esattamente un lato breadboard (innesto), un lato basetta saldabile (terminale saldato/appropriato). |
| `soldered_wire` | Due terminali su basette saldabili, anche differenti. |
| `solder_bridge` | Due fori adiacenti della stessa basetta saldabile, entro distanza nominale configurata. Non un'istruzione di saldatura. |

Il grafo usa gruppi conduttivi condivisi con il checker. Ricerca greedy deterministica sugli isolotti di ciascuna rete, considerando contatti preesistenti e soli candidati appartenenti alla rete. Valuta distanze euclidee nominali fra terminali, scegliendo la coppia meno distante tra le candidate; se adiacente e abilitato, usa un ponte. Non garantisce minimo globale né completezza della ricerca: campione fino a 32 fori per isolotto, massimo 300.000 confronti, max 800 fili totali. Le breadboard consentono un solo uso per foro; nelle piazzole saldabili il limite nominale è configurabile (conta pin e fili). I candidati coperti dagli ingombri nominali sulla faccia di terminazione sono esclusi. Non vengono usati isolotti liberi come nodi intermedi. Controllo finale indipendente e rollback se emergono errori diversi da OPEN.

## Tagli stripboard
`cuts=[(r,c)]` significa interrompere l'arco di rame fra `(r,c)` e `(r,c+1)`, senza eliminare il foro. Indici zero-based, validi solo per stripboard standard senza `groups` personalizzati. Tagli duplicati o fuori striscia vengono rifiutati. Per le strisce personalizzate continuare a definire `groups`. L'opzione `suggest_strip_cuts=True` è disattivata per default; propone tagli fra terminali consecutivi di reti distinte solo per stripboard standard senza fili manuali dichiarati sulla basetta. Non modifica gruppi personalizzati né basette già cablate. Se il controllo dopo i tagli non risolve tutti gli errori tranne OPEN, annulla tutti i tagli proposti. Non propone ponti di stagno attraverso tagli espliciti. Un filo isolato può comunque collegare intenzionalmente le parti della stessa rete. Verificare la realizzabilità del taglio fra piazzole nella basetta reale prima di operare.

## API Python
```python
from forma.domain.prototyping import PrototypeRecipe, PrototypeRoutingOptions
from forma.services.prototype_routing import route_prototype
# project: Project; recipe: PrototypeRecipe già costruiti
plan = route_prototype(project, recipe, PrototypeRoutingOptions(
    max_wire_length=250, max_new_wires=200, solder_pad_capacity=3,
    prefer_solder_bridges=True, max_bridge_span=3,
    suggest_strip_cuts=False))
print(plan['status'], plan['added'], plan['cuts_added'])
if plan['status'] == 'complete':
    proposed = PrototypeRecipe.model_validate(plan['recipe'])
    # adotta esplicitamente proposed solo dopo revisione
```
HTTP: `POST /api/schematic/prototype/route` con `{project,recipe,options}`. Il controllo precedente `/api/schematic/prototype/check` rimane disponibile. `straight_mm` nel report precedente misura superfici superiori per compatibilità; `termination_mm` aggiunto per tipi non jumper usa le facce nominali. In `added.straight_mm` si usano le facce nominali (top per breadboard, bottom per basette saldabili). Non è una lunghezza di taglio: assenza di curve, riserva, spelatura, ostacoli sul percorso e tolleranze. Montaggi inferiori e collegamenti con terminali particolari possono richiedere una diversa faccia di terminazione.

## Interfaccia e demo
Pannello schema: opzioni, anteprima, tabella nominale dei collegamenti/tagli e applicazione esplicita; proposta obsoleta non applicabile se progetto/ricetta cambiati. Vista per basetta: segmenti schematici locali, estremi di fili tra basette, tagli nella vista inferiore specchiata. Sorgente Svelte aggiornato, non verificato in browser. Esempio riproducibile `examples/hybrid-routing-demo/example.py` con input autonomi e JSON prima/dopo; `render.py` usa matplotlib. 3 basette, 16 pin, 8 reti; 1 filo manuale conservato, 5 aggiunti, 1 taglio, 70 confronti, zero errori di continuità finali. Esempio sintetico, non alimentare o costruire come circuito funzionante.

## Residui
Routing fisico 3D con ostacoli, raggi di curvatura, isolamento, portata e facce di terminazione configurabili; collegamenti PCB/basette nella stessa ricetta, generazione del contenitore e supporti, varianti persistenti, libreria commerciale verificata, istruzioni costruttive, BOM e SPICE. Nessuna prova fisica, nessun nuovo solido CAD. SQLModel reale, build completa, sicurezza, regressione integrale ed E2E ancora aperti.
