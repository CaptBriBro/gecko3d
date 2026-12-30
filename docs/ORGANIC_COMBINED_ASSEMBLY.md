# Organic Combined Assembly Designer — v2.21-dev.8.8

## Obiettivo

Combinare in una singola ricetta riproducibile il montaggio della cartuccia organica (dev.8.1), la cerniera con adattatori e ponte removibile (dev.8.3), la gola perimetrale (dev.8.4), il condotto a U con porte inferiori (dev.8.5) e i fissaggi delle flange (dev.8.6). Non si sovrappongono kit generati separatamente: il motore prepara la stessa mesh e lavora i piloti sul risultato finale. I moduli precedenti rimangono utilizzabili indipendentemente.

## Parametri e procedura

`AnchoredHingeRequest` aggiunge tre campi opzionali:

| Campo | Tipo | Significato |
|---|---|---|
| `gasket` | `GasketSpec` o null | Gola continua rettangolare nel riferimento XY della cartuccia, profondità indipendenti, dimensioni guarnizione libera, margine |
| `ports` | `PortSpec` o null | Condotto U, porte sul fondo, flangia, innesto, gola anulare, raggi e giochi |
| `port_fastening` | `PortFastening` o null | Due fori per flangia e piloti ciechi, dimensioni nominali teste |

Le porte richiedono `gasket`; `port_fastening` richiede le porte. Il ponte resta opzionale. Non vengono combinate automaticamente le sedi magnetiche, i perni liberi, un canale sigillato preesistente o gli sportelli. Usare il modello pieno originale, non un derivato già lavorato; coordinate e scala in mm locali. Il taglio +X deve lasciare una superficie per gli adattatori e materiale sufficiente attorno alla gola. Il piano di fondo per le porte deve rispettare anche il vano e la gola. I due tagli sono permanenti sul derivato e ciascuno ha il limite di asportazione previsto dal modulo che lo esegue. Non rappresentano un limite cumulativo globale.

```python
from pathlib import Path
from forma.services.organic_hinge import (
    AnchoredHingeRequest, ClosureBridgeSpec,
    study_hinge_attachment, export_hinge_attachment,
)
from forma.services.organic_mounting import MountingRequest
from forma.services.organic_seal import GasketSpec
from forma.services.organic_ports import PortSpec, PortFastening

root = Path('examples/organic-mounting-demo')
src = (root/'original.glb').read_bytes()
mounting = MountingRequest.model_validate_json((root/'integrated/recipe.json').read_text())
r = AnchoredHingeRequest(
    mounting=mounting, face_x_mm=75,
    bridge=ClosureBridgeSpec(y_mm=32), gasket=GasketSpec(),
    ports=PortSpec(flange_diameter_mm=26), port_fastening=PortFastening(),
    opening_deg=90,
)
q = study_hinge_attachment(src, 110, r)
# Dopo revisione esplicita di quote, asportazioni e risultato dello studio:
Path('combined-kit.zip').write_bytes(export_hinge_attachment(src, 110, r, q['snapshot'], confirmed=True))
```

L'esempio dipende dalla scala 110 mm/unità e dalla forma dimostrativa, non sono quote universali. La posizione +X=65 della vecchia dimostrazione non lascia il margine richiesto dalla gola; +X=75 è compatibile nell'esempio. Le ricette legacy senza nuovi campi conservano la modalità cerniera originaria; gli snapshot precedenti vanno ricalcolati dopo l'aggiornamento.

## Pipeline geometrica e verifiche

