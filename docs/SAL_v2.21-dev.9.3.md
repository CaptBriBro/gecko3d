# SAL — v2.21-dev.9.3

- Nuovi rinforzi locali: fino a 16 scatole, incremento di soglia e transizione smoothstep; conteggi effettivi nei nuclei, keepout rigidi distinti. I rinforzi non sono ottimizzati sui carichi.
- Target finale drenato: calibrazione entro tolleranza sul volume effettivo, massimo 12 tentativi; ricalcolo dei drenaggi, connettività, topologia e rifiuto delle ricette non risolte. Modalità manuale e automatica supportate; ricerca assiale precedente invariata.
- Sonda EDT: accessibilità dei centri dei nuovi vuoti, non diametro continuo o drenaggio fisico. Report distingue centri non raggiungibili e voxel sotto soglia.
- Preparazione slicer neutra: orientamento, centraggio, verifica ingombro nel piatto, STL e 3MF reimportati, suggerimenti di processo JSON, nuovo pannello/API. Nessun G-code, nessuno slicer installato. I profili reali e lo slicing sono residui.
- Demo: 3 ricette sulla stessa forma; volume rimosso 11,2444% uniforme, 8,1085% rinforzato, 10,8602% rinforzato/drenato target 11% (tolleranza 0,3 punti). Quattro porte; 100% connessione semplice. Sonda 3 mm: 316 centri raggiungibili, 129 non raggiungibili, 2.525 voxel sotto soglia. 14 geometrie reimportate.
- Prossimo: v2.22-dev.1 Unified AI Designer; ricette validate, routing provider agnostico, proposte e approvazioni esplicite. Conservare residui meccanici, fluidici, ECAD, texture, manufacturing e collaudi reali.
- Suite cumulativa mirata definitiva: 603/603 (19 nuovi + 584 regressioni), TypeScript client/API riuscito; build completa bloccata da Vite non installato, SQLModel reale non disponibile (shim esterno solo test). Browser, database e prove fisiche non verificati.
