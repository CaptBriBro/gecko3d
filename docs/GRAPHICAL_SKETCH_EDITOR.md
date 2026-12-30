# Editor grafico Sketch misto (dev.10)

Stato sperimentale: i sorgenti sono implementati; compilazione SvelteKit e browser non verificati. Il backend è l'autorità dei vincoli e della validità B-rep.

1. Nel profilo parametrico scegliere **Profilo misto (grafico)**. La bozza parte dal profilo corrente. Per ridisegnare l'esterno usare Svuota / rimuovi contorno; prima rimuovere esplicitamente gli eventuali vincoli che lo referenziano.
2. Scegliere Segmento (inizio, fine), Arco 3 punti (inizio, punto intermedio, fine) o Cerchio (centro, punto sulla circonferenza). I click usano una griglia XY con snap e scala configurabili. Inserire in ordine di percorrenza. Un cerchio occupa da solo il suo contorno.
3. Aggiungere un foro per un nuovo contorno interno; selezionare il contorno attivo prima di disegnare. Massimo 24 entità complessive e 8 fori, un solo esterno. Il backend rifiuta incroci, annidamenti e fori incompatibili.
4. Selezionare un'entità dal disegno o dal menu A. Per tangenza scegliere B come successiva nel medesimo contorno. Per coincidenza scegliere le due entità e i relativi punti. Le quote raggio/lunghezza sono modificabili nell'elenco; i sette vincoli corrispondono al DTO già esistente. Rimuovere esplicitamente i vincoli prima di cancellare entità referenziate.
5. Risolvi anteprima: il backend valida e restituisce coordinate risolte, DOF locali e residuo. Risolvi e applica trasmette il profilo risolto al componente genitore. Non salva automaticamente su database e non verifica da solo l'intera timeline. Per applicazione transazionale a un corpo esistente usare il servizio `mixed_sketch_update` già documentato.
6. Editor JSON: validazione server prima di caricare nella bozza; l'import non applica direttamente al progetto. Ripristina dati sorgente scarta la bozza. Se il profilo sorgente cambia, l'editor blocca l'applicazione fino al ripristino.

Non sono inclusi drag interattivo, riordino delle entità, snap a punti geometrici, pan, undo/redo, quote CAD con linee di estensione, riassociazione topologica o solver più generale. Le etichette mostrano ID e quote di raggio/lunghezza; non rappresentano una verifica geometrica. Non si tratta di un test browser.

Demo riproducibile: da `frontend` eseguire `npm run test:sketch`; da root `node examples/graphical-sketch-demo/create.cjs`, poi `PYTHONPATH=backend python examples/graphical-sketch-demo/verify.py` con le dipendenze backend installate. Il demo usa le stesse funzioni di costruzione dei click e verifica B-rep, STEP e volume.
