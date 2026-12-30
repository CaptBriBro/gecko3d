# Forma Maker Studio — v2.18.0-dev.7

Base: archivio integrale v2.18.0-dev.6. Data: 6 dicembre 2026. Incremento di sviluppo, non beta.

## Verifiche effettive
- 145 test mirati passati in 19,79 s, 31 nuovi casi in `test_feature_pattern.py` e 114 precedenti. Il totale non va sommato a quelli storici. Log allegato `VERIFICATION_v2.18-dev.7-tests.txt`.
- CadQuery 2.8.0 / OpenCascade effettivi. SQLModel non disponibile: shim locale `SQLModel = pydantic.BaseModel` nel PYTHONPATH di test, non distribuito. Persistenza e API HTTP non certificate.
- Type checking TypeScript mirato di `models/parametric.ts`, `models/mechanical.ts`, `services/api.ts` e import transitivi: exit 0. Non è compilazione di componenti Svelte o build SvelteKit.
- Test: lineare, circolare, specchio, loft/sweep, delta additivo, sorgente tagliata dal bordo, copie parziali/sovrapposte, riferimenti non validi, budget, delta misto, round trip JSON/STEP, comando deterministico, LLM strutturato, classe Python con aggiornamento della quota e rollback.
- Demo `examples/feature-pattern-demo`: corpo 30×20×4 mm, tre fori, diametro 2→3 mm. Volume 2362,300888→2315,176998 mm³; ID corpo conservato. STEP reimportati validi, volume invariato entro 1e-5 mm³; STL generati. Immagine ottenuta tramite tassellazione dei solidi STEP reimportati.

Comando da `backend/` con dipendenze reali installate:

```sh
PYTHONPATH=. pytest -q tests/test_feature_pattern.py tests/test_mixed_sketch.py tests/test_sketch_constraints.py tests/test_sketch_update.py tests/test_advanced_cad.py tests/test_parametric.py tests/test_spatial_export.py tests/test_spatial_dependencies.py tests/test_assistant.py tests/test_templates.py
```

Nell'ambiente corrente `PYTHONPATH=/tmp/forma218shim:.`.

## Revisione del codice
Il vecchio pattern duplicava un utensile esplicito, non una feature. La nuova modalità evita copie di quote o dipendenze circolari: solo riferimenti all'indietro, ID stabili, delta prima/dopo, budget massimo 96 copie associative attive per corpo. Si verificano entrambe le differenze per non confondere volume netto con modifica monotona. La copia deve trasferire l'intero delta e lasciare un solido unico valido; non è accettata una copia senza effetto o parziale. Le sorgenti automatiche e le ricette collegate non sono ammesse come seed. Il comando condiviso conserva il progetto originale in caso di errore, verificato anche con una classe Python. I precedenti pattern espliciti rimangono invariati. L'editor timeline limita cancellazione, disattivazione e riordino della sorgente; il backend è l'autorità. Il percorso GUI generico conserva bozze anche geometricamente non valide (mesh mostra errori); non è un aggiornamento atomico generale. Non eseguito audit esaustivo di tutti gli altri percorsi di editing. Le protezioni del servizio meccanico non equivalgono a un controllo globale di ogni editor.

## Scelte e limiti
Replica del delta effettivo, non riesecuzione parametrica su una nuova faccia. Una sorgente singola e monotona; fillet/chamfer e altre sorgenti consentite non sono tutte certificate con ogni topologia. Esclusi shell, thread, face_* e pattern annidati; nessuna ripetizione di gruppi o trasformazione fra corpi. Massimo 32 elementi per pattern incluso l'originale; massimo 96 copie attive per corpo. Nessuna garanzia di tempi di calcolo o robustezza per geometrie complesse. Nessun miglioramento all'isolamento Python (criticità di rilascio), persistenza SQLModel, build/frontend/browser o validazione fisica. Rimangono editor grafico misto, loop multipli, riferimenti topologici più robusti e regressione completa. Non aggiornate le percentuali del SAL, che sono stime progettuali.
