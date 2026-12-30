# SAL — Forma Maker Studio v2.23-dev.6

## Consegna corrente

- Elettronica guidata: scelta dalla libreria personale, dal catalogo di esempio o dalle definizioni del progetto, ricerca, posizione suggerita e modificabile, anteprima in pianta, conferma. Riuso delle definizioni esistenti senza sostituzione. Nuove definizioni validate dal servizio libreria; ERC sul candidato e applicazione CAS nel progetto in memoria.
- Reti: creazione tra due contatti liberi e aggiunta di un contatto libero a una rete esistente, conservando identità, nome, colore e membri. Nessuna fusione automatica. Il controllo nominale blocca gli errori rilevati; i progetti spaziali o con dipendenze fisiche richiedono gli editor avanzati. Nessun routing o collaudo fisico.
- 82/82 test frontend (10 nuovi + 72 regressioni), 36/36 backend mirati (7 nuovi + 29 regressioni, 12 deselezionati), per 118 test completati. Demo di cinque candidati, tre componenti finali, quattro reti, due estese a tre contatti, un corto intenzionale rilevato. GLB di riferimento con 21 mesh reimportato. Le specifiche non confermate e gli incroci dei fili sono mantenuti nelle avvertenze.
- Vite assente (exit 127), SQLModel assente (shim esterno di test); nessun collaudo browser/usabilità, regressione globale o deployment. Nessuna chiamata a provider o spesa. Non ancora selezione diretta dei derivati o porte grafiche.

## Stato generale

Motori CAD/ECAD/Organic, contenitori, giunti, griglie, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti e input multimodali: incrementi storici conservati. Interfaccia guidata estesa a inserimento e reti. Restano aperti selezione derivati con provenienza, porte grafiche, build e test utenti reali, routing e verifica fisica, import atomico, cache/revisioni, SQLModel reale, provider/Tripo live, ngspice e slicer. Non beta; nessuna percentuale globale arbitraria.

## Next step — v2.23-dev.7

1. Selezione delle superfici dei modelli derivati con impronta di sorgente persistente, ricalcolo e invalidazione della selezione se cambia la geometria a monte; griglie e aperture dove compatibili.
2. Semplificare il passaggio da elettronica a contenitore e layout, senza inventare quote; porte grafiche come opzione avanzata.
3. Installazione/build reale, test browser/accessibilità e prove con principianti appena le dipendenze sono disponibili. Poi unificazione UI, v2.24 stabilizzazione e v3.0 beta subordinata ai collaudi. Tutti i residui precedenti restano aperti.
