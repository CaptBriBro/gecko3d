# Verifica v2.10 — Mounting & Iris Drive Interface

- `tests/test_mounting.py`: 9 passed in 27.13 s. Test su mozzi con diversi fori, rifiuto di pareti insufficienti, sede cuscinetto, riferimento non stampabile, equivalenza servizio / Python / proposta LLM, copie parametriche e tre pose del disco iride con presa integrata.
- `tests/test_shaft_motion.py tests/test_drives.py`: 22 passed in 34.68 s. Totale 31 test distinti; non è una regressione integrale.
- 52 componenti Svelte compilati individualmente, 0 errori e warning del compilatore; non equivale a type checking/build completa.
- Python dimostrativo eseguito tramite Bridge: 32 oggetti (2 mozzi, 1 sede, 1 riferimento commerciale, 28 pezzi iride); actuation finale 0.5.
- 30 STL e 30 STEP effettivamente esportati (1 mozzo, 1 supporto, 28 pezzi iride). Cinque progetti JSON con posa assemblata. Rendering ottenuti da tessellazione B-rep. Non stampati fisicamente.
- Test eseguiti con CadQuery/OpenCascade, Pydantic e Shapely reali; SQLModel non disponibile, sostituito esclusivamente nei test isolati da shim Pydantic esterno, non incluso nel pacchetto. Build SvelteKit completa, persistenza SQLModel, browser e provider LLM effettivo non verificati.

## Geometrie dimostrative

Mozzo Ø28 mm prima delle spianature, altezza 10, foro D nominale 6, gioco radiale 0.15, spianatura 1.5, fessura 1.2, foro vite 3.2. Un solido valido. Non verificati flessione, precarico, forza o fatica. Vite e dado non inclusi.

Supporto 42 × 42 × 10 mm per cuscinetto nominale 8 × 22 × 7, sede 22.30 mm, battuta 3 mm, apertura posteriore 10 mm, quattro fori Ø3.4 su interassi 31 × 31. Controllo B-rep nominale: volume interferenza zero. Cuscinetto di riferimento escluso dalla produzione. Verificare appoggio sull'anello esterno reale: il riferimento non modella sfere o anelli separati. Ritenzione assiale anteriore e carichi non validati.

Iride curvata Ø80, apertura nominale Ø40, 6 lamelle, 28 pezzi. Presa cilindrica integrata Ø3 × 7 sul disco. Controllo B-rep completo e zero interferenze rilevate nelle tre pose 0%, 50%, 100%. Controllo campionato, non continuo. La presa non è un collegamento cinematico al motore; non sono inclusi biella, servo o supporto motore. Non garantisce resistenza, montabilità o tenuta ottica.

## Attività non svolte

Vite senza fine, cinghia effettivamente dentata, motorizzazione completa dell'iride, animazione, ottimizzazione elettronica volumetrica; regressione completa e verifiche integrate restano da svolgere. Nessuna certificazione di stampa o sicurezza meccanica.
