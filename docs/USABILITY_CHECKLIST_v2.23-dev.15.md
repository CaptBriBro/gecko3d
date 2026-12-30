# Checklist di collaudo con utenti non esperti (da eseguire)

Prerequisiti: backend reale, installazione dipendenze frontend riuscita, `npm run check`, `npm run build`, avvio browser con WebGL, progetto di prova e GLB locale di dimensione nota. Non usare dati di produzione o crediti remoti. Questa è una lista di prove pianificate, non risultati di collaudo.

| Attività | Esito osservabile richiesto | Stato |
|---|---|---|
| Avvio | L'utente individua Inizia qui senza assistenza | Da eseguire |
| CAD | Genera blocco 40×30×10, cambia altezza e ricalcola; scarica STL | Da eseguire |
| Errore dimensionale | Riconosce e corregge una misura nulla senza perdere dati | Da eseguire |
| Elettronica | Controlla un circuito demo e comprende la differenza tra errore e avvertenza | Da eseguire |
| Import | Sceglie un GLB, imposta la scala verificata, apre anteprima | Da eseguire |
| Guscio | Avvia il workflow dal modello selezionato e completa la revisione | Da eseguire |
| Salvataggio | Salva checkpoint, cambia area, riapre e riprende il lavoro | Da eseguire |
| Strumenti completi | Trova le funzioni avanzate e torna alla pagina iniziale | Da eseguire |
| Accessibilità | Navigazione tastiera, focus, ingrandimento, schermo stretto, lettore schermo | Da eseguire |

Registrare per ciascuna attività: completamento autonomo, completamento con aiuto, mancato completamento; errori osservati, interventi dell'osservatore, suggerimenti, versione e ambiente. Non inventare percentuali; correggere i problemi prima di dichiarare la piattaforma facile da usare.

## Estensione dev.5 (da eseguire)
- Creare scatola appoggiata, impostare raggio 4 mm, passare da montato a separato e scaricare i pezzi. Modificare la parete e verificare che occorra ricalcolare.
- Creare scatola a cerniera e distinguere ingombro corpo, meccanismo e spazio interno; comprendere che il perno richiede ritenzione.
- Selezionare due contatti liberi, controllare proposta, comprendere corto simulato e blocco dell'inserimento. Verificare che un cambio del progetto invalidi la proposta e che l'applicazione richieda conferma e salvataggio.

## Estensione dev.6 (da eseguire)
- Cercare un sensore, riconoscere una definizione di esempio non verificata, cambiare posizione, leggere la pianta e confermare l’inserimento. Verificare che i collegamenti non siano creati automaticamente.
- Estendere la rete GND a un terzo contatto; verificare che la rete mantenga nome/ID e non sia duplicata. Tentare un corto simulato, leggere l’errore e correggere senza perdere il progetto.
- Cambiare progetto dopo il controllo: la proposta deve essere respinta. Verificare conferma, salvataggio, navigazione da tastiera e uso su schermo stretto.

## Estensione dev.7 (da eseguire)
- Inserire i componenti e aprire il contenitore guidato; distinguere spazio laterale e sopra, coperchio e corpo, avvertenze, anteprima aperta e parti stampabili. Modificare il progetto o quote e verificare che occorra ricalcolare. Provare layout con sovrapposizioni e corto.
- Importare un GLB, scegliere Svuota e trafora, approvare il guscio, aprire la superficie intermedia, selezionare un punto, salvare e riapprovare. Cambiare guscio o scala e verificare blocco e messaggio di riselezione. Riaprire checkpoint con superficie associata.
- Provare click e tastiera, schermo stretto, Web Crypto in localhost/HTTPS e WebGL, recupero errori. Misurare completamento senza aiuto con utenti reali; prove non ancora effettuate.

## Estensione dev.8 (da eseguire)
- In modalità semplice: scegliere foro/finestra su guscio già cavo, selezionare la parete, cambiare forma e larghezza/altezza, salvare, calcolare, capire risultato, scaricare. Tentare un'apertura troppo grande, interpretare il messaggio e correggere senza assistenza. Verificare che il parametro tecnico non sia obbligatorio per l'esempio standard.
- In modalità avanzata: collegare uscita Modello 3D del guscio a Foro o finestra con le porte, ripetere via pannello a pulsanti da tastiera; verificare focus, etichette, blocco tipi errati, annullamento e revoca delle approvazioni. Modificare la geometria a monte e verificare richiesta di riselezione. Riprendere il checkpoint dopo riapertura.
- Verificare browser desktop e schermo stretto, Web Crypto, raycast, WebGL, contrasto, tastiera e lettore schermo; misurare completamento senza aiuto con utenti reali. Nessuna prova UI completata in dev.8.

