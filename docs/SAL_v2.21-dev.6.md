# SAL — v2.21-dev.6

- Implementato: CavitySpec/CavityOptions, vani box/cylinder multipli, margini, rotazione Z, distanziali integrati e fori pilota ciechi, operazioni CAD locali, tessellazione, validazione topologica e bilancio volume.
- Implementato: GLB derivato con buffer/primitive esterne invariate, materiali interni neutri, parent_id, ricetta e SHA256 negli extras, anteprima in sezione XYZ, route e pannello sorgente GUI.
- Dimostrazione: due vani, due distanziali, un foro pilota, 1997,105 mm³ rimossi, 35443,760 mm³ residui; 2 STEP dei vuoti CAD, 2 STL sezioni, 4 GLB (originale incluso), reimportati. Nessun credito remoto.
- Residui: componenti ECAD reali e montabilità, supporti da aggiungere in cavità preesistente, accessi/coperchi, tubi e reti idrauliche, collegamenti mesh/CAD. Griglie conformali, UV per derivati voxel e reticoli TPMS conservati in backlog. Test fisici, Vite/browser, SQLModel reale, ngspice e Tripo MCP live, regressione integrale aperti.
