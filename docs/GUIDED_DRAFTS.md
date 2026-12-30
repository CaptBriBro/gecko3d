# Riprendi il lavoro — v2.23-dev.10

## Salva le misure e continua in seguito

Nella pagina **Inizia qui** scegli una delle tre attività: pezzo con misure (blocco/cilindro), scatola con coperchio, contenitore per il circuito. Il riquadro **Riprendi il lavoro** contiene il pulsante **Salva misure**. Puoi salvare anche una configurazione incompleta: nessuna misura mancante viene sostituita da un valore inventato. Per la scatola si conservano chiusura, dimensioni, parete, fondo, coperchio, gioco e raggio degli angoli. Per il contenitore elettronico si conservano tutti i sei parametri del modulo e fino a otto aperture con lato, forma, posizione, quote e margine. Per un foro tondo l'altezza viene ancora ricavata dal diametro durante la validazione della ricetta.

1. Premi Salva misure. Se esiste già un salvataggio per questa attività, conferma esplicitamente la sostituzione.
2. Torna a Inizia qui; sotto **Riprendi da dove eri rimasto** compaiono le attività salvate del progetto corrente. Scegli Riprendi, oppure apri l'attività e premi Riprendi misure salvate. La riapertura carica le misure senza generare geometrie.
3. Se la revisione del progetto è cambiata, il pannello lo segnala. Anche a revisione uguale possono esserci modifiche non salvate al circuito: controlla sempre i componenti, le porte e le quote. Il salvataggio non contiene il circuito precedente. Premi Calcola per ripetere tutte le verifiche con il progetto attuale.
4. Esamina nuovamente risultato e avvertenze; per il case elettronico conferma prima di scaricare. Non si ripristinano anteprime, approvazioni o file STEP/STL precedenti.

Il ritorno ai componenti e collegamenti è disponibile direttamente dal percorso del contenitore. Il percorso corrente è indicato in alto. Se hai modificato le misure senza salvarle, l'uscita dall'attività o la navigazione principale richiedono conferma; al ricaricamento/chiusura della pagina si usa l'avviso standard del browser quando supportato. Non è un autosalvataggio. Se chiudi senza salvare, le modifiche possono andare perse. Se una misura è errata puoi conservarla e correggerla in seguito; non potrai calcolare finché non soddisfa i limiti esistenti.

## Dove sono i dati

Un salvataggio per ciascuna delle tre attività, separato per ID progetto, nel `localStorage` del browser/origine. Nessuna chiamata a provider, nessun invio al backend per salvare, nessun file originale o segreto registrato dal modulo. La revisione e la data sono metadati informativi. Non è un backup di progetto o uno storage condiviso: cambiare browser, origine o profilo, usare la modalità privata o cancellare i dati del sito può far perdere le bozze. Le ricette sono leggibili dal browser, non cifrate. Conservare separatamente il progetto principale e i file esportati. I checkpoint Unified esistenti rimangono nel database locale separato e non sono migrati o sostituiti.

**Aggiorna** rilegge il salvataggio. Se un'altra scheda ha modificato la voce dopo la lettura, il confronto del valore grezzo impedisce la sovrascrittura/cancellazione già rilevabile; non è una transazione atomica multi-tab. In caso di dati danneggiati, la GUI mostra un errore e permette di sostituirli o cancellarli esplicitamente; non li carica. Se la memoria è indisponibile o piena, non viene dichiarato il salvataggio riuscito. In Gestisci salvataggio si può eliminare la sola bozza, senza toccare il progetto, i checkpoint o le geometrie già esportate.

## Tecnica e verifica

`guidedDraft.ts`: contratto tipizzato v1, massimo 16.384 caratteri JSON per voce, 8 aperture, valori numerici finiti e limite assoluto 1.000.000; i campi assenti/null sono ripristinati come `undefined`. Le verifiche dimensionali vere restano `dimensionError`, `boxError`, `caseError`, `accessError` e il backend. Le chiavi sconosciute e gli enum non riconosciuti vengono rifiutati. `GuidedDraftPanel.svelte` integra i tre moduli esistenti. `QuickStart.svelte` elenca i salvataggi e protegge le modifiche non salvate; la route principale mantiene l'avviso di navigazione. Non ci sono nuovi endpoint. Il layout, le connessioni e i dati Organic non sono salvati in questo nuovo formato.

Demo: `cd frontend && npm run test:workflow`, poi `cd .. && node examples/guided-draft-demo/generate.cjs` e `PYTHONPATH=backend python examples/guided-draft-demo/verify.py`. Il generatore usa uno storage simulato in memoria, non un browser reale; usa le vere funzioni TypeScript. Il verificatore usa Pydantic e CadQuery. La ricetta ripristinata coincide con quella della dev.9; corpo/coperchio coincidono geometricamente, STEP/STL reimportati. `incomplete-draft.json` mostra un'apertura senza quote, non eseguibile. I timestamp della demo sono fissi e illustrativi. Non è un file importabile direttamente dalla UI: la UI conserva una voce locale.

## Limiti

116 test Node, 42 test backend mirati passati, 1 saltato (SQLModel reale mancante). TypeScript mirato riuscito, Vite non installato, Svelte e browser non collaudati. Le prove con principianti sono ancora da effettuare. Nessuna pubblicazione online. Backup portabile, più salvataggi per attività, sincronizzazione, persistenza server-side e transazioni concorrenti restano attività future. Nessun test di resistenza, tenuta, sicurezza elettrica o stampa fisica.
