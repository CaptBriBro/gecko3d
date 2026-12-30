# Unified AI Designer — v2.22.0-dev.1

## Obiettivo

Primo coordinatore comune delle ricette deterministiche già presenti in Forma Maker Studio. Non è un nuovo kernel CAD né un agente che esegue codice o strumenti arbitrari. Riusa ProjectAssistantService per le modifiche CAD/ECAD, i motori locali per gli asset organici e le API esistenti di fluidica e produzione. Il motore AI è facoltativo: tutto il flusso di revisione funziona anche con JSON scritto o incollato a mano. I workbench precedenti rimangono disponibili.

Il coordinatore ha **una sola azione discriminata per proposta**; `project_patch` può contenere la sequenza di operazioni compatibili già supportata dall'assistente del progetto. Le operazioni su asset differenti sono proposte successive e approvate separatamente; non esiste ancora un DAG di lavorazioni, un rollback distribuito, un aggiornamento associativo automatico o un pianificatore autonomo multi-step. Per mantenere un collegamento verificabile tra proposte e risultati, il progetto (inclusa revisione) è uno snapshot esplicito del client e l'asset è letto dall'archivio locale.

## Azioni disponibili

| `action.kind` | Schema di `options` (o campi specifici) | Output |
|---|---|---|
| `project_patch` | `AssistantDraft` con operazioni esistenti (CAD, meccanica, template, ECAD, posizionamento, enclosure) | Project aggiornato con cronologia/undo |
| `segment` | `SegmentOptions` | GLB segmentato |
| `shell` | `ShellOptions` | GLB con cavità del guscio |
| `cavity` | `CavityOptions` | GLB con vani/ingombri |
| `surface_grid` | `MeshGridOptions` | GLB con perforazioni proiettate |
| `lattice` | `LatticeOptions` | GLB TPMS, anche target, rinforzi e drenaggi |
| `organic_enclosure` | `recipe: HybridRecipe`, `settings: HybridSpatialSettings`, `placement: EnclosurePlacement` direttamente in `action` | GLB del vano completo |
| `bent_tube` | `BendRecipe` | Kit CAD STEP/STL del tubo e del lume |
| `reducer` | `ReducerRecipe` | Kit CAD STEP/STL del riduttore |
| `open_channel` | `OpenChannelRecipe` | GLB con condotto passante |
| `manufacturing_analysis` | `AnalysisOptions` | Rapporto JSON, senza modifica della mesh |
| `print_job` | `PrintJobOptions` | Kit 3MF/STL orientato e parametri JSON |

Le ricette rispettano i limiti, la scala e i sistemi di riferimento dei motori originari. Le coordinate organiche sono in mm locali, non in coordinate scena; scegliere l'asset e misurare le quote nel workbench Organic. L'azione `organic_enclosure` non sostituisce l'esportatore completo dell'assemblaggio: archivia il vano sigillato, anche quando lo studio verifica il piano di apertura; per corpo/coperchio, overlay ECAD e STEP usare il pannello specifico. Analogamente i nuovi kit non includono tutte le successive lavorazioni combinate (cerniere, magneti, flange, inserti) attraverso questo coordinatore: sono ancora disponibili nei workbench dedicati.

Le operazioni di mesh che ricostruiscono la geometria (griglie proiettate, canali voxel e reticoli drenati) possono perdere le texture attive; l'asset originale resta immutato. Segmentazione geometrica non semantica, gusci/vani chiusi, proprietà meccaniche e isolamento rimangono soggetti ai limiti del motore. Non sono certificazioni di produzione.

## Uso del workbench