1. Tagliare il fianco +X e controllare il volume residuo. Se presente, generare la cartuccia e la gola tramite `prepare_seal`, oppure la variante con porte attraverso `prepare_ports`.
2. Ricavare i piloti laterali nelle due metà finali: impronta completa sulla regione planare, controllo conservativo AABB contro tutte le altre superfici, winding nel materiale, bilancio del volume e chiusura topologica. Eventuale ponte con altri due piloti.
3. Controllare le interferenze volumetriche CAD fra foglie, perno e adattatori nelle pose campionate ogni massimo 15°, oltre alla separazione conservativa dalle metà del guscio. Le parti idrauliche sono fisse sotto il piano di apertura; verificare anche la loro non-intersezione con la ferramenta nelle pose campionate. Il ponte è escluso dalle pose aperte e va rimosso insieme alle viti.
4. In posizione chiusa, verificare non-intersezione del proxy compresso della guarnizione perimetrale con la ferramenta e i raccordi. Dopo i piloti ripetere le sonde sulla gola (quattro lati, due metà, cavità e fondo solido) e, se presente, sull'asse del condotto sopra il piano di fondo. Queste sonde non equivalgono a una certificazione continua di spessore o tenuta.
5. Esportare STL/GLB separati per corpo e coperchio, STEP/STL delle parti CAD e riferimenti nominali. Gli STL e STEP sono reimportati e verificati per validità/volume. Le zone non lavorate mantengono UV e buffer originali; piani, gole e fori sono neutri.

Il report estende i campi legacy con `seal`, `ports`, `closed_gasket_hardware_clear`, `groove_probes_after_drilling`, `port_hardware_clear_at_samples`, `port_centerline_after_drilling`, `gasket_motion_verified` (sempre false). Le chiavi `seal` e `ports` contengono rapporti di fasi intermedie; i flag post-foratura sono i controlli finali. Le sonde sull'asse sono nominali e campionate, non CFD. Nessun movimento del proxy guarnizione è validato: non usare il modello rigido per dedurre deformazioni o forze.

## GUI e API

Nel pannello Organic, sezione **Cerniera ancorata su fianco piano**, importare la ricetta completa o quella cartuccia, utilizzare eventualmente i pulsanti esempio guarnizione/porte e modificare JSON. L'interfaccia propone X=75 ma deve essere adattata all'asset effettivo. Calcolare lo studio, ispezionare i risultati, visualizzare l'anteprima, confermare ed esportare. Il progetto ECAD corrente sostituisce lo snapshot importato quando presente. La route `POST /organic/hinge-attachment` rimane invariata (`project_id`, `asset_id`, `recipe_json`, `action=study|preview|export`, `snapshot`, `confirmed`); verifica asset e progetto, ricalcola lo studio prima dell'export. Nessuna chiamata a Tripo. L'originale non viene sovrascritto.

## Kit

- `organic-body.glb/stl`, `organic-lid.glb/stl`: metà separate.
- `hinge/`: foglie, perno, adattatori, ponte opzionale; ferramenta reale esclusa.
- `cartridge/`: parti della cartuccia.
- `ports/`: raccordi opzionali.
- `REFERENCE-gasket/`: guarnizione libera e proxy installato perimetrali e proxy anulari. **Riferimenti, non guarnizioni qualificate da stampare**. Non montare contemporaneamente modello libero e compresso.
- `REFERENCE-only.glb`: anteprima con coperchio organico rimosso, riferimenti e proxy installato; non stampare. La guarnizione libera è esclusa dall'overlay.
- `recipe.json`, `report.json`, `README.txt`.

Demo riproducibile: `PYTHONPATH=backend python examples/organic-combined-hinge-demo/generate.py` e `python examples/organic-combined-hinge-demo/render.py`. Rendering CPU da triangoli realmente esportati, non screenshot del browser. Eseguire anche `PYTHONPATH=backend python examples/organic-combined-hinge-demo/verify_pilots.py`: verifica indipendente di otto piloti finali (sonde nel foro, oltre il fondo cieco e a lato).

## Limiti e prossima fase

Cerniera ancora solo sul fianco +X; nuove aperture arbitrarie su superfici curve, orientamento libero dei giunti, combinazione con sedi magnetiche e sportelli, collisioni continue complete e cinematica dell'elastomero rimangono aperti. Le guarnizioni sono proxy nominali; nessuna prova di tenuta, pressione, serraggio, resistenza, ritenzione perno, montaggio, carico o stampabilità. Non usare prototipi non collaudati con fluidi in pressione o vicino a elettronica alimentata. Conservare i requisiti residui nella roadmap; prossimo blocco dev.9 Print & Manufacturing, in particolare griglie parametriche, gyroid/TPMS, densità e pelle esterna. Non confondere griglie passanti e reticoli interni chiusi.
