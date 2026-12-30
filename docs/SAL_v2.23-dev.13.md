# SAL — Forma Maker Studio v2.23-dev.13

## Consegna corrente
- Avvio locale configurabile richiesto dall'utente: script Windows e Unix con launcher Python comune, porta 8765 di default, argomento --port/--porta o posizione, FORMA_PORT, --ask, --check, --no-install. Controllo porta libera prima della preparazione e prima di Uvicorn. Frontend statico e API sulla stessa porta, proxy sviluppo configurabile. Loopback soltanto.
- Backup v2 con STEP e PDF direttamente collegati ai componenti, anche negli snapshot dei checkpoint. Manifest esplicito, hash, validazione dei riferimenti, reimport STEP e conteggio pagine PDF, deduplica globale senza sovrascrittura. Compatibilità v1 verificata anche sul file dimostrativo effettivo dev.12. Migliorata la pulizia del namespace checkpoint nei fallimenti conosciuti, conservazione su esito ambiguo. Non transazione globale e non recovery crash automatico.
- 196 test mirati superati: 133 Node (1 nuovo), 45 backend (11 nuovi + 34 regressioni), 18 launcher (tutti nuovi). TypeScript API exit 0. Uvicorn reale su porta locale alternativa con app ASGI di prova; non l'app Forma integrale. Test Windows non eseguiti. Demo STEP 2×3×1 mm, volume 6 mm³, PDF sintetico 1 pagina; file recuperati identici. Route isolate e SQLite checkpoint reali, repository principale e documenti/STEP simulati, shim SQLModel esterno.
- Preflight fallito: porta 8080 occupata nell'ambiente; con porta libera manca SQLModel e frontend dipendenze. Vite build exit 127. Nessun browser, regressione globale, prova con utenti o deploy.

## Stato generale
Motori CAD/ECAD/Organic, contenitori, giunti, griglie, aperture, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti, percorsi guidati, salvataggi e gestione progetti: incrementi storici conservati. Backup GLB, STEP/PDF collegati e checkpoint compatibili consegnato, non backup integrale. Evidenze con hash/documento, dipendenze spatial/ibride, registri globali e azioni project_patch/organic_enclosure non migrati. Rischio orfani dopo crash e blob globali non referenziati; non rimuovere automaticamente. Nessuna percentuale globale arbitraria.

## NEXT STEP — v2.23-dev.14
Gate di installazione effettiva, build e avvio completo su porta personalizzata, smoke test API+DB e browser, prove con utenti non esperti; recupero crash con journal persistente e verifica dipendenze spatial/ibride. Poi v2.23 unificazione, v2.24 stabilizzazione e v3.0 beta subordinata ai collaudi. Semplicità, conservazione del lavoro e scelta porta restano requisiti permanenti.