1. Aprire **AI · Unified Designer**. Selezionare un asset organico se necessario e scrivere descrizione, quote e vincoli confermati. L'asset è scelto dall'utente, non dal provider.
2. Modalità manuale: scegliere un esempio JSON o incollare la proposta e convalidarla. È possibile scaricare il prompt/schema per un utilizzo esterno dopo averlo ispezionato. Il JSON restituito da un provider esterno è trattato come input non fidato e ricondotto al contratto tipizzato.
3. Modalità provider: preparare il contesto, ispezionare il testo, scegliere un profilo configurato e approvare l'invio. Si inviano testo, dati del progetto e metadati dell'asset, **non** GLB, immagini, PDF, credenziali o percorsi di file. Il contesto può includere dati riservati, dimensioni, nomi, pin e cronologia approvata. Il provider può avere costi; il sistema non determina crediti o tariffe. Se si cambia contesto, ricetta o profilo, rivedere le autorizzazioni. Non viene invocato Tripo MCP.
4. La proposta è editabile. Se il modello non dispone di informazioni sufficienti, deve restituire `action:null` con `questions` non vuote. Rispondere alle domande nella descrizione e creare una nuova proposta. Se si modifica JSON o contesto, riconvalidare.
5. Calcolare la revisione. Il backend invoca il motore reale, verifica gli errori noti e produce un hash del risultato, non una conferma del modello AI. Gli output GLB possono essere visualizzati in anteprima senza archiviare. Nel caso CAD/ECAD il nuovo pannello presenta cambiamenti, avvertenze e blocchi dell'assistente esistente; per le viste CAD dettagliate utilizzare i workbench originali. Nel caso di analisi il rapporto contiene anche la mappa voxel.
6. Approvare esplicitamente la lavorazione. Il backend ricalcola; confronta il fingerprint e rifiuta modifiche o risultati discordanti. Per un progetto modificato, il client usa compare-and-swap locale e richiede il consueto salvataggio esplicito. Per un derivato GLB, crea una nuova voce `parent_id`; l'originale non cambia. Per un kit, verifica CRC e corrispondenza del report interno con quello revisionato. Il file ZIP può avere timestamp e header STEP diversi, non è approvato bit per bit. Per un report, restituisce JSON senza modifiche persistenti.

Un hash di revisione è un vincolo di coerenza, **non** una firma, un token di autenticazione, un lock o una prova di approvazione umana. L'API è locale e usa il confine sessione/host esistente. Non c'è protezione single-use/replay: riapprovazioni ripetute possono creare voci di archivio distinte. Non esiste transazione globale col DB; il progetto inviato è lo snapshot del client. Un aggiornamento esterno simultaneo non viene bloccato dal nuovo coordinatore. Per il progetto, il client impedisce la sostituzione di uno snapshot non più corrente.

## Contratto JSON e API

`UnifiedDraft` è un modello Pydantic discriminato, campi sconosciuti rifiutati e numeri non finiti vietati nei modelli tipizzati. Esempio manuale:

```json
{
  "message": "Tubo curvo CAD con due tratti",
  "questions": [],
  "warnings": ["Nessuna verifica fisica della pressione."],
  "action": {
    "kind": "bent_tube",
    "options": {
      "points_mm": [[0, 0, 0], [30, 0, 0], [30, 30, 0]],
      "inner_diameter_mm": 4,
      "wall_mm": 2,
      "bend_radius_mm": 10,
      "separation_mm": 2
    }
  }
}
```

Il contesto `UnifiedContext` contiene `project`, `instruction` (max 5000 caratteri), `asset_id` (ID archivio locale o null). Le route JSON sotto `/api/unified` usano l'autenticazione locale `X-Forma-Token` e verificano l'esistenza del progetto.

| Endpoint | Campi aggiuntivi al contesto | Esito |
|---|---|---|
| `POST /prepare` | Nessuno | `system`, `user`, `context_hash`, `transfer_hash`, metadati asset e avvertenza |
| `POST /bind` | `draft` | Proposta validata associata al contesto, modello `manual` |
| `POST /generate` | `profile_id`, `consent:true`, `transfer_hash` del prompt appena preparato | Proposta JSON da provider allowlisted; nessuna modifica |
| `POST /review` | `proposal` | `review_hash`, `kind`, `output`, `report`, `warnings`, `blockers` |
| `POST /preview-mesh` | `proposal`, `review_hash`, `confirmed:false` | GLB in memoria, nessuna scrittura |
| `POST /execute` | `proposal`, `review_hash`, `confirmed:true` | JSON per project/asset/report o ZIP binario per kit |

