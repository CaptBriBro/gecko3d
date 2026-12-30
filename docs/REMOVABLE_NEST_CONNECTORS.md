# Chiave universale removibile — v2.19.0-dev.16

## Interfaccia e funzionamento
Due box con **guide femmina identiche** sul lato da collegare possono essere accostati senza un maschio sporgente solidale. La chiave a doppia coda di rondine è un terzo pezzo, inserito lungo Z dal basso dopo l'accostamento; il profilo rettangolare è disponibile per centraggio ma non trattiene la separazione trasversale. Il gioco tra i box è `clearance` (lo stesso gioco che governa le cave legacy). La chiave non ha un fermo assiale, una linguetta di presa o un meccanismo di scatto; non è una garanzia di tenuta, resistenza, trattenimento durante il trasporto o montabilità pratica.

La comunicazione è indipendente: il tunnel rettangolare e le porticine precedenti possono convivere con due guide femmina disassate sul medesimo lato. Il backend riserva gli ingombri reali di tunnel, guide, viti, livelli e accessori e rifiuta sovrapposizioni. Le guide maschio solidali continuano a non essere ammesse sul lato di un tunnel. Sono supportati fino a otto guide nel singolo box; le liste rimangono nella ricetta della classe.

## Parametri della chiave
| Nome | Default | Intervallo / descrizione |
|---|---:|---|
| `style` | `dovetail` | `dovetail` / `rectangular` |
| `width` | 10 | 4–30 mm, larghezza collo |
| `depth` | 4 | 2–10 mm, profondità nominale per lato |
| `flare` | 2 | 0,5–5 mm, allargamento di ciascun fianco della coda di rondine; ignorato nel profilo rettangolare |
| `height` | 12 | 4–80 mm, altezza lungo Z |
| `clearance` | 0,25 | 0,1–0,8 mm, distanza nominale fra le due facce |

L'ingombro lungo l'asse di accoppiamento è `2*depth+clearance`; quello trasversale è `width+2*flare` per il trapezio e `width` per il rettangolo. Tutte le lunghezze in mm, rotazioni in radianti come nel bridge CAD.

## Python / API / classi OOP
`cad.nest_connector(**settings)` genera la chiave autonoma a origine locale. È anche un generatore OOP (`cad.define_assembly_generator('Chiave','nest_connector',...)`) e un comando `MechanicalCommand(kind='nest_connector',...)` condiviso dal backend. Il wizard contiene le quote della chiave; la GUI Svelte non è ancora compilata/verificata.

```python
common = dict(width=100, length=110, height=30, chambers=1,
              left_enabled=False, right_enabled=False,
              screw_style='boss', screw_count=0)
a = common | dict(right_enabled=True, right_open=True,
    side_rails=[dict(side='right', role='female', offset=y) for y in (-33,33)])
b = common | dict(width=120, left_enabled=True, left_open=True,
    side_rails=[dict(side='left', role='female', offset=y) for y in (-33,33)])
p = cad.nest_connector_plan(a,b,axis='x')
A = cad.define_assembly_generator('ModuloA','modular_nest',**a)
B = cad.define_assembly_generator('ModuloB','modular_nest',**b)
A(name='A')
B(name='B',location=p['offset'])
for k in p['keys']:
    key = cad.nest_connector(**k['settings'])[0]
    key.location = k['position']
    key.rotation_euler = k['rotation']
```

Il piano è **non distruttivo e calcolato esplicitamente** dalle due ricette, non dalla geometria corrente di istanze editate manualmente. Abbina le guide opposte ordinate per offset, valida geometria nominale, traslazione, allineamento del tunnel se presente, accostamento dei box in cinque pose e inserimento di ogni chiave dal basso in nove pose, includendo tutte le parti generate e le altre chiavi. Restituisce `offset`, `keys` (settings/position/rotation), `insertion_samples` e `structural_only` (vero se nessun tunnel sulle facce accoppiate). Se il tunnel esiste, non significa che le porticine siano aperte. Gli assi supportati sono X/Y, senza rotazioni arbitrarie dei box. In Y la chiave ruota di pi/2. Le quote corrispondenti delle due guide devono essere compatibili, anche se le dimensioni globali dei box sono diverse. Non sono supportate coppie con tunnel presente da un solo lato o con disassamento non coerente con le guide.

Il piano non è un vincolo persistente; dopo ogni variazione delle ricette ricalcolarlo e riposizionare le parti. Non confondere con il precedente `mate_nest`, dedicato ai tunnel maschio/femmina e non ai nuovi connettori. Il nuovo metodo di piano è accessibile via Python; il comando di generazione chiave è accessibile via API/wizard/LLM strutturato, non verificato con provider o browser reali.

## Esempio riproducibile
`examples/removable-key-demo/generate.py` genera due classi diverse (100×110×30 e 120×110×30 mm), con cornice, lastra, quattro fori vite per box, tunnel centrale e due chiavi. `pair.json` conserva le istanze, `results.json` le pose e i volumi, e `render.py` crea tre viste da STL. Il kit esporta 10 STL e 10 STEP. La geometria CAD non certifica la sicurezza per animali: prove di fuga, umidità, materiali, aerazione, assemblaggio fisico, tolleranze e carichi rimangono obbligatorie prima dell'uso.

## Evoluzioni previste
Inserimento dall'alto con accesso dedicato e fermo positivo; cartucce-porta/tappi universali; bocchettoni superiori e inferiori; adattatori tubo–box–torre; rete persistente con chiavi e Z; nucleo torre organico; outworld; ventilazione, sensori e guarnizioni. Non ancora implementati.
