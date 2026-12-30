# Verifiche e revisione — v2.19.0-dev.1

Base: ZIP completo v2.18.0-dev.11, 1.316 file. Sviluppo incrementale dei collegamenti parametrici numerici fra istanze, condiviso dal backend, Python, API template e comandi LLM. Frontend sperimentale.

## Esito effettivo

- 134 test mirati superati in 71,01 s: 21 casi nuovi, 113 regressioni. Suite: test_parameter_links, test_assembly_classes, test_templates, test_interference_formulas, test_revolute, test_shaft_motion, test_feature_pattern, test_assistant, test_composite_coupling, test_advanced_coupling, test_face_rebind, test_spatial_dependencies. Il log è allegato. CadQuery 2.8.0/OpenCascade reali; SQLModel non disponibile, sostituito solo nell'ambiente dei test da `SQLModel=BaseModel` (Pydantic). Non è una verifica di persistenza DB né di API HTTP.
- `tsc` mirato su `assemblyClasses.ts`, client API e import transitivi: exit 0. `npm run check`: exit 127, svelte-kit non trovato. Il componente Svelte nuovo non è stato compilato né testato nel browser.
- Demo effettiva eseguita via handle OOP Python, A 10→15 mm, B 21→31 mm, C 10,5→15,5 mm. Sei STL e sei STEP, sei STEP reimportati validi con volumi concordanti a 1e-5 mm³; ID stabili. Log risultati in `examples/parameter-links-demo/results.json`.
- I file originali della dev.11 sono tutti conservati; 14 modificati prima dell'aggiunta del report, nessuno rimosso. Nuovi file: test, pannello, manuale, report/log ed esempio. L'archivio finale viene verificato con CRC.

## Revisione del codice precedente

**Correzione concreta:** `AssemblyClassService.build` rimappava `feature.id` senza rimappare `feature_pattern.source_id`. Una definizione con pattern associativo poteva essere valida, ma la sua istanza fallire perché la sorgente non esisteva più. Ora la mappa old→new viene costruita prima di riscrivere gli ID; anche `source_id` viene rimappato, mentre i percorsi di binding nella definizione originale non cambiano. Test di regressione con foro e tre copie, modifica diametro e volume B-rep.

**Guardrail aggiunti:** rifiuto cicli, sorgenti mancanti, destinazioni non numeriche/derivate, sovrascrittura diretta di quota collegata, cancellazione/scollegamento di istanze ancora referenziate. Rollback in memoria su geometria non valida, gruppi modificati manualmente e dipendenze esterne booleane/split; i fingerprint di un gruppo manualmente modificato non vengono aggiornati dallo scollegamento di una quota. Copie indipendenti. Persistenza JSON e compatibilità snapshot senza link. Verificata parità del comando Python/LLM e percorso undo, non una transazione del database. Ricostruzione delle formule interne e riconciliazione dei mate dopo la propagazione.

## Decisioni e limiti

DAG a granularità di istanza, una sorgente per quota e relazione affine, nessun solver universale o conversione dimensionale. Scelta conservativa: rifiuto cicli anche quando singole quote potrebbero formare un grafo aciclico. Le modifiche dirette delle geometrie fuori dal servizio non vengono riconciliate automaticamente; guardia fingerprint durante la rigenerazione. Non introdotta una protezione universale degli export per i link. I controlli delle dipendenze esterne non coprono necessariamente tutte le ricette legacy. Le interferenze sono advisory. Il nuovo campo modifica il modello canonico completo; le proposte AI pendenti vanno rigenerate. Le definizioni v1 e gli hash storici di stato senza link restano compatibili. Nessuna garanzia di apertura di nuovi JSON con release precedenti.

Aperte: isolamento della console Python (critico), autenticazione, SQLModel reale e migrazioni, HTTP, build SvelteKit e browser, regressione integrale, performance e prove fisiche. Nessun audit esaustivo. Prossimo incremento: classi composite annidate, con validazione delle definizioni e composizione di istanze; successivamente versionamento, espressioni multi-sorgente, integrazione CAD/ECAD. Non promuovere a beta prima delle verifiche reali.