## Dev.9 — accessi CAD (da eseguire nel browser)
- [ ] Creare case elettronico, leggere parete e misure dei connettori; riconoscere una porta non confermata.
- [ ] Aggiungere un foro tondo e una finestra senza JSON; capire zero e segno dello spostamento.
- [ ] Recuperare da foro troppo vicino al fondo, modificare quote e ricalcolare; esportare solo dopo conferma.
- [ ] Verificare che il progetto resti invariato e le anteprime obsolete non siano esportabili.


## Dev.10 — ripresa delle misure (da eseguire nel browser)
- [ ] Salvare tre attività, ricaricare la pagina, riprendere dalla home e verificare quote, chiusura e aperture.
- [ ] Lasciare un foro incompleto e riprenderlo senza valori inventati; correggere e ricalcolare.
- [ ] Modificare il circuito e riprendere il case; verificare avviso revisione e nuovo calcolo/consenso.
- [ ] Uscire con modifiche non salvate, annullare o confermare; verificare back, navigazione laterale e refresh.
- [ ] Aprire due schede, modificare uno slot, verificare conflitto e Aggiorna; prova storage indisponibile/corrotto.
- [ ] Verificare che un cambio progetto non mostri le bozze precedenti; provare tastiera e lettore di schermo.
- [ ] Comprendere che le misure sono locali al browser, non backup; salvare anche progetto e file.

## Dev.11 — progetti e backup (da collaudare nel browser)
- [ ] Creare progetto vuoto, riaprire originale e proteggere modifiche non salvate.
- [ ] Scaricare file di progetto e misure salvate; distinguere da backup binario e bozza non salvata.
- [ ] Recuperare come nuova copia; verificare ID nuovo e originale invariato; rifiutare copia con dipendenze esterne.
- [ ] Recuperare misure incomplete, confermare destinazione e sostituzione; provocare conflitto tra schede, quota o file danneggiato; recuperare senza perdere il lavoro.
- [ ] Rigenerare e scaricare il modello senza conoscere JSON; verificare messaggi, navigazione da tastiera e chiarezza della destinazione.
- [ ] Eseguire preflight con dipendenze reali e smoke test completo.

## Dev.12 — prova backup GLB (da eseguire nel browser con principianti)
- Scaricare ZIP, chiudere progetto, verificare riepilogo, ripristinare nuova copia e recuperare una misura.
- Aprire checkpoint recuperato e ricalcolare il risultato. Verificare che gli originali siano ancora presenti.
- Provare file alterato, progetto con STEP esterno, modifica concorrente, esito ambiguo di ripristino. Nessuna sovrascrittura o promessa di recupero integrale.
- Registrare completamento senza assistenza, errori, accessibilità tastiera, comprensione di ciò che è escluso.


## Dev.13 — prove ancora da eseguire con utenti
- [ ] Avviare Windows o Unix scegliendo porta tramite --ask; aprire URL stampato.
- [ ] Provare porta già occupata e correggerla autonomamente; ripetere con --no-install.
- [ ] Esportare progetto con STEP/PDF collegati, controllare riepilogo, ripristinare copia e riaprire documenti.
- [ ] Riprendere un checkpoint della copia e rivedere le approvazioni.
- [ ] Comprendere esclusioni e differenza tra backup JSON e ZIP.
Nessun test utente eseguito.


## Dev.14 — recupero (prove UI con utenti ancora da eseguire)
- [ ] Arrestare tutti i processi Forma, salvare copia della directory dati e avviare --recover-restores.
- [ ] Comprendere cleaned (copia incompleta rimossa), preserved (progetto pubblicato mantenuto), pending (non intervenire senza verifica).
- [ ] Ripartire su porta personalizzata e controllare i progetti.
- [ ] Verificare che un backup precedente sia ancora importabile.
- [ ] Prova Windows e macOS con ambiente reale.

## Nuove prove da eseguire nel browser
- [ ] Aprire un progetto con piano spaziale aggiornato, scaricare ZIP v3, verificare conteggio piani, recuperare come copia, rigenerare dopo lo spostamento.
- [ ] Tentare backup di un piano obsoleto: messaggio chiaro, rigenerazione esplicita, nessuna perdita del lavoro.
