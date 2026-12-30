# Multi-Source Formula Engine — v2.19.0-dev.4

Una quota numerica scrivibile di un'istanza assembly può dipendere da più parametri di altre istanze assembly. I collegamenti affini della dev.1 continuano a funzionare e mantengono lo stesso JSON. Le formule condividono `AssemblyInstance.parameter_links` e il comando `assembly_parameter_link`; non è necessario convertire i progetti precedenti. Le nuove formule non sono interpretabili dalle release precedenti.

## Python
```python
Plate = cad.assembly_class('Plate')
a = Plate(name='A', location=(40,0,0), m1_width=10)
b = Plate(name='B', location=(80,0,0), m1_width=8)
c = Plate(name='C', location=(140,0,0))
c.link_formula('m1_width', 'a + 2*b + 1', {
    'a': (a, 'm1_width'), 'b': (b, 'm1_width')
})
assert c.parameters['m1_width'] == 27
a.update(m1_width=15)
b.update(m1_width=12)
assert c.parameters['m1_width'] == 40
print(c.parameter_links)
c.unlink_parameter('m1_width')  # conserva 40
```
Richiede una classe Plate con il parametro `m1_width`. Vedere `examples/multisource-formula-demo/generate.py` per un esempio completo con generazione, esportazione e reimportazione.

## Comando condiviso API/LLM
```json
{"kind":"assembly_parameter_link","instance":"C","parameter":"m1_width","link":{"expression":"a + 2*b + 1","sources":{"a":{"source_instance":"A","source_parameter":"m1_width"},"b":{"source_instance":"B","source_parameter":"m1_width"}}}}
```
I nomi delle istanze vengono risolti in ID canonici al salvataggio. Gli alias devono corrispondere esattamente alle variabili dell'espressione. Massimo 16 alias, 200 caratteri e 80 nodi AST. Numeri, alias, + - * /, segni unari e parentesi; niente chiamate, attributi, potenze o codice Python arbitrario. Le sorgenti possono essere derivate e più alias possono riferirsi alla stessa istanza. Risultati intermedi di formula limitati a ±1e9, oltre ai vincoli del generatore geometrico. Divisione per zero ed espressioni non consentite sono errori.

## Propagazione e guardrail
Il grafo rimane a livello di istanza, con archi da tutte le sorgenti verso la destinazione. Le formule e i link affini sono ordinati insieme. Prima si valida la struttura del grafo, poi si valutano le quote con i valori aggiornati in ordine topologico. Il caricamento del progetto verifica anche la coerenza dei valori salvati. L'aggiornamento ricostruisce le parti e riconcilia gli accoppiamenti nel servizio condiviso; un errore non modifica il Project originale. Quote collegate in sola lettura; copie indipendenti; eliminazione/detach bloccati per tutte le sorgenti; unlink conserva il valore. La creazione e la rigenerazione che cambia una quota controllano le parti sorgenti e destinazione contro modifiche manuali. I fingerprint non garantiscono la validità di tutti gli export legacy.

## Interfaccia e limiti
Nel pannello Collegamenti parametrici scegliere Formula multisorgente, destinazione, istanze e quote, aggiungere gli alias e immettere l'espressione. Il backend è l'autorità di validazione. Non viene eseguito un solver nel browser. Il pannello è sperimentale: TypeScript di modelli e client verificato, ma SvelteKit/browser non disponibili nell'ambiente. Nessun sistema di unità dimensionali, link direttamente verso PCB o batteria ECAD, vincolo bidirezionale, solver continuo o transazione DB certificata. Cicli a livello di istanza rifiutati anche quando un grafo a livello di singola quota potrebbe essere aciclico. Ogni `update` è un comando distinto; una sequenza di due update non costituisce una transazione unica.
