# SAL — Forma Maker Studio v2.22-dev.3

## Consegna corrente
- Input multimodale: immagini PNG/JPEG/WebP normalizzate, PDF con selezione delle pagine, estrazione testuale e rendering facoltativo. Limiti di numero, risoluzione e dimensione; nessun OCR.
- Provider: anteprima esatta del testo, PNG e destinazione, hash delle evidenze e consenso esplicito, generazione WorkflowPlan validato. GUI sorgente integrata nel pannello DAG; modifica del piano revoca le approvazioni precedenti.
- Tripo MCP: kit di passaggio locale con manifest/hash; nuovo comando `upload-handoff` nel client OAuth esistente; grant, invio a storage e generazione modello separatamente autorizzati. Non eseguiti realmente.
- Verifiche: 93/93 test mirati (14 nuovi, 79 regressioni); 14/14 nuovi rieseguiti dopo il controllo Cache-Control. Base dev.2: 658 casi distinti storici verificati in due esecuzioni. Non dichiarare 672 test superati in una suite definitiva; la suite globale non è stata rieseguita. TypeScript API/modelli riuscito; build Vite assente.
- Demo: 2 PNG effettivi, una pagina PDF selezionata e una esclusa; kit Tripo verificato. Nessuna geometria AI nuova, nessun invio al provider reale e nessun credito consumato.

## Stato generale
CAD/ECAD, griglie, mesh/texture, fluidica, reticoli TPMS e manufacturing, coordinatore singolo e workflow DAG: incrementi precedenti conservati. Sono ancora aperti collaudi reali (browser, DB SQLModel, provider, Tripo, ngspice, slicer e prove fisiche), geometrie/fissaggi/texture non completati, persistenza/ripresa workflow e import transazionale. Vedi PROJECT_STATUS.md per il registro storico e NEXT_PHASES_v2.22-dev.3.md per il dettaglio.

## Prossimo incremento
v2.22-dev.4: persistenza locale e ripresa esplicita del DAG, manifest delle evidenze, invalidazione dipendenze, import selettivo e verifica integrità. Poi v2.23 editor grafico e collaudo browser/provider, v2.24 stabilizzazione e sicurezza, v3.0 beta subordinata ai collaudi. Nessuna percentuale globale arbitraria.
