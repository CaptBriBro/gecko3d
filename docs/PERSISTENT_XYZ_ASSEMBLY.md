# Persistent XYZ Assembly Engine — v2.19.0-dev.22

Unità: mm. Le connessioni sono geometriche, non un modello di resistenza, tenuta o dinamica. Il motore conserva un albero di traslazioni; non è un solver generale di orientamenti o vincoli multipli.

## API Python e classi

| Metodo sul figlio | Genitore | Risultato |
|---|---|---|
| `child.mate_nest(parent, axis='x')` | formicaio | innesto legacy, compatibile con i progetti precedenti |
| `child.mate_rail(parent, axis='x')` | box/formicaio/arena con guide complementari | posa relativa lungo X o Y, inserimento campionato |
| `child.mate_key(parent, axis='x')` | formicaio con guide femmina corrispondenti | chiavi separate e relative parti di ritenzione generate dal planner esistente |
| `child.mate_vertical(parent, adapter, lower_index=0, upper_index=0)` | box/formicaio/arena/torre | raccordo passante superiore → inferiore, lungo +Z; indici da 0 tra i porti della singola faccia |
| `child.release_mate()` | — | rimuove il vincolo e i raccordi/chiavi gestiti, mantiene la posa corrente del figlio |

Le guide integrate devono essere complementari, dal basso, senza fermi superiori nel planner `rail`. Il planner `key` è per ora limitato ai formicai; riusa il planner delle chiavi delle precedenti release. I raccordi verticali sono rigidi e non portanti. La torre inferiore deve avere `top_plug=False` e bocchettone attivo. Il figlio torre deve avere `bottom_port=True`. Gli indici selezionano gli attacchi in ordine di lista: non riordinare gli attacchi già collegati senza verificare la destinazione. Diametri, giochi e quote del raccordo sono dichiarati esplicitamente; non sono automaticamente dedotti o modificati in caso di cambio di diametro. Per cambiare la specifica del raccordo, scollega e ricrea la relazione. Una copia della classe/istanza non copia le relazioni o i raccordi gestiti.

```python
rail = dict(style='dovetail', width=10, depth=4, flare=2, height=12, z=3)
Box = cad.define_assembly_generator(
    'ModuloBox', 'box_closure', width=100, length=80, height=30,
    wall=8, floor=3, lid=3, style='recess_adjustable', layout='assembly',
    vertical_ports=[dict(face='upper', x=12, y=0, diameter=14)],
    side_rails=[dict(rail, side='right', role='male')])
Arena = cad.define_assembly_generator(
    'ModuloArena', 'modular_outworld', width=120, length=100,
    side_rails=[dict(rail, side='left', role='female')], vent_count=8)
Tower = cad.define_assembly_generator(
    'ModuloTorre', 'tower_nest', bottom_port=True, top_plug=False, levels=7)
a = Box(name='A')
b = Arena(name='B', location=(300, 0, 0))
c = Tower(name='C', location=(600, 0, 0))
b.mate_rail(a)
c.mate_vertical(a, dict(lower_diameter=14, upper_diameter=10, bore=7,
                       lower_insert=2, upper_insert=2, bridge_height=5))
a.update(width=110, height=38,
         vertical_ports=[dict(face='upper', x=16, y=0, diameter=14)])
print(b.location, c.location) # (115.25, 0, 0), (-8, 0, 43)
```

Il progetto prima/dopo e lo script completo con export STEP/STL si trovano in `examples/persistent-xyz-demo`. I file STL sono in posa assemblata, non già organizzati per stampa.

## Liste indipendenti

I valori delle classi generator ora includono le liste JSON della ricetta, incluse liste vuote e valori null previsti dal modello. Per un'istanza legacy con soli scalari, i valori mancanti derivano dalla definizione; `parameters` mostra i default effettivi. Una lista passata in `.update(...)`, nel costruttore o in `.copy(...)` sostituisce la lista completa, senza modificare la classe o altre istanze. Le liste possono essere sostituite anche nelle transazioni parametriche. Ogni generatore applica i propri limiti e validatori (camere, guide, scassi, viti, ecc.). Le formule, gli ancoraggi aritmetici e i link tra quote rimangono numerici; non indicizzano liste. Gli ID delle parti sono derivati da ruolo e ordine: conservazione in caso di quote modificate a struttura invariata; riordinare parti omonime o cambiare cardinalità non fornisce identità semantica stabile.

```python
b2 = Box(name='Altro', location=(500,0,0),
         vertical_ports=[dict(face='upper',x=-20,y=5,diameter=14)])
b2.update(vertical_ports=[dict(face='upper',x=-15,y=10,diameter=14)])
```

## Comandi strutturati e GUI

`assembly_module_mate` accetta `instance`, `parent`, `mode` (`rail`, `key`, `vertical`), `axis` (`x`/`y` per le guide, `z` per verticale), `adapter` (solo Z), `lower_index`, `upper_index` (solo Z). L'API usa il servizio AssemblyClassService tramite TemplateService, come Python e le operazioni LLM. `assembly_anchor_release` libera anche le nuove relazioni. Il pannello Punti di aggancio contiene il comando XYZ, indici e JSON del raccordo; l'editor delle classi offre campi JSON per liste. GUI non verificata nel browser, build SvelteKit non disponibile.

## Architettura e integrità

- `domain/assembly_classes.py`: ModuleMate separato da NestMate e PointMate legacy. Firma della ricetta per riconoscere incoerenze, offset nominali, proprietà dei componenti gestiti, indici di porta. La firma è un controllo di coerenza, non una firma crittografica di autenticità.
- `services/assembly_classes.py`: verifica impronte dei membri, ricalcolo parent-first dopo propagazione dei parametri, riuso dei planner `rail_joints`, `nest_connector` e `xyz_ports`. Le parti gestite appartengono al figlio e hanno UUID deterministici, derivati dall'istanza e dal ruolo/indice. Vengono ricreate se cambia la ricetta, eliminate al rilascio, traslate assieme al figlio quando si sposta l'intera rete. Copia indipendente e migrazioni: non propagano implicitamente il vincolo; scollegare il figlio prima di migrare classe.
- `domain/models.py`: controllo in ricarica di ricette, posa nominale, presenza e posizione delle parti gestite, porte occupate e cicli. La ricarica non ripete gli sweep B-rep; la verifica completa avviene quando si crea/modifica la relazione.
- Limite 12 istanze collegate complessivamente e 400 oggetti CAD nel progetto. Una connessione in entrata per istanza, una per lato laterale o indice porta Z. Non sono supportati cicli, vincoli multipli, pose ruotate arbitrarie, orientamento automatico, aggiornamento live continuo, né collisioni con tutti gli oggetti indipendenti durante il montaggio. Il controllo finale include tutte le parti delle istanze partecipanti; il percorso d'inserimento è campionato per le singole coppie, non per l'intera sequenza di montaggio.
- Rollback in memoria in caso di incompatibilità geometrica o schema non valido. Non equivale a transazione database certificata. SQLModel reale, build completa, HTTP/browser, sicurezza e prove fisiche ancora da verificare.
