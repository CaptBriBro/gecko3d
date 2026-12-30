# SAL — Forma Maker Studio v2.23-dev.4

## Consegna corrente: Inizia qui
- Pagina iniziale orientata alle attività, navigazione ridotta predefinita e accesso a tutti i workbench precedenti. Percorso rapido CAD (blocco e cilindro, quote in mm, preview, export STL/STEP), percorso ECAD (ERC in sola lettura, errori/avvertenze e dati non confermati), percorso Organic (import GLB locale, scala confermata, anteprima e avvio del workflow guscio/analisi sullo stesso asset), scorciatoia tubo curvo. Consenso e approvazioni conservati. Il pezzo rapido è indipendente, non aggiunto alla scena del progetto. Avviso di abbandono del workflow dalla nuova pagina; sezione Unified tecnica collassata.
- 62/62 test Node (9 nuovi + 53 regressioni), 24/24 backend mirati (4 nuovi + 20 regressioni; 12 deselezionati), TypeScript mirato riuscito. 2 STEP, 2 STL e 1 GLB di anteprima prodotti e reimportati; controllo circuito nominale e corto simulato. Originali conservati. Nessun provider/Tripo live o prova fisica.
- Build non riuscita: installazione offline ENOTCACHED, online EAI_AGAIN (DNS registry npm); Vite assente. Componenti Svelte non compilati né collaudati nel browser. SQLModel non disponibile, shim esterno per test; nessuna regressione integrale. Nessuna pubblicazione online. Checklist collaudo con principianti predisposta, non eseguita.

## Stato generale
CAD, contenitori, giunti, griglie, ECAD, fluidica, Organic, texture, TPMS, manufacturing, coordinatore AI, workflow persistenti, input multimodali, ispettore e modalità guidata: incrementi storici conservati, con limiti documentati. Il nuovo percorso non copre ancora tutte le operazioni CAD/ECAD/Organic. Restano aperti selezione superfici derivate, porte grafiche, unificazione dell'interfaccia, libreria completa, cache, cronologia revisioni, import atomico, invalidazione per rami, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Non è una beta verificata; nessuna percentuale globale arbitraria.

## Prossimo incremento
v2.23-dev.5: completare i percorsi guidati (contenitore con coperchio, componenti e collegamenti, selezione derivati), installazione/build e collaudo UI reale; conservare semplicità, quote esplicite e strumenti avanzati. Poi v2.23, v2.24 stabilizzazione e sicurezza e v3.0 beta subordinata ai collaudi. Tutti i residui precedenti restano aperti.
