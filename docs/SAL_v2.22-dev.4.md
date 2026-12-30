# SAL — Forma Maker Studio v2.22-dev.4

## Consegna corrente
- Persistenza checkpoint locale SQLite (snapshot progetto, piano, approvazioni, asset radice, manifest facoltativo), ricarica e ripresa del prossimo nodo con ricalcolo dei token. Salvataggio esplicito, revisioni CAS e test di concorrenza. Nessun provider durante la ripresa.
- Esportazione di uno o più nodi approvati senza eseguire i successivi: input, piano, rapporti, manifest e artefatti selezionati. Pubblicazione esplicita di una singola mesh diretta dalla radice con parent_id, scala, verifica dello stato del progetto, controllo hash e deduplicazione retry. Non ancora import transazionale di catene/progetti.
- Manifest evidenze non firmato: hash dei riferimenti originali/PNG e pagine PDF, vincolo contesto/piano; niente allegati, testo estratto o segreti persistiti dal manifest. Il progetto/istruzione possono contenere dati riservati.
- API e GUI sorgente integrate. Demo: r1 1/3 nodi, riapertura su analysis, pubblicazione e retry senza duplicato, r2 3/3; 3 geometrie reimportate (GLB, STL e 3MF).
- Verifiche: 105/105 test mirati (12 nuovi + 93 regressioni). SQLite reale del checkpoint; SQLModel progetto assente, shim esterno per i test. TypeScript API/modelli riuscito, Vite non installato. Suite globale non rieseguita. Nessun provider reale, nessun credito remoto.

## Stato generale
CAD/ECAD, griglie, mesh/texture, fluidica, reticoli TPMS e manufacturing, coordinatore singolo, DAG e input multimodale: incrementi precedenti conservati. Persistenza e ripresa locale ora implementate con limiti. Restano aperti cache intermedi, backup integrale, cronologia versioni, import atomico, invalidazione per rami, browser, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Vedi PROJECT_STATUS.md per registro storico, NEXT_PHASES_v2.22-dev.4.md per il dettaglio. Non stimare percentuali globali arbitrarie.

## Prossimo incremento
v2.23-dev.1: editor visuale DAG e navigazione dei checkpoint, gestione dei nodi/dipendenze e revisione visuale delle ricette, preparazione collaudo UI. Poi completamento interfaccia CAD/ECAD/Organic, v2.24 stabilizzazione e sicurezza, v3.0 beta subordinata ai collaudi. Mantenere in backlog tutti i residui meccanici, fluidici, texture, produzione e provider.
