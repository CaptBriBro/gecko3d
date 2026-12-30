# SAL — v2.21.0-dev.2.1

| Funzione | Stato |
|---|---|
| Segmentazione locale/Tripo MCP e texture | Conservata (MCP live da verificare) |
| Analisi topologica della mesh | Implementata, controllo spigoli limitato |
| Taglio planare orientabile | Implementato e verificato |
| Chiusura dei tagli con fori interni | Implementata e verificata |
| Riparazione contorni aperti complanari | Implementata e verificata |
| UV/PBR originali | Conservati, UV interpolati sul taglio |
| Archiviazione derivati e lineage | Implementata, test route |
| Editor GUI | Sorgenti e client aggiunti; Vite/browser non collaudati |
| Spessori, autointersezioni, riparazione generale | Residui |
| Rig locale e remoto | Prossima dev.3 |
| Gusci organici, cavità, fluidica | Programmati dev.5–8 |

217 test mirati superati (22 nuovi +195 regressioni). Demo GLB reale, tre STL reimportati. Nessun test fisico, nessuna chiamata Tripo. Nessuna regressione integrale o DB reale. Vedi verifica e roadmap. Non dichiarare chiusura spigoli equivalente a stampabilità o tenuta.
