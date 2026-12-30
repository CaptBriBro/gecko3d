# Backup dei piani spaziali — dev.15

Da **I miei progetti e backup**, usa **Scarica archivio .forma.zip**. Prima rigenera le dipendenze spaziali se il progetto le indica come obsolete. Salva le misure guidate che vuoi conservare. Per riprendere, scegli il file, controlla il riepilogo (ora include il numero di piani spaziali, contando anche gli snapshot dei checkpoint), indica un nuovo nome e conferma la copia. Il progetto originale rimane intatto. Importa le eventuali misure salvate con il comando separato. Ripeti le approvazioni dei workflow.

Il formato ZIP v3 contiene gli stessi file consentiti dal v2, ma dichiara esplicitamente il supporto ai piani spaziali persistenti. Il formato v1/v2 resta leggibile. Il JSON semplice non permette di copiare i piani spaziali. Sono mantenuti gli ID interni di istanze, porte, CAD, cavi, GLB e la nuova identità del progetto; le impronte del piano sono ricalcolate dopo la validazione della sorgente, anche negli snapshot dei checkpoint. Non vengono ricalcolate automaticamente le geometrie. Se il piano è obsoleto, mancano output o il grafo di dipendenze non è valido, l'archivio viene rifiutato. Le impronte verificano coerenza, non autenticità o sicurezza fisica. Un archivio non fidato non è una certificazione: controllare geometria, connessioni e materiali. Le ricette ibride dei workflow, modifiche progetto nei workflow e riferimenti esterni sconosciuti restano bloccati.

## Avvio (invariato)

Windows: `avvia-windows.bat --port 8081`. Linux/macOS: `bash avvia.sh --port 8081`. Default 8765, indirizzo locale 127.0.0.1. Opzioni `--ask`, `--no-install`, `--check`, `FORMA_PORT` e `--recover-restores` mantenute. Per il recupero dei ripristini interrotti: server spenti e backup preventivo della directory dati; vedere RESTORE_RECOVERY.md.

## Esempio verificato

`examples/spatial-bundle-demo/example.forma.zip`: due moduli, un cavo dipendente e un contenitore, uno snapshot di workflow. Ripristino su SQLite diretto di prova, impronta nuova e stato non obsoleto. Successivamente il modulo B è traslato di 18 mm in Y, il terminale del cavo passa da (56, 0, 5.3) a (56, 18, 5.3) mm; contenitore rigenerato. Quattro file STEP e quattro STL reimportati, tutti gli STL chiusi, scostamento volume sotto 1%. Il generatore è riproducibile con `PYTHONPATH=backend python examples/spatial-bundle-demo/generate.py` in ambiente con dipendenze. Non è stato eseguito il workflow tubo: è stato verificato soltanto il suo snapshot ripristinato. Nessuna prova fisica.
