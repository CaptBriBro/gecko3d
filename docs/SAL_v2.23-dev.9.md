# SAL — Forma Maker Studio v2.23-dev.9

## Consegna corrente
- Contenitore elettronico guidato: riepilogo connettori basato su porte dichiarate e posa, avviso misure non confermate; aperture aggiuntive circolari/rettangolari con quote esplicite, margine e anteprima invalidata al cambio dei dati. API dedicata, nessuna modifica al generatore legacy. Percorso Organic per finestra direttamente da Inizia qui.
- CAD B-rep reale: tagli su quattro pareti, volume esatto, controllo del margine e materiale dietro la parete, protezione del fondo/coperchio/angoli e accessi precedenti, solido unico. Solo contenitori planari semplici con coperchio piano o labbro. Nessuna certificazione di accessibilità completa o tenuta.
- 104/104 test Node (6 nuovi), 39 backend passati e 1 saltato (18 nuovi passati, 21 regressioni; test HTTP integrale saltato per SQLModel assente). Controlli HTTP 200/400 separati sulla route reale con composition root isolato e servizio CAD iniettato. TypeScript API/modelli riuscito. Build Vite assente. 143 test mirati passati più smoke HTTP isolato; non regressione globale. Browser, collaudo con principianti e deploy aperti.
- Demo con 3 componenti, 1 porta USB-C nominale, 2 accessi aggiuntivi, ingombro 67,3 × 31,32 × 23 mm. Finestra 6×4 mm: 43,2 mm³; foro Ø5 mm: 35,342917 mm³. 2 STEP e 2 STL reimportati. Nessun test fisico o provider remoto.

## Stato generale
Motori CAD/ECAD/Organic, contenitori, giunti, griglie, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti, evidenze e percorsi guidati: precedenti incrementi conservati. Accessi CAD ora integrati nei sorgenti. Non beta. Restano aperti navigazione completa, persistenza delle bozze guidate, selezione B-rep libera, build/browser e collaudo con principianti, import atomico, cache/revisioni, invalidazione per rami, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Nessuna percentuale globale arbitraria.

## Next Step — v2.23-dev.10
Consolidamento della navigazione e dei salvataggi dei percorsi guidati, in particolare ripresa dei contenitori con accessi senza riscrivere le quote; riepilogo errori e recupero; test browser con dipendenze reali appena disponibili. Poi unificazione v2.23, v2.24 stabilizzazione e sicurezza e v3.0 beta subordinata ai collaudi. Semplicità per principianti requisito permanente.
