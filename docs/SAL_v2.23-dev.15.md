# SAL — Forma Maker Studio v2.23-dev.15

## Consegna
- Backup ZIP v3 dei piani spaziali persistenti aggiornati, con controllo impronte, output gestiti, cavi dipendenti e grafo; rifiuto sorgenti obsolete o alterate. Nuovo ID progetto e impronta ricalcolata; stesso contenuto CAD e stessi riferimenti locali. Anche gli snapshot dei checkpoint vengono ribindati, approvazioni azzerate.
- Compatibilità v1/v2, STEP/PDF e journal ripristino conservati. Riepilogo UI include conteggio piani (progetto + snapshot), messaggio per rigenerare piani obsoleti. Copia JSON semplice ancora bloccata. Porta configurabile mantenuta.
- 209 verifiche mirate: 134 frontend (1 nuovo), 8 nuovi Python spatial bundle e 67 regressioni Python (incluso launcher). TypeScript verificato, demo SQLite diretto e CadQuery: 4 STEP e 4 STL reimportati. Non regressione globale.
- Preflight fallito, SQLModel e dipendenze npm assenti; build Vite exit 127. Shim esterno SQLModel usato per import mirati, non incluso nel pacchetto. Repository principale SQLModel e UI reale non collaudati. Nessun deploy.

## SAL generale
Motori CAD/ECAD/Organic, contenitori, giunti, griglie, aperture, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti, percorsi guidati, salvataggi e gestione progetti conservati. Backup GLB, STEP/PDF collegati, checkpoint geometrici compatibili e piani spaziali aggiornati. Recupero offline esplicito conservato. Non backup integrale, non transazione globale, non certificazione geometrica o elettrica. Ricette ibride e modifiche progetto nei workflow, evidenze non migrabili, crash/blackout residui e blob condivisi orfani ancora aperti. Installazione, build, browser, test utenti, Windows/macOS e provider live aperti.

## Next step — v2.23-dev.16
Priorità: ambiente installabile, SQLModel reale, build Svelte, smoke API/browser su porta personalizzata; migrazione delle ricette ibride compatibili con nuova approvazione e verifica riferimenti locali; collaudo guidato utenti. Versione stabile subordinata ai gate, senza percentuali globali arbitrarie. Poi v2.23 unificazione, v2.24 stabilizzazione e v3.0 beta.
