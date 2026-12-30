# Forma Maker Studio — guida rapida (v2.23-dev.3)

## Per iniziare senza esperienza CAD

Aprire un progetto e il pannello Workflow. La modalità guidata è quella iniziale; non serve scrivere JSON. Scegliere uno dei tre esempi, oppure descrivere l'oggetto e preparare una proposta AI. Il tubo curvo non richiede un modello 3D di partenza. Per guscio e analisi importare prima un GLB nel workbench Organic, verificare scala e scegliere il modello. I valori degli esempi sono dimostrativi, non misure rilevate del proprio oggetto.

1. Scegliere cosa fare: esempio locale senza crediti o proposta AI. L'invio al provider richiede consenso, e può costare. Immagini e documenti sono facoltativi.
2. Personalizzare le dimensioni: selezionare la lavorazione, controllare unità, valori predefiniti e limiti. I campi facoltativi omessi sono nascosti inizialmente; attivare «Mostra anche le impostazioni facoltative» per configurarli. Salvare o annullare la bozza prima di cambiare lavorazione, calcolare, approvare, salvare il checkpoint o scaricare. Non inventare quote di un oggetto reale.
3. Calcolare e controllare: esaminare le avvertenze e i dettagli tecnici. Se compare un problema bloccante, modificare le dimensioni o il modello e ripetere il controllo. L'analisi di producibilità è indicativa, non certifica resistenza, tenuta o stampabilità. L'anteprima GLB è disponibile per azioni che producono mesh, non per rapporti o kit CAD. Confermare ogni lavorazione separatamente.
4. Scaricare: dopo tutte le approvazioni, confermare l'esportazione locale. Il kit ZIP contiene gli input, i risultati e i rapporti. Il progetto originale non viene modificato automaticamente. Il pannello «Apri o salva un progetto di lavoro» permette di riprendere un checkpoint. Per iniziare un altro lavoro usare il comando dedicato, con conferma; i salvataggi già archiviati restano disponibili.

## Per utenti esperti

Attivare «Modalità avanzata» in alto. I nodi sono gli stessi della modalità guidata: non viene creato un secondo piano. Usare le maniglie per trascinare i nodi, o i tasti freccia quando la maniglia ha il focus. Zoom 50–150%, navigazione con scroll del riquadro, ripristino della disposizione. Il layout è temporaneo e non cambia la geometria né le approvazioni. Le linee mostrano i riferimenti; modificare progetto, mesh e ordine tramite selettori con titoli leggibili. La modifica di una ricetta o di un collegamento revoca le approvazioni del piano. Le porte con connessione drag-and-drop restano future.

Il pannello dei risultati consente di riaprire una mesh precedente già approvata. Il client ricostruisce la richiesta con il prefisso corretto e l'impronta di approvazione del nodo, senza revocare le approvazioni. Il backend ricalcola e verifica il token. Il risultato deve coincidere con il nodo approvato. L'anteprima non pubblica o salva automaticamente mesh. La selezione diretta di superfici derivate non è implementata: si può esportare/importare la mesh come nuova radice oppure impostare manualmente coordinate in modalità avanzata.

## Requisiti di usabilità per le prossime release

Modalità guidata predefinita in tutti i workbench, esempi modificabili, linguaggio italiano semplice, unità visibili, motivazioni degli errori e percorso di recupero. Non rendere obbligatoria la conoscenza del DAG, JSON o CAD per operazioni standard. Conservare possibilità avanzate e consensi. Prima della beta svolgere test browser con utenti non esperti: completamento autonomo, errori, recupero, salvataggio, download, uso da tastiera e leggibilità. Non dichiarare usabilità dimostrata finché questi collaudi non sono eseguiti.

## Stato delle verifiche

I motori TS e Python e le tre ricette campione sono testati; Svelte non compilato per Vite assente. Nessun test browser, prova con utenti reali o pubblicazione online. I template sono esempi non una generazione AI; i provider non sono stati contattati. L'applicazione resta in sviluppo.
