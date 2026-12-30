# v2.18.0-dev.10 — Graphical Mixed Sketch Editor

Data: 6 dicembre 2026. Base: archivio dev.9. Incremento sperimentale, non beta.

## Verifiche effettive
- `cd frontend && npm run test:sketch`: 15 test Node, tutti superati, compilazione TypeScript del modulo di bozza e import transitivi. Test di arco orientato, geometria degenere, separazione loop, limiti, ID, vincoli e cancellazione protetta. Non sono test browser.
- Backend: `pytest -q tests/test_mixed_sketch.py tests/test_sketch_constraints.py tests/test_sketch_update.py tests/test_advanced_cad.py`: 76 superati in 3,70 s, con CadQuery/OpenCascade reali e shim SQLModel Pydantic esterno alla distribuzione (`PYTHONPATH=/tmp/forma218shim:.`). Non sommare ai 220 della dev.9. Nessuna nuova modifica geometrica backend.
- TypeScript isolato dello script estratto dal componente con dichiarazioni stub delle rune Svelte e client API: exit 0. Non è compilazione del template Svelte.
- Esempio `examples/graphical-sketch-demo`: JSON creato dalle stesse funzioni di click TypeScript, validato dal solver backend: 0 DOF locali, residuo 8,88e-16; volume 331,9468914507714 mm³; STEP reimportato valido, volume 331,9468914507774 mm³. STL e STEP inclusi.
- Installazione npm offline non riuscita (dipendenza adapter-static non in cache); tentativo online interrotto per timeout. `npm run check` non parte: `svelte-kit` assente. Build completa e browser non verificati; non dichiarare l'editor funzionante end-to-end.

## Revisione e scelte
Bozza locale separata dai dati sorgente, controllo di modifica concorrente del profilo durante la richiesta, cancellazione protetta delle entità vincolate, validazione server prima del caricamento JSON, limiti coerenti con il DTO. Le operazioni di disegno rappresentano soltanto semi geometrici per il solver. Il callback di applicazione non verifica l'intera timeline o la persistenza e non sostituisce il servizio di aggiornamento atomico. Il confronto sorgente riguarda il profilo, non la revisione completa di progetto. Nessun audit esaustivo. Ancora aperti: riselezione dei riferimenti, drag/undo e controlli grafici, SQLModel reale, API HTTP, build SvelteKit, browser, isolamento Python, autenticazione, suite integrale e prove fisiche. Il SAL percentuale non è aggiornato.
