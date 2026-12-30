# Forma Maker Studio — recupero ripristini e avvio locale (dev.14)

## Avvio quotidiano

Windows: `avvia-windows.bat --port 8081`.
Linux/macOS: `bash avvia.sh --port 8081`.
Default 8765, `--ask` per scegliere, `--no-install` se l'ambiente è già preparato, `--check` per diagnostica. `FORMA_PORT` o argomento posizionale restano disponibili. Apri http://127.0.0.1:8081/ dopo l'avvio. Il servizio resta locale.

## Se il recupero di un backup viene interrotto

1. Arresta **tutti** i server Forma (Ctrl+C nei terminali di avvio), anche quelli su altre porte. Non cambiare `FORMA_DATA` o `FORMA_DATABASE_URL`.
2. Fai una copia della cartella dati completa (default `data/`, incluso database e archivio `organic/`; conserva anche eventuali database esterni). Non cancellare i file SQLite, journal, marker o lock manualmente.
3. Da terminale nella cartella estratta, con ambiente virtuale già preparato, usa:

   Windows: `avvia-windows.bat --recover-restores`

   Linux/macOS: `bash avvia.sh --recover-restores`

   È un comando separato: non usa la porta, non installa dipendenze, non avvia il server. È disponibile soltanto per il database locale SQLite persistente con URL semplice. Il modulo controlla il database progetti in sola lettura; non crea un database mancante. Se manca l'ambiente virtuale, preparare l'ambiente secondo il manuale prima di usare lo script.
4. Leggi il risultato:
   - `[]`: nessuna operazione pendente registrata.
   - `cleaned`: copia incompleta mai pubblicata, rimossi solo namespace e righe checkpoint di sua proprietà; riprova dal file di backup originale.
   - `preserved`: progetto già pubblicato, dati conservati; aprilo e controllalo normalmente.
   - `pending`: esito incerto, non cancellare nulla manualmente; conservare copia e rapporto, verificare database/archivio. Exit 1.
5. Dopo un esito risolto, riavvia con il solito comando e la porta scelta. Se `pending`, non procedere con nuovi ripristini dello stesso lavoro fino a verifica.

## Che cosa cambia internamente

Registro persistente `restore_journal` nel database dei checkpoint. Il lock `_restore.lock` nell'archivio organic è mantenuto sul disco; il lock OS si libera alla fine del processo. Non rimuovere il file di lock. Le nuove copie ricevono un ID progetto e ID checkpoint preallocati. Il marker lega la cartella alla singola operazione. Il journal precede l'installazione di dipendenze e il progetto è pubblicato per ultimo. Recupero e restore si escludono a vicenda. La configurazione database è associata alla posizione/identità del file SQLite; il comando rifiuta l'intervento su un database diverso. Se un progetto esiste, le sue dipendenze vengono conservate. In caso di assenza verificata, vengono rimossi soltanto namespace con marker corrispondente e checkpoint con ID previsti. Gli asset STEP/PDF condivisi non vengono mai cancellati automaticamente.

## Limiti

Recupero esplicito, non automatico all'avvio. Non c'è transazione atomica fra DB e filesystem, né garanzia di durabilità a fronte di perdita di alimentazione o corruzione del disco. Interruzioni durante creazione marker o pulizia possono lasciare `pending` in modo conservativo. Operazioni esterne concorrenti o sostituzione del DB non sono supportate; spegnere tutti i server. Non recupera vecchie copie senza journal. Non rimuove blob globali orfani. Non è backup integrale: riferimenti spaziali, evidenze e workflow ibridi non migrati. Gli archivi non sono cifrati. Conservare il file `.forma.zip` originale e backup della directory dati.

Le prove automatiche verificano interruzioni reali del processo, dati SQLite e GLB; il repository SQLModel principale, build Svelte, browser, Windows e collaudi con principianti restano aperti. Per i formati backup v1/v2 e gli altri comandi vedi `LAUNCH_AND_DEPENDENCIES.md` e `PROJECT_BUNDLE.md`.
