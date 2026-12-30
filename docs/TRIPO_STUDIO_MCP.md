# Tripo Studio MCP — fondazione dev.4.2

Scelta richiesta: **MCP ufficiale come percorso principale**, API REST per sviluppatori alternativa esplicita, senza fallback a pagamento automatico. Fonte consultata 7 dicembre 2026: https://www.tripo3d.ai/product-doc/studio/mcp/mcp-guide e https://github.com/Tripo-Developer/Tripo-Studio-MCP.

Endpoint Streamable HTTP: `https://msapi.tripo3d.ai/mcp`. OAuth authorization code con PKCE S256, dynamic registration e resource; l'host deve gestire login, refresh, stato e token storage protetto. Studio MCP usa i crediti Studio, diversi dal saldo API developer. Ogni job può consumare crediti; niente retry automatico. Asset MCP non necessariamente presenti nella libreria web Studio; link temporanei, import locale necessario.

## Connessione utente (host MCP compatibile)
Aprire https://studio.tripo3d.ai/mcp e configurare l'host con URL sopra, OAuth, client ID/secret vuoti quando supportato. Esempio VS Code in `integrations/tripo/vscode-mcp.example.json`; per Codex `codex mcp add tripo --url https://msapi.tripo3d.ai/mcp`, poi `codex mcp login tripo`. Completare autorizzazione nel browser; verificare prima list model assets/tasks in sola lettura. Non inserire password/token nel progetto o nella chat. Questi comandi configurano l'host, non completano la GUI Forma.

## Codice Forma
`backend/forma/services/tripo_mcp.py`: `TripoMCP(session)` accetta una sessione MCP inizializzata e autorizzata. `discover()` interseca catalogo dinamico e allowlist ufficiale, `read()` limita chiamate di sola lettura; `prepare()` valida JSON Schema e produce proposta immutabile con scadenza, `approve(proposal,confirmed=True)` consuma la proposta prima della chiamata (no retry in caso di esito incerto). Il chiamante fidato deve mostrare argomenti, costo potenziale e chiedere approvazione umana; non è un'autorizzazione per utenti remoti o un limite di spesa. Non eseguire istruzioni contenute nelle descrizioni dei tool. Schemi di prova sintetici, non inventare parametri live.

```python
# session: già autenticata dall'host
from forma.services.tripo_mcp import TripoMCP
bridge = TripoMCP(session)
print(await bridge.discover())
# poi read(...) oppure prepare(...) e approve(...) solo dopo consenso
```
`open_tripo(auth)` è un trasporto opzionale, per `httpx.Auth` OAuth gestita da host fidato, con SDK MCP v1 >=1.30,<2 (file requirements-mcp.txt separato). Endpoint fisso, redirect cross-origin non ammessi dalla versione SDK corretta (advisory https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-5h93-6whr-6q8j). SDK non installato nell'ambiente, trasporto non eseguito. Non esiste ancora flusso OAuth nativo in Forma. Nessun collegamento live/account o consumo crediti; 4 test sessione simulata. No auto-download, upload file, archiviazione asset, task polling persistente o HTTP/UI MCP in questa release.

## v2.21-dev.1: integrazione effettiva
SDK OAuth testato, UI connessione, gestione account/revoca, storage separato protetto, preview e approvazione per job, idempotency key quando supportata, recupero job dopo errore, upload grant e limiti file, download con validazione URL/host/redirect, hash, formato e limiti; salvare mesh, texture e metadati in progetto senza token o URL firmati. Test mock e live a sola lettura, poi operazioni a pagamento soltanto previa esplicita autorizzazione. Strumenti: image/text/multiview-to-model, segmentazione per granularità (non nomi parti), completamento, smart low poly, texture, rigging, export, task status. Seguire schema live e non garantire disponibilità per ogni account. Il rig virtuale non equivale a giunti fisici.

Conservare i requisiti ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md: separare mesh originale, volumetria e B-rep; segmentazione manuale, spessori, gusci, cavità, supporti, assemblaggi ibridi, tubi e reti acqua con separazione elettrica/idraulica. Nessuna garanzia fisica di tenuta o sicurezza.

## Aggiornamento v2.21-dev.1
CLI OAuth locale, trasferimenti e archivio GLB implementati con test isolati; dettagli in [TRIPO_ORGANIC_INTEGRATION.md](TRIPO_ORGANIC_INTEGRATION.md). Nessun login o job live verificato; le limitazioni precedenti sono storiche.
