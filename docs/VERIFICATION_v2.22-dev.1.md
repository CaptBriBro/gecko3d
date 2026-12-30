# Verifiche — v2.22-dev.1

## Test effettivamente eseguiti

- Regressione cumulativa: 636/636 in 268,31 s (603 casi della dev.9.3 + 8 casi dell'assistente preesistente inclusi in questo ciclo + 25 nuovi). Eseguita prima dell'ultimo controllo di corrispondenza del report interno ZIP.
- Variante finale: 26/26 test dedicati in 14,50 s, con il nuovo caso di rifiuto del kit con report discordante. Complessivamente 637 casi distinti coperti con due esecuzioni; non 637 in una singola esecuzione. La variante finale modifica soltanto il coordinatore e il suo test, non i motori di regressione.
- Comandi: `PYTHONPATH=/tmp/f93shim bash docs/VERIFICATION_v2.22-dev.1-suite.sh` e `PYTHONPATH=/tmp/f93shim:backend python -m pytest -q backend/tests/test_unified_designer.py`. SQLModel assente: shim esterno di test `from pydantic import BaseModel; SQLModel=BaseModel`, non incluso. Nessun test DB reale o suite integrale del repository.
- Copertura nuova: schema discriminato, assenza di codice arbitrario, metadati e trasferimento, hash contesto/prompt/revisione, consenso, provider strutturato simulato, richieste incomplete, asset di altro progetto, aggiornamento CAD/ECAD e undo, blocchi elettrici, sei lavorazioni mesh (segmentazione, shell, cavità, griglia, reticolo, canale), organic enclosure, fluidica CAD (tubo e riduttore), analisi e print job, anteprima non persistente, archivio con parent, esportazione e rifiuto report divergente, route isolate. Nessun provider reale, nessun invio remoto o credito consumato.

## Dimostrazione finale

Sei proposte manuali revisionate e applicate/esportate con il coordinatore, non output di un LLM reale. Quattro STEP, cinque STL, tre GLB (compresa la sezione del reticolo), un 3MF reimportati: 13 geometrie. I due esempi ECAD sono progetti distinti. Nel primo vengono rigenerati due solidi CAD a seguito della modifica della posa di U2; le specifiche elettriche nominali restano da confermare. Il vano organico ha ingombro 69,62 × 26,08 × 30,15 mm e texture preservata; il taglio illustrativo della tavola viene calcolato dal renderer. La sequenza reticolo→analisi→print job utilizza lo stesso derivato, due drenaggi, volume rimosso 13,014%, 100% nuovi vuoti comunicanti sulla griglia, 5,814% voxel materiali segnalati per spessore di 3 mm, 3MF orientato 64 × 44 × 42 mm. Originali conservati; reticolo drenato neutro. Rendering CPU delle geometrie, non screenshot del browser. Risultati e ricette in `examples/unified-designer-demo/`.

## Frontend e residui

TypeScript mirato ai modelli e client API: exit 0. `npm run build`: exit 127 (Vite assente). Componenti Svelte non collaudati; nessuna integrazione live con provider, Tripo, DB, slicer o ngspice. Nessuna certificazione di stampa, resistenza, tenuta, comportamento elettrico o montaggio fisico. Hash di coerenza, non autenticazione o lock DB; non ancora pianificazione multi-step/multimodale o anti-replay. Vedi manuale e roadmap.
