# SAL — v2.21-dev.8 (primo incremento Organic Enclosure)

- Implementato: importazione ricetta HybridRecipe verificata, ricalcolo ECAD/spaziale, riferimenti a solidi CAD selezionati, inviluppo comune e posa parametrica, sottrazione del vano senza riscrivere la superficie UV esterna, split del contenitore quando compatibile.
- Implementato: anteprima GLB con inviluppi nominali e tessellazione CAD separata; archiviazione derivato con parent e fingerprint; kit GLB/STL e STEP indipendenti con controllo roundtrip; route API, modelli TS e pannello sorgente GUI.
- Verificato: 10 nuovi test dedicati; suite cumulativa 420 test, SQLModel shim esterno. Demo: 4 supporti, 3 corpi, 3 cavi, 1 riferimento CAD. 4 GLB, 2 STL e 1 STEP reimportati. Non è una validazione del browser o del DB.
- Prossimo: dev.8.1 — appoggi/ancoraggi, sedi e fissaggi su gusci organici, coperchi e interfacce meccaniche; poi integrazione circuiti idraulici/ECAD. Conservare tutti i residui precedenti, in particolare altri giunti, texture dei derivati volumetrici, Tripo live e reticoli gyroid.
