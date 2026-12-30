# Unified AI Workflow — v2.22-dev.2

## Obiettivo

Coordinamento di 1–8 azioni tipizzate già disponibili in `UnifiedDesigner`: modifiche CAD/ECAD, segmentazione, guscio, cavità, griglie superficiali, reticolo TPMS, Organic Enclosure, tubo curvo, riduttore, condotto passante, analisi manufacturing e print job. Il motore non esegue codice libero, non invia file, non chiama Tripo. Non è un sistema di progettazione autonoma, né un solver automatico delle dipendenze geometriche.

## Contratto del piano

`WorkflowPlan` contiene `message`, `questions`, `warnings`, `steps`. Un piano eseguibile ha almeno un nodo e nessuna domanda irrisolta. In caso di dati mancanti, `steps=[]` e `questions` non vuoto. Ogni nodo `WorkflowStep` ha:

- `id`: identificativo univoco minuscolo, massimo 32 caratteri, solo lettera iniziale e lettere/cifre/_/-. `root` è riservato. L'ordine della lista deve essere topologico: nessun riferimento futuro, ciclo o auto-dipendenza.
- `title`: titolo da rivedere; `action`: una delle dodici azioni discriminate con parametri convalidati dal motore esistente.
- `project_from`: `root` (default), oppure ID di un nodo `project_patch` precedente. Il risultato è uno snapshot di progetto, non una transazione DB.
- `asset_from`: obbligatorio per azioni che lavorano su mesh. `root` identifica l'asset selezionato dall'utente, oppure ID di un precedente nodo che produce un GLB. Vietato per azioni senza ingresso mesh. I derivati mantengono scala e riferimento locale; un derivato prodotto con uno stato di progetto non può essere combinato con un differente stato di progetto. Questo controllo è sul fingerprint di stato ingegneristico (esclude cronologia e revisione). L'asset radice è selezionato esplicitamente dall'utente; non si deduce l'attualità di eventuali derivati radice preesistenti.
- `after`: lista facoltativa di nodi precedenti che costituiscono gate di revisione. Non passa dati di report come parametri, non calcola formule né garantisce che l'utente abbia risolto tutte le avvertenze. Tutti i nodi sono ricalcolati nell'ordine indicato, anche i rami indipendenti.

Esempio:

```json
{
  "message": "Guscio, analisi e stampa",
  "steps": [
    {"id":"shell","title":"Guscio","asset_from":"root","action":{"kind":"shell","options":{"wall_mm":3,"pitch_mm":1}}},
    {"id":"analysis","title":"Analisi","asset_from":"shell","action":{"kind":"manufacturing_analysis","options":{"voxel_mm":1,"minimum_thickness_mm":3}}},
    {"id":"print","title":"Stampa","asset_from":"shell","after":["analysis"],"action":{"kind":"print_job","options":{"bed_mm":[220,220,250],"build_axis":"+z"}}}
  ]
}
```

La ricetta precedente è un esempio, non necessariamente compatibile con ogni modello. Verificare scala, misure, parete e budget. Le griglie superficiali, le cavità e l'alleggerimento volumetrico sono azioni distinte, con limiti propri.

## Revisione ed esportazione

Il piano viene associato al fingerprint completo del progetto iniziale, all'istruzione e ai metadati verificati del GLB radice (incluso SHA-256). Il backend ricalcola ogni nodo da input verificati, confronta i token del prefisso approvato e produce il prossimo rapporto. Il token del nodo lega il piano intero, posizione, input, rapporto e tutti i token precedenti. Un cambio anche in un ramo successivo invalida tutte le approvazioni: scelta conservativa iniziale. Le impronte non sono credenziali di autenticazione, firme o autorizzazioni transazionali; la UI richiede una conferma per ogni nodo, il server verifica la coerenza dei token e rifiuta i blocchi.

I GLB intermedi sono mantenuti solo in memoria, con ID virtuali deterministici, parent_id e SHA-256; non sono inseriti nell'archivio Organic. Gli snapshot CAD/ECAD vengono ottenuti dai controlli del servizio Assistant, senza chiamarne l'applicazione con cronologia. Non sono salvati nel DB e non aggiungono voci alla cronologia. Le modifiche vengono controllate per fingerprint, errori elettrici e geometrici noti, non certificate per ogni aspetto fisico. I kit zip dei nodi terminali sono prodotti soltanto all'esportazione definitiva; i report interni devono coincidere con quelli revisionati.

### API JSON

Tutte le route sono sotto `/unified/workflow` (il coordinatore precedente resta invariato):

