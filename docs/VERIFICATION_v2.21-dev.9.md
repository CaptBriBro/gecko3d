# Verifiche dev.9

- Suite mirata cumulativa finale: **556/556** in 220,75 s (540 regressioni e 16 nuovi test). Comando: `PYTHONPATH=/tmp/f86shim bash docs/VERIFICATION_v2.21-dev.9-suite.sh`. SQLModel assente: shim esterno di test `from pydantic import BaseModel; SQLModel=BaseModel`, non incluso. Non è verifica DB o regressione integrale.
- Dedicati: 16/16 in 26,33 s: Gyroid, Schwarz P, densificazione, gradiente, zona protetta, cavità preesistente, conservazione buffer/materiali e UV, parametri e sorgenti invalidi, sezione reale, export e lineage API. Il margine conservativo dipende dal campionamento e dalla validità sorgente; la connettività è raster, non una certificazione strutturale.
- Demo TPMS: 4 GLB e 4 STL reimportati, incluse due sezioni; Gyroid 42.268 facce, 18,06% materiale rimosso; Schwarz P 27.742 facce, 9,99%. Ricette diverse. Vuoti sigillati, texture esterna conservata. Rendering CPU non screenshot browser. Le sezioni non sono pezzi da stampare.
- Cassetta CAD: quattro facce traforate con il motore precedente, 48 aperture, −120.000 mm³ (18,13%). 2 STEP e 2 STL verificati dopo reimportazione; confronto dei volumi e validità topologica. Totale demo 12 geometrie.
- TypeScript mirato ai modelli e client API: exit 0. `npm run build`: exit 127, Vite non installato. Componenti Svelte non collaudati nel browser.
- Non verificati: densità target esatta, spessore continuo delle nervature, FEA, drenaggio, tenuta, resistenza, slicer, stampabilità, SQLModel reale, ngspice o Tripo MCP live. Nessun credito remoto.
