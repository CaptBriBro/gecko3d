# SAL — v2.21.0-dev.2

- Base cumulativa: v2.21-dev.1. Local & Remote Mesh Segmentation: 3 metodi geometrici locali, UV/materiali conservati, GLB derivati/parti isolate persistiti nell'archivio. Scelta locale o Tripo MCP tramite CLI autorizzata, GUI predispone import/export; no OAuth live.
- Visualizzatore 3D nei sorgenti: texture originali, colori, wireframe, isolamento e fit. Build/browser non verificati.
- Demo: 5640 triangoli, 5 regioni geodetiche, 5 GLB reimportati texturizzati; render CPU e mappa UV incluse.
- 195 test mirati (18 nuovi + 177 regressioni). TypeScript modelli/API OK; Vite mancante, SQLModel shim solo test isolati. Nessun nuovo STL/STEP.
- Residui dev.2: taglio planare manuale, riparazione e chiusura dei tagli, compressioni, interoperabilità rig/animazioni, segmentazione avanzata semantica locale/CGAL da valutare. Restano tutti i requisiti di shell, camere, fluidi, giunti, stampa e gate storici.

Consegna: 2577 file; tutti i 2557 percorsi precedenti conservati; 20 nuovi percorsi.
