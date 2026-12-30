# SAL — v2.21-dev.8.8

- Implementato: ricetta cerniera estesa con gola perimetrale e porte inferiori avvitabili, entrambe opzionali. Una sola pipeline geometrica, con validazione delle dipendenze tra opzioni. Ricette legacy senza nuovi campi supportate; snapshot da ricalcolare.
- Implementato: controllo CAD campionato cerniera/adattatori/raccordi; ponte removibile nella posa chiusa, proxy guarnizione compresso non incluso nella cinematica; sonde di gola e asse del condotto dopo foratura; esportazione distinta per riferimenti e pezzi.
- Integrato: API esistente, modelli TS, pannello Svelte Organic, manuale e demo. Controllo TS mirato riuscito; build Vite e browser non disponibili.
- Demo verificata: 7 pose da 0 a 90°, 4 piloti laterali e 4 piloti per flange (8/8 sondati sul risultato), 11 riferimenti CAD/ECAD. Gola 2880 mm³, compressione 20%, riempimento 78,125%; condotto 90,8496 mm. 15 STEP, 17 STL e 3 GLB reimportati. Nessun credito remoto.
- Residui: nuove aperture su superfici curve, orientamento libero dei giunti, combinazione con sedi magnetiche, sportelli e ferramenta reale; nessuna prova di tenuta, serraggio, pressione, montabilità o cinematica dell'elastomero. Prossimo blocco: dev.9 manufacturing, griglie, gyroid/TPMS e reticoli volumetrici. Non eliminare i residui meccanici.
- Suite definitiva: 540/540 (6 nuovi + 534 regressioni), SQLModel shim esterno. Log e limiti in VERIFICATION_v2.21-dev.8.8.md.
