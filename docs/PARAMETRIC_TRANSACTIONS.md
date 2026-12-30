# Transazioni parametriche — v2.19.0-dev.6

Il comando strutturato `assembly_transaction` accetta fino a 32 aggiornamenti di istanze assembly, con `updates=[{instance,values}]`, `refresh_electronics` e `spatial`. Almeno un'operazione è obbligatoria. Le istanze sono risolte a ID canonico e non possono comparire due volte. Quote collegate/derivate, sorgenti mancanti, parti modificate manualmente e dipendenze esterne sono protette nei percorsi esistenti. Il servizio opera su copia: accumula le quote sorgente, acquisisce eventuali snapshot elettronici, propaga il DAG una volta in ordine source-first e riconcilia gli accoppiamenti; infine rigenera esplicitamente le dipendenze spaziali richieste. Se fallisce non restituisce né applica il candidato. Se i link ECAD o il piano spaziale risultano ancora obsoleti, il comando fallisce.

```python
updates = [dict(instance='A', values={'m1_width':25}),
           dict(instance='B', values={'m1_width':20})]
preview = cad.parametric_transaction(updates)
print(preview['parameters'], preview['interference'])
cad.parametric_transaction(updates, apply=True, expected_base=preview['base_hash'])
# In un progetto già predisposto per le ricette spaziali:
cad.parametric_transaction(updates, refresh_electronics=True,
    spatial={}, apply=False)
```

`apply=False` è l'anteprima non distruttiva; `expected_base` opzionale protegge da cambiamenti intervenuti dopo l'anteprima. `spatial=None` non richiede una rigenerazione; `{}` riusa un piano esistente; è possibile passare i campi di SpatialDependencySettings (ad es. poses). I valori elettronici vengono acquisiti dal progetto corrente: il comando non modifica direttamente i dati di catalogo. Il rapporto interferenze del TemplateService è consultivo, non una garanzia di assenza di collisioni globali. Rollback in memoria, non transazione database. L'API di comando e lo schema LLM condividono il servizio; non è stato aggiunto un nuovo pannello GUI per transazioni. Build, HTTP e DB reali non verificati.

Esempio `examples/parametric-transaction-demo/generate.py`: C=A−B+2; da A=B=10,C=2 a A=25,B=20,C=7. Aggiornare solo B per primo sarebbe invalido; la transazione riesce. Sei STEP verificati.