- `GET /schema`: JSON Schema del piano.
- `POST /prepare`: `UnifiedContext` (`project`, `instruction`, `asset_id` opzionale), restituisce testo esatto, schema, metadati e `transfer_hash`.
- `POST /generate`: contesto + `profile_id`, `transfer_hash`, `consent=true`, ritorna piano strutturato. Il profilo è selezionato dall'utente; provider opzionale. Nessun GLB/PDF/immagine inviato. Il consenso è esplicito, non una firma; l'hash lega i testi, non l'identità autenticata o la configurazione interna del provider.
- `POST /review`: contesto + `plan` + `approved` (lista di hash dei nodi precedenti, inizialmente vuota). Restituisce `next` con `review`, `approval_hash`, `source_sha256`, `project_state`, `completed` e `complete`.
- `POST /preview`: stessi campi + `review_hash` = `next.approval_hash`. Solo nodo con output asset e senza blocchi; GLB non pubblicato.
- `POST /export`: stessi campi di review, con tutti i token in ordine + `confirmed=true`. Ricalcolo integrale e ZIP. Se qualsiasi nodo è obsoleto o bloccato, nessun kit viene consegnato.

Nessun servizio aggiuntivo, nessuna migrazione DB. Limiti: otto nodi, budget cumulativo di input/artefatti serializzati di 128 MiB (non è una garanzia del consumo totale RAM del kernel), limiti dei singoli motori. Il ricalcolo ripetuto ha costo crescente; non vi sono cache persistenti, ripresa dopo riavvio, job asincroni, lock DB o riuso selettivo dei rami. Non vi è parallelismo fra rami.

### Python

```python
from forma.services.unified_workflow import UnifiedWorkflow, WorkflowRequest, WorkflowExport
# unified è il servizio UnifiedDesigner già inizializzato
w = UnifiedWorkflow(unified)
c = WorkflowRequest(project=project, instruction='Quote confermate', asset_id=asset.id,
                    plan=plan, approved=[])
r = w.review(c)
# Dopo aver esaminato la ricetta, il risultato e tutte le avvertenze:
c = c.model_copy(update={'approved': [*c.approved, r['next']['approval_hash']]})
# Ripetere review e approvazione esplicita per i successivi nodi.
# Solo quando complete=True:
kit = w.export(WorkflowExport(**c.model_dump(), confirmed=True))
```

### Workbench

Nel workbench Unified AI Designer è presente un pannello Workflow multi-step: descrizione, selezione asset radice, esempio manuale modificabile, preparazione e approvazione contesto AI, lista nodi, rapporto/anteprima, conferma nodo, revoca ultima/tutte le approvazioni, esportazione finale. Il frontend controlla anche lo stamp dei valori correnti; il backend ricalcola e non si fida del client. Se il progetto o il piano cambiano, ricominciare la revisione. Non c'è ancora editor grafico drag-and-drop. Il pannello è integrato nei sorgenti, non verificato in un browser reale.

## Contenuto del kit finale

- `inputs/project.json`, `inputs/context.json`: snapshot di partenza e istruzione.
- `inputs/source.glb`, `inputs/asset.json` se un asset è selezionato: bytes e scala originali (non caricati su provider). Il kit contiene quindi dati del progetto: gestire come archivio locale.
- `plan.json`, `manifest.json`: piano, root hash, rapporti e token del prefisso approvato; riferimenti agli output virtuali.
- `steps/<id>/review.json`: report del nodo; `model.glb` per asset, `project.json` per snapshot CAD/ECAD, `kit.zip` per export CAD/print. Un nodo di analisi produce il solo report.

Gli ID degli asset intermedi sono virtuali e non utilizzabili nelle route Organic. Per importare un risultato, scegliere manualmente il GLB nel workbench Organic, indicare scala corretta, registrare il parent reale dove applicabile; riesaminare il progetto JSON prima di salvarlo o usarlo tramite i servizi esistenti. Non c'è ancora importazione atomica del workflow o aggiornamento automatico della cronologia. Reimportare il sorgente con un nuovo ID richiede nuove approvazioni. Le viste/texture dei singoli motori mantengono le limitazioni precedenti.

## Dimostrazione

`examples/unified-workflow-demo/generate.py` contiene un piano manuale a cinque nodi: patch CAD/ECAD (U2 a X22 Y5, 90°, parete case 2,2 mm), reticolo organico drenato, analisi e 3MF sullo stesso derivato, tubo curvo come ramo CAD indipendente. Il reticolo non è un contenitore fisicamente integrato con il case CAD: il workflow usa la stessa fotografia dello stato del progetto, ma le geometrie sono distinte. La demo controlla che gli hash sorgente di analisi e print coincidano con l'output lattice, che il sorgente originale non cambi e che la mesh preview sia identica all'export. Le ricette sono manuali, non output di un LLM reale. `render.py` crea una tavola dalle geometrie effettive e dalla mappa voxel.

## Residui

Provider reali, selezione granulare del contesto, input multimodali con immagini/PDF, Tripo MCP autorizzato, registrazione/ripresa persistente del DAG, caching per sottoalbero, import transazionale e associazioni parametriche fra report e ricette, nuovi motori meccanici combinati, browser/Vite/SQLModel reale/ngspice/slicer e prove fisiche rimangono aperti. Nessuna certificazione di stampabilità, resistenza, tenuta, comportamento elettrico o montaggio.
