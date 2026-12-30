# SAL — Forma Maker Studio v2.23-dev.16

## Consegna
- **Tripo dalla GUI**: collegamento OAuth con login ricordato (file privato 0600, riconnessione all'avvio), foto da 1 a 4 viste (Fronte obbligatoria) → modello 3D, texture/PBR facoltative, avanzamento, libreria dei modelli dell'account (anche fatti su Tripo Studio, con miniature), import nell'archivio organico con la misura reale in mm. Ogni invio costoso passa da proposta + "Approva una volta".
- **Impostazioni ricordate**: texture, PBR, qualità, misura proposta, opzioni avanzate, storage approvati (`data/tripo-settings.json`).
- **GLB come oggetto di scena**: `Project.organic_placements` (max 32); in Studio3D si aggiunge, seleziona, sposta/ruota con il gizmo (annulla/ripeti), nasconde, toglie; "⤓ usa versione scavata" passa esplicitamente all'ultimo derivato (guscio, vani, canali).
- **Codice centralizzato in mimir** (nessun doppione): nuovi moduli `modelli_3d`, `mcp_remoto`, `tripo3d`; trasferimenti esterni via `connettori.invia_uscita`. Eliminati da Forma `tripo_mcp.py`, `tripo_transfer.py` e la logica di `tripo_local.py` (ora rimando a `python -m tripo3d.cli`). Nucleo GLB di `organic_assets`, `mesh_segmentation`, `mesh_rigging` importato da `modelli_3d`.
- Launcher: installa i moduli mimir da `MIMIR_PATH` (o `../../mimir`); `check-local.py` li verifica.

- Impronte invariate per i progetti esistenti: `organic_placements` fuori dall'impronta spaziale e omesso da quella di storia se vuoto.

## Limiti
- Mappatura dei tool MCP Tripo basata su REST v3 documentata e validata sullo schema live, **non provata con un account reale**.
- I GLB in scena sono riferimento visivo: esclusi da export B-rep/STEP e interferenza CAD.
- Il trasporto async MCP verifica host e IP pubblici ma non fissa l'IP (limite in `mimir/mcp_remoto/README.md`); upload/download firmati sì (connettori).
