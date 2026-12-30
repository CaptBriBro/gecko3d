# Composite Class Engine — v2.19.0-dev.2

Una definizione di assemblaggio `source=composite`, `version=2`, riutilizza definizioni di assemblaggio già registrate (snapshot, generatori o altre composite). I figli sono ricette, non istanze autonome; le parti generate appartengono all'istanza radice. Il nome di ciascuna parte contiene il percorso gerarchico. Non sono introdotti nuovi giunti interni né un secondo motore CAD.

## Python

```python
# Si assume che Plate sia una classe già registrata con quota m1_width.
Pair = cad.define_composite('Pair', [
    dict(id='left', template_id='Plate', expressions={'m1_width': 'width'}),
    dict(id='right', template_id='Plate', expressions={'m1_width': 'width'},
         location={'point': ['pitch', 0, 0]})
], parameters={'width': 10, 'gap': 4, 'pitch': 0},
   formulas={'pitch': 'width + gap'})
Device = cad.define_composite('Device', [
    dict(id='pair', template_id='Pair', expressions={'width': 'size'}),
    dict(id='cover', template_id='Plate', expressions={'m1_width': '2 * size'},
         location={'point': [0, 0, 8]})
], parameters={'size': 10})
a = Device(name='A', location=(40, 0, 0))
a.update(size=15)
print(a.parameters, a.parts)
```

Il metodo ritorna la normale classe Python associata alla definizione. `copy`, `update`, `link_parameter`, `attach` e le altre API d'istanza usano i servizi esistenti. Il figlio non è un handle autonomo: per modificarlo esporre un parametro pubblico e collegarlo tramite `expressions`. La composizione non implementa ereditarietà Python né override dinamici delle definizioni.

## Contratto dati

- `parameters`: mappa numerica pubblica, finita, massimo 100 parametri, valore assoluto <= 1e9. `formulas` usa le formule interne già supportate, con destinazioni dichiarate in `parameters`. Le quote derivate non sono modificabili direttamente.
- `children`: 1–32 ricette ordinate, `id` locale univoco e stabile, `template_id` riferito a una classe di assemblaggio esistente. Il comando di definizione risolve nome/ID al riferimento canonico; l'import di una definizione salvata usa ID esatti.
- `values`: override costanti per parametri figli; `expressions`: formule aritmetiche nel namespace del genitore. Non si può definire lo stesso parametro in entrambe le mappe. Niente funzioni, accessi ad attributi o esecuzione Python. Il generatore figlio valida i propri tipi e vincoli. Interi esatti provenienti da formule sono convertiti in int; valori frazionari per quote intere sono rifiutati dal generatore.
- `location.point`: XYZ locali, numeri o formule nelle quote del genitore, mm. Si somma la traslazione del genitore; non sono supportate rotazioni locali dei figli. Le pose e i giunti dell'istanza radice usano i servizi esistenti.
- DAG delle definizioni: rifiuto cicli e riferimenti mancanti anche al caricamento del progetto. Limite 8 livelli (foglia inclusa), 100 foglie e 100 parti generate per composizione; si applica anche il limite globale esistente di 400 oggetti. La registrazione/import valida la geometria di default; il caricamento JSON verifica struttura e grafo, non riesegue tutta la geometria delle definizioni inutilizzate.
- Le parti e i riferimenti interni vengono generati dal motore esistente. ID deterministici dal percorso degli ID figli e dai ruoli della foglia: stabili per percorso e topologia invariati, non promessa di identità universale dopo cambi di topologia. Tagli e giunzioni interni a ciascuna foglia sono mantenuti; operazioni booleane fra figli distinti non sono supportate dal contratto.
- Ricostruzione e validazione dei solidi prima di restituire la copia; protezione fingerprint dei membri e delle dipendenze esterne booleane/split già gestite. Rollback in memoria, non transazione DB. Le collisioni sono avvisi del servizio esistente, non una garanzia di montabilità. Nessun aggiornamento automatico CAD/ECAD o controllo unità.

## GUI e comandi strutturati

Nel pannello Classi di assemblaggio multicomponente → Definisci classe composita (sperimentale), indicare il nome e incollare la ricetta JSON con `parameters`, `formulas`, `children`. Il backend valida; poi istanziare/modificare dal pannello già esistente. Non è un editor grafico ad albero; compilazione SvelteKit e browser non verificati.

```json
{"kind":"assembly_composite","name":"Pair","parameters":{"width":10},"children":[{"id":"left","template_id":"Plate","expressions":{"m1_width":"width"}},{"id":"right","template_id":"Plate","expressions":{"m1_width":"width"},"location":{"point":["width+4",0,0]}}]}
```

Il comando è nello schema template/LLM e usa la stessa validazione. Non dedurre dimensioni o unità. Anteprima e approvazione come per gli altri comandi.

## Portabilità e compatibilità

Importare le definizioni foglia prima delle composite, preservando gli ID, oppure trasferire l'intero progetto JSON. L'export di una singola definizione non include automaticamente le dipendenze transitive. Non esiste ancora un registro di revisioni delle definizioni né una migrazione delle istanze fra revisioni. Le definizioni legacy v1 caricano con campi compositi vuoti; gli hash storici di stato li omettono. Non è garantita la lettura del nuovo JSON da release precedenti. Rigenerare le proposte AI pendenti dopo l'aggiornamento dello schema.

Esempio completo e riproducibile: `examples/composite-classes-demo/generate.py` (da root: `PYTHONPATH=backend python examples/composite-classes-demo/generate.py`). Due progetti JSON, sei STL e sei STEP, misure in `results.json`.
