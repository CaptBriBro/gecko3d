# Forma Maker Studio v2.13 — verifica

Base: archivio v2.12. Incremento: ottimizzazione deterministica di pose ortogonali e involucro statico parametrico. Le funzionalità precedenti sono conservate, non nuovamente certificate.

## Controlli eseguiti

- `pytest -q tests/test_package_optimizer.py tests/test_spatial_package.py tests/test_placement.py tests/test_enclosure.py tests/test_assistant.py` → **32 passed in 13.85s** (6 nuovi, 26 precedenti). CadQuery 2.8/OpenCascade reale; SQLModel non disponibile, sostituito esclusivamente nel percorso dei test con `from pydantic import BaseModel as SQLModel`. Nessuno shim distribuito.
- Nuovi test: ottimizzazione con vincoli dimensionali che impongono orientamento verticale, rifiuto configurazione impossibile, determinismo, serializzazione, conservazione layout/netlist, unità bloccate e CAD fisso, geometria e dimensioni del case, rifiuto sovrapposizioni e case esistente, equivalenza servizio diretto / Python / comando strutturato. L'interfaccia GUI chiama i medesimi servizi; il browser non è stato eseguito.
- `CadService.script` eseguito sul progetto dimostrativo iniziale con `examples/package-optimizer-demo/example.py`: completato, 2 oggetti CAD finali. Il comando Python di proposta è non mutante di default.
- 53 componenti Svelte compilati individualmente (0 errori, 0 avvisi Svelte); TypeScript strict sui modelli placement.ts e assistant.ts con uscita 0. Non è una build SvelteKit completa.
- `examples/package-optimizer-demo/render.py`: quattro progetti JSON (iniziale, ottimizzato, case chiuso, case con coperchio nascosto), rendering dalle mesh reali del servizio, 2 solidi validi esportati in STL e STEP; nessuna sovrapposizione conservativa rilevata nei quattro studi.

## Esempio

- Dati sintetici: sensore 26×34×5, ingombro batteria 16×10×6 e controller 18×12×4 mm. Rendering schematico, non modelli commerciali.
- Prima: 86×49×6 mm, AABB 25.284 mm³, area in pianta 4.214 mm². Dopo: 13×26×36 mm, AABB 12.168 mm³, area 338 mm². Riserva 2 mm, limiti 35×28×50 mm; 648 tentativi. Riduzione volume 51,87%, area 91,98%. Criterio di ricerca volume, non fabbricabilità.
- Case: 21×34×44 mm, margine 2 mm, pareti/fondo/coperchio 2 mm. Due solidi indipendenti in posa montata. Una rete inter-unità rimane non instradata, senza falso percorso. Nessun supporto, apertura, fissaggio o ritenzione.

## Limitazioni

Ricerca euristica su massimo 10 unità, fino a 6 orientamenti ortogonali, tre ordinamenti; non prova tutte le pose. Il CAD fisso è trattato come AABB per la ricerca, quindi alcune configurazioni possibili possono essere scartate. Il margine non è una distanza globale certificata; il controllo finale riguarda ingombri ECAD conservativi e solidi CAD, non la geometria di tutti i componenti o il contatto fra tutte le coppie CAD. Il case è un involucro statico, non include keepout, cablaggi o verifiche di inserimento, dissipazione, connessione o resistenza. La rigenerazione non è automatica. Case già presenti rifiutati per evitare sovrascritture. Rimangono sospesi case planare, routing inter-unità ed export PCB con pose 3D attive. Regressione integrale, SQLModel reale, API/persistenza, build completa, browser, LLM live e prove fisiche non verificati.
