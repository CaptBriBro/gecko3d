> Aggiornamento dev.13: per STEP/PDF collegati e avvio configurabile consultare [LAUNCH_AND_DEPENDENCIES.md](LAUNCH_AND_DEPENDENCIES.md). Il documento seguente descrive la dev.12.

# Backup con modelli 3D e workflow — v2.23-dev.12

## Guida rapida

1. Salva le misure guidate e i checkpoint che vuoi conservare. Apri **I miei progetti e backup**.
2. Scegli **Scarica archivio .forma.zip**. Il file contiene lo snapshot del progetto aperto (anche modifiche correnti non salvate nel DB), le tre possibili bozze guidate già salvate, gli asset GLB archiviati nel progetto e i checkpoint geometrici compatibili. Il backup è locale, non usa crediti AI. Non è cifrato: custodiscilo con attenzione.
3. Per recuperarlo, seleziona il file .forma.zip. Il controllo mostra il nome, il numero di modelli, workflow e misure. Il browser valida anche il formato delle misure. Non vengono creati progetti durante questo controllo.
4. Dai un nome alla nuova copia, conferma e premi **Ripristina come nuova copia**. Non sovrascrive il progetto precedente. Apri il pannello Workflow per riprendere i checkpoint (revisione 1) e ripeti tutte le verifiche e approvazioni.
5. Importa le singole misure salvate tramite il pannello già esistente, scegliendo ciascuna attività e confermando. Non sono applicate automaticamente, per evitare di sovrascrivere dati. Se chiudi il pannello, puoi recuperare nuovamente il file JSON `measurements.forma.json` dal tuo ZIP, senza ripristinare un secondo progetto.

## Che cosa contiene e che cosa non contiene

- Progetto parametrico e configurazioni guidate v1, incluso il valore mancante di una misura incompleta. Nessuna cronologia AI o credenziale inclusa di proposito.
- GLB originali e derivati, metadati, scala mm/unità, ID locali e relazioni genitore/figlio. Gli ID sono conservati nel namespace del **nuovo progetto**; non sono globalmente unici tra progetti. I blob identici vengono conservati una sola volta.
- Workflow compatibili con le ricette geometriche Unified. Il progetto snapshot di ciascun checkpoint viene trasferito; ID e nome vengono adattati alla copia, revisione progetto 0 e revisione checkpoint 1. Approvazioni e ricevute evidenza sono rimosse, perché legate al precedente contesto. I riferimenti hash/scala delle superfici restano nella ricetta; devono essere validati dal motore durante la nuova esecuzione. I risultati virtuali non archiviati devono essere ricalcolati. Nessun provider viene chiamato.
- **Non è un backup integrale di tutta la piattaforma.** STEP esterni, PDF/datasheet, riferimenti esterni o dipendenze spaziali del progetto, workflow contenenti `project_patch` o `organic_enclosure` non sono migrati: se rilevati, il backup è bloccato. File globali della libreria, documenti indipendenti, profili AI, segreti, impostazioni, log e cronologie non sono inclusi. Conservare separatamente i file esterni. Per progetti con dipendenze non supportate, rimane l'export selettivo dei singoli asset.

## Formato e sicurezza

Manifest `forma-project-bundle` v1, scope `project-glb-workflows-guided-measures`, impronta e dimensione di ogni file, `measurements.forma.json`, `assets.json`, `workflows.json`, blob `blobs/<sha256>.glb`. Massimo 128 MiB non compressi (manifest separato <=1 MiB), 129 MiB caricati, 128 asset, 32 checkpoint, 3 misure, GLB <=64 MiB. Il server valida i percorsi esatti, rifiuta voci duplicate, link simbolici, crittografia ZIP, compressioni non supportate, hash discordanti, parent mancanti/ciclici, metadati GLB e checkpoint non validi. Nessuna estrazione di percorsi arbitrari. SHA-256 verifica coerenza/integrità, non autenticità di una fonte ostile. La verifica server delle misure è strutturale; il client valida i campi specifici con il codec preesistente. L'upload multipart del framework precede i limiti applicativi: non è un limite globale del server o una protezione completa da abusi.

Ripristino: validazione completa prima di scrivere, staging filesystem, SQLite checkpoint in transazione, creazione progetto per ultima. In caso di errore conosciuto e progetto assente, rimozione dei dati appena creati. Non è una transazione unica tra DB principale, SQLite checkpoint e filesystem. Crash, esito ambiguo o operazioni concorrenti possono lasciare dati orfani; non eliminare dipendenze se il progetto potrebbe essere stato creato. Il backup controlla la lista asset/checkpoint prima e dopo, ma non offre uno snapshot transazionale globale. Salvare e interrompere le modifiche durante il backup. Ripetere il ripristino genera una nuova copia, non è idempotente.

## Esempio verificato

`examples/project-bundle-demo/example.forma.zip`: progetto elettronico con due misure, una incompleta, tre GLB (cubo, guscio, apertura), un workflow di due nodi con superficie vincolata a hash/scala. Copia in archivio separato e SQLite reale, repository progetto simulato; dopo due nuove approvazioni i GLB ricalcolati coincidono byte per byte con quelli della sorgente. Tre solidi GLB reimportati. `generate.py` riproduce la prova usando le fixture locali (PYTHONPATH=backend:backend/tests).

## Collaudo aperto

Dipendenze Svelte/Vite e SQLModel mancanti: Svelte, app completa, browser e prove con principianti non collaudati. Next: migrazione STEP/PDF con registri di dipendenze espliciti, ripristino resistente ai crash, gate installazione/build/DB/browser. Non dichiarare una beta prima di questi collaudi.
