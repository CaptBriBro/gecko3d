# SAL — Forma Maker Studio v2.23-dev.14

## Consegna
- Ripristino protetto da registro persistente SQLite e lock OS, ID preallocati, marker di proprietà, pubblicazione progetto per ultima. Recupero offline esplicito via `--recover-restores`, mantiene i progetti già pubblicati e ripulisce soltanto copie incomplete verificabili. Rifiuto DB mancante, diverso, non accessibile, record alterato, marker discordante o checkpoint estranei. Nessuna cancellazione automatica dei blob STEP/PDF condivisi.
- Porta personalizzabile e opzioni di avvio dev.13 conservate. Backup v1/v2 invariati. Windows/Linux/macOS hanno lo stesso launcher Python; Windows/macOS non eseguiti.
- 207 test mirati superati: 133 frontend, 55 backend (10 nuovi journal + 45 regressioni), 19 launcher (1 nuovo + 18 regressioni). TypeScript workflow/API verificato. Due processi terminati realmente con os._exit(77) prima e dopo commit del progetto; SQLite progetti di prova e checkpoint reali. Demo riusa backup GLB dev.12: 3 GLB e 1 checkpoint rimossi se non pubblicato; 3 GLB identici byte per byte e 1 checkpoint conservati se pubblicato; secondo recupero senza effetti.
- Preflight fallito, SQLModel e dipendenze npm assenti, Vite build exit 127. Shim SQLModel esterno per test backend; repository principale non verificato con SQLModel. Nessun collaudo browser, regressione globale, utenti, Windows/macOS, deploy.

## Stato generale
Motori CAD/ECAD/Organic, contenitori, giunti, griglie, aperture, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti, percorsi guidati, salvataggi e gestione progetti conservati. Backup GLB, STEP/PDF collegati e checkpoint compatibili, non integrale. Recupero esplicito offline consegnato per SQLite locale, non transazione globale, non garanzia di recupero da blackout. Restano blob condivisi orfani, spatial/ibridi/evidenze non migrati, vecchie copie senza journal, installazione, build, browser e test usabilità.

## NEXT STEP — v2.23-dev.15
Priorità gate installazione effettiva, build, API e database reale su porta personalizzata, smoke browser e collaudo principianti. Estendere backup alle dipendenze spaziali e ibride solo con validazione e conservazione dei dati. Poi v2.23 unificazione, v2.24 stabilizzazione e v3.0 beta subordinata ai collaudi. Conservare tutti i residui precedenti, nessuna percentuale globale arbitraria.
