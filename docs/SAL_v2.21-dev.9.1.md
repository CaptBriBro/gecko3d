# SAL — v2.21-dev.9.1

- Implementato: calibrazione soglia TPMS per frazione di volume totale asportato con tolleranza; verifica volume finale, rifiuto target incompatibile, report. Solo modalità uniforme sigillata, UV sorgente conservate.
- Implementato: 1–16 drenaggi espliciti su sorgente, diametro e segmenti, verifica ingresso e bocche, controllo zone protette e vecchi vuoti chiusi, connettività discreta dei nuovi vuoti, rifiuto predefinito delle sacche residue. Derivato neutro ricostruito; texture attive non trasferite.
- Implementato: screening orientamento ±X/Y/Z mediante superficie rivolta verso il basso, ingombri, area e volume; kit 3MF Core mesh in mm reimportato. Non è verifica slicer o spessore locale.
- Integrati: ricetta e rapporto retrocompatibili, route `/organic/lattice` invariata, pannello Svelte e tipi TS, demo e manuale.
- Verificato: 570/570 test mirati, 14 nuovi + 556 regressioni. Tre kit, 15 geometrie reimportate (6 GLB, 6 STL, 3 3MF). Target 15,0654% e 9,9161%; drenaggi Ø6 mm, 3 bocche, 100% nuovi voxel vuoti connessi all'esterno, zero intrappolati. Nessun credito remoto.
- Residui: routing automatico, target drenato, spessore e strozzature minime, trasferimento UV, supporti/slicer, materiali, prove fisiche. Prossimo dev.9.2, poi v2.22 Unified AI Designer. Conservare tutti i residui precedenti.