Il prompt include il contesto del progetto ridotto dal precedente assistente, la descrizione e solo i metadati dell'asset scelto, con lo schema completo `UnifiedDraft.model_json_schema()`. Il solo schema è circa 196 kB JSON: provider con contesti ridotti possono non supportarlo. Nessuna selezione implicita di endpoint o modello, nessun accesso al file GLB dal provider, nessuna chiamata a Tripo. I profili vengono caricati tramite `FORMA_LLM_PROFILES` con gli adapter preesistenti `chat_completions` e `ollama`, credenziali dal server. Provider remoto HTTPS o locale HTTP loopback secondo il registro già esistente. Nessun provider effettivo è stato invocato nei test. Il fingerprint del contesto lega progetto completo, descrizione e metadati asset; `transfer_hash` lega il testo effettivo preparato per l'invio. Il fingerprint della revisione include proposta, output, report, warning e blocker; per i GLB include anche SHA-256 dei byte derivati. Nessun codice arbitrario, URL o script è accettato come nuova azione.

## Python

```python
from forma.services.unified_designer import (
    UnifiedDesigner, UnifiedDraft, BindRequest, ReviewRequest, ExecuteRequest,
)
# assistant, providers, archive sono istanze dei servizi Forma già configurati.
svc = UnifiedDesigner(assistant, providers, archive)
context = dict(project=project, instruction='Quote confermate per il tubo', asset_id=None)
draft = UnifiedDraft(message='Tubo', action={
    'kind': 'bent_tube',
    'options': {'points_mm': [[0,0,0],[30,0,0],[30,30,0]],
                'inner_diameter_mm': 4, 'wall_mm': 2,
                'bend_radius_mm': 10, 'separation_mm': 2},
})
proposal = svc.bind(BindRequest(**context, draft=draft))
request = ReviewRequest(**context, proposal=proposal)
review = svc.review(request)
# Dopo aver ispezionato report e avvertenze e ottenuto approvazione:
kit = svc.execute(ExecuteRequest(**request.model_dump(),
                  review_hash=review['review_hash'], confirmed=True))
```

## Demo e verifiche

`examples/unified-designer-demo/generate.py` contiene sei proposte manuali complete con report e geometrie. Richiede le sorgenti degli esempi precedenti incluse nell'archivio cumulativo; usare `PYTHONPATH=backend python examples/unified-designer-demo/generate.py`, poi `render.py` con Matplotlib per una tavola dimostrativa CPU. Le demo sono ricette manuali, non un risultato di un LLM reale. Il primo caso sposta U2 a X22 Y5 mm e ruota a 90°, poi rigenera corpo e coperchio con parete 2,2 mm; le specifiche elettriche dimostrative sono ancora da confermare, come indicato dalle avvertenze. Il secondo usa una ricetta ibrida separata preesistente, ingombro 69,62 × 26,08 × 30,15 mm, non lo stesso progetto elettrico del primo. Il tubo è un kit CAD indipendente (Ø interno 4 mm, R10, 55,71 mm). La sequenza reticolo → analisi → print job opera invece sullo stesso derivato: due drenaggi, volume rimosso 13,014%, 100% nuovi vuoti comunicanti sulla griglia, 5,814% voxel materiali da riesaminare per soglia spessore di 3 mm, 3MF orientato con ingombro 64 × 44 × 42 mm. Originali conservati; il derivato drenato è neutro. 13 geometrie reimportate (4 STEP, 5 STL, 3 GLB, 1 3MF). Il render è in materiale neutro, non screenshot del workbench; la texture del vano sigillato rimane nel file GLB. Il taglio illustrativo del vano è calcolato in render.py, non un nuovo output dell'azione unified.

## Residui

Prossimo incremento dev.2: piano multi-step a dipendenze esplicite, collegamento output→input, revisione e gestione degli errori per ogni passaggio, libreria di ricette, selezioni di facce guidate e misure fornite dal motore, riduzione dello schema per provider con contesti piccoli. Aggiungere prove su provider reale con consenso, multimodale immagini/PDF con selezione e privacy, bridge Tripo con autorizzazione esplicita per invio/costi, eventuali adapter locali di pianificazione. Restano da sviluppare una preview CAD/ECAD comune e tutti gli altri motori organici combinati, verifiche fisiche, integrazione slicer reale, ngspice live, build/browser/DB. Non presentare questa release come prodotto autonomo o beta verificata.
