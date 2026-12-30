# Forma Maker Studio — Avvio e backup STEP/PDF (v2.23-dev.13)

## Avvio semplice, porta personalizzabile

Windows (Prompt dei comandi, nella cartella estratta):

```bat
avvia-windows.bat --port 8081
```

Linux/macOS (terminale, nella cartella estratta):

```sh
bash avvia.sh --port 8081
```

Apri http://127.0.0.1:8081/ dopo l'avvio del server. Per fermarlo premi Ctrl+C nel terminale. Nessuna esposizione in rete: Uvicorn ascolta esclusivamente su 127.0.0.1. Frontend compilato e API sono serviti dalla stessa porta, con URL API relativi. Non occorre cambiare il codice.

- Senza argomenti: usa la porta 8765, oppure il valore della variabile FORMA_PORT.
- `--port 8081`, `--porta 8081`, oppure `8081` come argomento posizionale. La porta esplicita prevale sulla variabile d'ambiente. Intervallo consentito 1024–65535.
- `--ask`: chiede la porta in modo interattivo, con default mostrato. Non combinarlo con una porta esplicita.
- `--check --port 8081`: verifica disponibilità della porta e prerequisiti (sola lettura, nessuna installazione). Se manca l'ambiente virtuale, controlla il Python corrente ma non dichiara pronto il launcher.
- `--no-install --port 8081`: avvia soltanto se esistono backend/.venv e frontend/build/index.html. Non installa o compila. Utile dopo il primo avvio, ma dopo un aggiornamento dei sorgenti ricompila normalmente. Non verifica da solo che tutti i pacchetti siano corretti o aggiornati.
- `--help`: mostra i parametri. Il controllo della porta è ripetuto prima di Uvicorn; non riserva la porta, quindi un altro processo potrebbe occuparla nel frattempo. In tal caso l'avvio fallisce senza terminare altri processi.

Per impostare una variabile d'ambiente: in cmd `set FORMA_PORT=8081`, in PowerShell `$env:FORMA_PORT='8081'`, in shell Unix `export FORMA_PORT=8081`. Poi esegui il normale script. Gli script richiamano un unico launcher Python. Il primo avvio crea l'ambiente virtuale se manca, installa le dipendenze Python e npm e compila il frontend. Occorre un ambiente Python/Node compatibile e accesso ai registri o cache già popolata. In sviluppo separato, la proxy Vite usa FORMA_PORT per il backend; `npm run dev -- --port 5174` configura invece la porta del server Vite. Non confondere le due porte.

## Backup con documenti archiviati

Nel pannello **I miei progetti e backup**, usa **Scarica archivio .forma.zip**. Oltre a progetto, misure, GLB e checkpoint compatibili (dev.12), ora il servizio include i file STEP registrati in `component.step_model` e i PDF registrati in `component.datasheet_ids`, anche quando presenti soltanto nello snapshot di un checkpoint. Non importare documenti da percorsi o URL arbitrari. Occorre che gli asset siano già presenti nell'archivio della libreria/documenti. Scegli il file da recuperare, controlla i conteggi STEP/PDF, dai un nome alla nuova copia, conferma. Ripeti le approvazioni e recupera le misure come in dev.12. Il backup JSON leggero resta invariato e non migra dipendenze.

Manifest v2 (`project-glb-workflows-guided-measures-step-pdf`): aggiunge `steps/<sha256>.step`, `pdfs/<sha256>.pdf`, `documents.json`. Gli archivi v1 rimangono leggibili; se non ci sono documenti collegati, l'export conserva v1. Controllo esatto degli insiemi di riferimenti, SHA-256, dimensioni STEP/rotazioni/solidi mediante CadQuery, metadati PDF e pagine tramite PyMuPDF. Deduplica contenuti condivisi; non sostituisce asset esistenti, controlla i byte dopo la scrittura. Limite 128 MiB non compressi complessivi, 128 dipendenze STEP/PDF distinte, 10 MB per STEP e 12 MB per PDF, limiti GLB/workflow precedenti. Nessuna firma o cifratura. Non aprire backup di provenienza ignota: i parser CAD/PDF non sono una sandbox.

Il progetto viene pubblicato per ultimo dopo l'installazione delle dipendenze, staging GLB e scrittura checkpoint SQLite. La pulizia dei checkpoint in caso di fallimento noto è limitata al namespace appena acquisito; se la creazione del progetto può essere già avvenuta non si cancellano dipendenze. I blob STEP/PDF sono condivisi globalmente: non vengono eliminati al rollback (possono rimanere non referenziati). Non c'è transazione globale o recupero automatico dopo crash; questi restano da implementare. Evidenze con riferimenti documentali/hash, dipendenze spaziali, azioni project_patch/organic_enclosure, registri globali non collegati, profili AI, cronologia e credenziali rimangono esclusi/bloccati. Non è il backup integrale di tutta la piattaforma.

## Collaudo e esempio

`examples/bundle-dependencies-demo` contiene uno STEP reale di 2×3×1 mm e un PDF sintetico di una pagina, recuperati byte per byte; il solido reimportato è valido e ha volume 6 mm³. Repository principali simulati, parser reali. I test includono checkpoint SQLite, vecchio backup reale e route isolate. Per riprodurre: `PYTHONPATH=backend:backend/tests python examples/bundle-dependencies-demo/generate.py`. Non è stata compilata o avviata l'applicazione integrale: SQLModel/Vite mancanti. Uvicorn è stato avviato realmente su porta alternativa con una piccola app ASGI di test; Windows non eseguito. Nessun deployment o test con principianti.


## Moduli mimir (da v2.23.0-dev.16)
Tripo, il client MCP e il nucleo GLB sono moduli condivisi di mimir, non copie in Forma. Il launcher (`avvia.sh`, `avvia-windows.bat`, `scripts/launch.py`) dopo `requirements.txt` esegue:

```
pip install -e $MIMIR_PATH/connettori -e $MIMIR_PATH/modelli_3d -e $MIMIR_PATH/mcp_remoto -e $MIMIR_PATH/tripo3d
```

`MIMIR_PATH` si cerca in quest'ordine: variabile d'ambiente, `../../mimir` (checkout compai2), `vendor/mimir`. Se manca, l'avvio si ferma con un messaggio chiaro. `--no-install` non installa nulla; `--check` segnala i moduli mancanti.
