# Verifiche e revisione mirata — v2.19.0-dev.12
Base: v2.19-dev.11. Modifiche: schema `SplineWall`, `nest_spline.py`, dispatch di `nest_paths.py`, modello TS, helper di anteprima e editor Svelte. Nessuna modifica alle ricette legacy. SAL generale separato.

## Risultati
- 9 test nuovi in `test_nest_spline.py`: passati in 4,65 s. Sessione finale di 59 test (9 nuovi + 50 precedenti) in 116,00 s: passati. La sessione isolata non si somma alla finale. Comando: `PYTHONPATH=/tmp/forma218shim:$PWD pytest -q tests/test_nest_spline.py tests/test_nest_paths.py tests/test_nest_fasteners.py tests/test_nest_grid.py tests/test_nest_maze.py tests/test_modular_nest.py` dalla cartella backend. CadQuery/OpenCascade reali, shim Pydantic per SQLModel non disponibile, non incluso nel progetto. Regressione integrale non eseguita.
- TypeScript mirato modelli, client e helper: riuscito. `npm run check` non riesce perché manca `svelte-kit`. Nessuna verifica del template Svelte/browser né di SQLModel/API HTTP reali.
- Demo `organic-nest-demo`: 5 STL + 5 STEP, tutti reimportati validi; differenza massima volume 2,26e-8 mm³. Le immagini derivano dai mesh esportati e dalla sezione a Z=5 mm. Nessuna prova fisica.

## Revisione del codice
Il campionamento adattivo viene condiviso fra parete e aperture. I due contorni usano le stesse normali campionate e interpolano gli stessi segmenti: evita tagli parziali dovuti a griglie diverse. Validazione dei punti, limiti di complessità, geometrie degeneri, profili non semplici, ingressi sovrapposti e contenimento; riutilizzo dei controlli di guide, viti, altre pareti e testimoni. La verifica della curvatura è campionata, non analitica universale; la Bézier è discretizzata nel B-rep e la soglia per sottocurva non garantisce una tolleranza fisica. Nessun nuovo motore o eval. Liste per definizione OOP, non modificabili per istanza via update scalare. L'anteprima numerica non sostituisce la verifica CAD.

Residui: rete persistente, quote individuali delle camere, verifica connettività, liste per istanza, aperture in Z, guarnizioni, sensori e idratazione, ventilazione, prove fisiche/anti-fuga. Resta il debito di sicurezza Python, persistenza, build e test end-to-end. Nessuna idoneità ad animali vivi certificata.
- Controllo dello script estratto di NestPathEditor con dichiarazioni stub delle rune Svelte: superato; il template non è verificato.
