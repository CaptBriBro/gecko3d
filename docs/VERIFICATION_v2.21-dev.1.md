# Revisione e verifiche — v2.21.0-dev.1

Base: archivio completo v2.20-dev.4.2 con 2537 file. Revisione mirata bridge MCP, contratto ufficiale, API locale, archivio, configurazione e pannello; non audit generale.
- Suite 177 passed in 15.42s (28 nuovi test, 149 regressioni), SQLModel mancante: shim esterno Pydantic BaseModel per regressioni isolate, non incluso nell'archivio. NumPy/SciPy/CadQuery reali in regressioni; nessun DB reale.
- Test: archivio/lineage/hash e separazione per progetto; GLB malformati, URI e limiti strutturali; callback HTTP loopback reale e state invalido, memoria token; approvazione, journal, timeout, catalogo, recupero, polling; host/DNS/header/redirect e transfer simulati; route FastAPI isolate con servizio progetto fake. Il SDK MCP non è installato, nessun OAuth/PKCE end-to-end con Tripo, grant/HTTP storage reale o account, nessun credito. Il flusso OAuth è scritto sulla base della documentazione SDK v1.30 e Tripo ufficiale.
- TypeScript mirato modelli/API exit 0; `npm run build` Vite assente, exit 127; Svelte non compilato, browser non verificato.
- Demo con 2 GLB generati localmente, originali reimportati con trimesh, hash conservato e lineage. Rendering dai GLB; non output Tripo, non segmentazione automatica. Nessun nuovo STL/STEP.
- Scelte: CLI locale separato per OAuth, token in RAM, sidecar archivio per evitare migrazioni DB, formato GLB autosufficiente, nessuna conversione o decodifica estensioni. Conferma host per trasferimenti e connessione IP pubblico pinning; HTTP/1.1, nessun redirect/retry. Per account live verificare schema e compatibilità; non loggare grant, signed URL o credenziali. Limitazioni quote e multipart, installazione, sicurezza globale, storage portabile, ngspice live e hardware aperti.

Consegna: 2557 file; tutti i 2537 percorsi precedenti conservati; 20 nuovi percorsi.
