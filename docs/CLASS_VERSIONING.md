# Class Versioning Engine — v2.19.0-dev.3

## Modello
Ogni revisione è una nuova `AssemblyDefinition` con ID e nome univoci e `predecessor_id` canonico. `version` rimane il formato della ricetta (1 snapshot/generator, 2 composite), non il numero di revisione. Le istanze e i figli compositi continuano a riferirsi all'ID preciso della loro definizione. La creazione non aggiorna automaticamente alcuna istanza. Sono ammessi rami della stessa genealogia; cicli, predecessori assenti e cambi di formato sono rifiutati. Le definizioni coinvolte nella genealogia non possono ricevere nuovi anchor in-place tramite `assembly_anchor_define`: occorre una revisione.

## Python
```python
Unit = cad.assembly_class('Unit')
V2 = Unit.revise('UnitV2', formulas={'out': 'width * 2'})
print(Unit.compare_revision(V2))
a = cad.assembly_instance('A')
a = a.migrate(V2)  # restituisce il nuovo handle di classe
print(a.definition_id, a.parameters)
a = a.migrate(Unit)  # ritorno esplicito, non undo storico
```
`revise(name, **changes)` sostituisce campi interi: members, recipe, formulas, bindings, anchors, parameters, children. Non è un merge ricorsivo; fornire l'intero campo. `compare_revision` confronta campi delle definizioni (non geometrie o compatibilità garantita). `migrate` conserva valori scrivibili correnti e ricalcola i derivati; eventuali override espliciti sono ammessi solo su quote scrivibili non collegate. Il nuovo handle restituito ha la classe Python della revisione destinazione; `definition_id` su istanza legge lo stato corrente.

## Comandi condivisi
- `assembly_revise`: `template`, `name`, `changes`.
- `assembly_migrate`: `instance`, `template`, `values` (opzionale).
Usare il normale servizio template/API/approvazione LLM. Il pannello sperimentale consente di inserire i campi JSON da sostituire e scegliere una revisione della stessa genealogia. Il backend è autoritativo per tutti i controlli. Importare predecessori e dipendenze composite con i loro ID originali prima delle revisioni; esportare una singola definizione non include automaticamente le dipendenze.

## Compatibilità e garanzie limitate
Migrazione di una sola istanza per comando, all'interno della stessa genealogia. Stessa interfaccia di parametri e stesse chiavi derivate; tipi compatibili; stessi binding snapshot, ID/ordine/tipo delle feature, struttura dei membri, tipo generatore e ID dei figli compositi. Non è una migrazione strutturale arbitraria; per adottare un nuovo ID figlio in una composita si può creare una nuova definizione e istanziarla, ma la migrazione della vecchia è rifiutata. I giunti lineari/rotazionali attivi e le trasmissioni devono essere rimossi prima; gli agganci puntuali vengono verificati dal servizio condiviso. Dirty members e dipendenze booleane/split esterne sono bloccati. Gli ID di corpo e istanza rimangono invariati nei casi supportati. Propagazione dei link e verifica degli agganci precedono la restituzione della copia di Project; errori non modificano il progetto in input. Il ritorno a una revisione precedente usa le quote correnti: non ripristina automaticamente valori storici o l'intero progetto. Non è una garanzia di identità topologica universale, transazione DB, audit trail immutabile o migrazione massiva. Non sono incluse revisioni di classi monocomponente TemplateDefinition o dei modelli ECAD.

## Esempio verificato
`examples/class-versioning-demo/generate.py` genera A con width=12, B con width=10, crea UnitV2 e migra solo A (formula out=2*width); quindi ritorna a Unit. A: 288 → 576 → 288 mm³, B: 240 mm³ costanti. Sei STEP reimportati con volume concordante e solidi validi. JSON e STL inclusi.
