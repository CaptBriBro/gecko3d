# SAL — v2.21-dev.8.6

- Implementato: opzione flange avvitabili, quattro fori passanti e quattro piloti ciechi, quote e margini parametrici, controllo CAD del materiale asportato e della gola, cap locale e controllo topologico/winding. Nessuna selezione di viti o filettature.
- Implementato: sedi contrapposte per perni e magneti fuori dalla gola, combinabili con guarnizione e porte, riferimenti CAD distinti, conservazione delle texture non lavorate, snapshot e API esistenti estese, pannelli Svelte sorgenti.
- Demo verificata: 12 STEP, 11 STL, 5 GLB reimportati (28), 4 piloti Ø2,4×5, 90,33 mm³ rimossi dai piloti; 2 coppie sedi Ø6,5, condotto invariato. 519/519 test mirati (11 nuovi + 508 regressioni). Nessun credito remoto.
- Residui: cerniera/ponte e clip nella stessa ricetta, serraggio fisico, supporti ancorati in guscio cavo, sportelli, orientamento libero, tenuta, prove fisiche, tutti i residui precedenti. Prossimo dev.8.7, poi manufacturing.
