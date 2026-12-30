# Collegamenti parametrici fra istanze — v2.19.0-dev.1

Il grafo collega parametri di istanze di classi assemblaggio già esistenti, anche di definizioni differenti. Un link è memorizzato nella destinazione: `parameter_links[target] = {source_instance, source_parameter, scale, offset}`. Il riferimento persistito è l'ID sorgente, non il suo nome. L'operazione accetta un nome univoco o ID già esistente. Ogni quota ha al massimo un link in ingresso. Sono ammesse più quote collegate nella stessa istanza e catene/fan-out fra istanze.

## Semantica e sicurezza

- `target = source * scale + offset`. Numeri finiti, fattore tra −1e6 e 1e6, offset e risultato tra −1e9 e 1e9. Nessuna conversione automatica di unità: verificare compatibilità prima di collegare. Non sono ammessi booleani/stringhe come quote. Non si può collegare un parametro derivato interno alla destinazione; una proprietà derivata può essere sorgente. Un generatore con parametro intero non accetta un valore frazionario.
- Il DAG è a livello di istanza: cicli fra istanze sono rifiutati anche se le singole quote non costituirebbero un ciclo matematico. Ordine deterministico dalle sorgenti ai destinatari, rigenerazione delle geometrie cambiate, formule interne poi riconciliazione dei mate. Il controllo dei valori usa tolleranza assoluta 1e-8.
- Le geometrie rigenerate sono validate; i member ID rimangono stabili per ruoli/topologia invariati. Sono conservati i guardrail esistenti sulle dipendenze booleane e split esterne e sui fingerprint dei membri. L'input non viene modificato se il comando fallisce; non è una transazione del database. I link non impongono clearance o resistenza meccanica.
- Modifica diretta della quota collegata rifiutata. Scollegare conserva il valore corrente e il fingerprint, anche se la parte è stata modificata manualmente. Una copia è indipendente. Eliminare o staccare un'istanza richiede la rimozione dei suoi link entranti e uscenti.
- La validazione JSON verifica riferimenti e valori, non riconcilia automaticamente modifiche manuali dei solidi fuori dal servizio; la protezione fingerprint si applica al momento della rigenerazione. Non è un solver permanente né una garanzia per tutti i percorsi legacy di esportazione. Nessuna integrazione CAD/ECAD o composizione di definizioni annidate in questa release.

## GUI (sperimentale)

Nel workbench CAD, aprire Classi di assemblaggio multicomponente → Modifica/copia/collega → Collegamenti parametrici fra istanze. Selezionare quota destinazione, istanza e quota sorgente, fattore e offset. Confermare `Collega e rigenera`. La quota è rimossa dall'elenco modificabile e compare nel pannello con valore corrente e link. `Scollega quota` conserva il valore. La build SvelteKit e il comportamento browser non sono verificati.

## Comandi strutturati (template)

```json
{"kind":"assembly_parameter_link","instance":"B","parameter":"m1_width","link":{"source_instance":"A","source_parameter":"m1_width","scale":2,"offset":1}}
```

```json
{"kind":"assembly_parameter_unlink","instance":"B","parameter":"m1_width"}
```

Usare lo stesso endpoint template e lo schema di proposta LLM; preview/review del candidato come per gli altri comandi. Per Python vedere `PYTHON_SCRIPTING.md`. Il kit `examples/parameter-links-demo` contiene `generate.py` (riproducibile con dipendenze reali installate), due progetti JSON, risultati misurati e i sei solidi in STL/STEP. Eseguire dalla root: `PYTHONPATH=backend python examples/parameter-links-demo/generate.py`.

## Compatibilità

Le definizioni versione 1 non cambiano. Un progetto privo di link carica con mappe vuote; gli hash storici di stato omettono le nuove mappe vuote. Nuove proposte AI devono essere generate con il nuovo schema; non riusare una proposta in attesa con base hash precedente. Progetti salvati con link non sono retrocompatibili con versioni che non li conoscono. La correzione del remapping dei pattern associativi preserva le sorgenti nelle nuove istanze; non ricostruisce istanze storiche già non valide.
