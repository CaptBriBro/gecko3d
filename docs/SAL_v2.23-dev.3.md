# SAL — Forma Maker Studio v2.23-dev.3

## Consegna corrente: Guided Workflow

- Semplicità di utilizzo prioritaria per utenti non esperti, formalizzata in AGENTS e roadmap. Modalità guidata predefinita nel workflow; quattro tappe, tre esempi locali (guscio/analisi/stampa, tubo, analisi), elenco delle lavorazioni, aiuti alle quote, parametri facoltativi nascosti con possibilità di mostrarli, messaggi di recupero, progresso, salvataggio e reset espliciti. Nessun obbligo di JSON per gli esempi.
- Modalità avanzata sullo stesso piano: trascinamento mediante maniglia o frecce, zoom 50–150%, navigazione con scroll, ripristino layout, collegamenti visualizzati e modificati via selettori. Disposizione visuale temporanea distinta dalla ricetta. Bozze non salvate bloccano calcolo, approvazioni, export e salvataggi; consenso provider invariato, contesto multimodale legato anche allo stato del piano.
- Anteprima di mesh corrente e già approvata mediante replay del prefisso verificato, senza modifica delle approvazioni o pubblicazione di asset. Demo reale: tre piani approvati ed esportati (5 nodi in totale), guscio riaperto identico al GLB esportato, 4 mesh reimportate; esempio di sezione e tubazione renderizzato.
- 53/53 test frontend Node (15 nuovi + 38 regressioni), 20/20 test backend mirati (6 nuovi + 14 regressioni; 12 deselezionati), TypeScript dei moduli testati passato. Vite mancante, Svelte e browser non collaudati; regressione globale non rieseguita. SQLModel non disponibile, shim esterno per test. Nessun provider live o deploy.

## Stato generale

CAD, contenitori, griglie, giunti, ECAD, fluidica, Organic, texture, TPMS, manufacturing, Unified AI, workflow persistenti, evidenze multimodali e ispettore parametrico: incrementi storici mantenuti, con limitazioni documentate. Nuova interfaccia sperimentale, non beta. Non ancora guidati tutti i workbench; restano porte grafiche drag-and-drop, selezione diretta sui derivati, cache e revisioni, import atomico, invalidazione per rami, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Nessuna percentuale di completamento globale inventata.

## Prossimo incremento

v2.23-dev.4: consolidamento interfaccia semplice, estensione a CAD/ECAD/Organic, selezione derivati e collegamenti grafici, installazione dipendenze/build/browser e test con principianti (attività reali e recupero errori). Poi v2.23, v2.24 stabilizzazione e sicurezza e v3.0 beta subordinata al collaudo. Il requisito di semplicità rimane permanente.
