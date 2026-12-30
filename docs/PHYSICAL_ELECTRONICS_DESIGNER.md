# Physical Electronics Designer — v2.20.0-dev.2

## Modello comune
Project.nets resta canonico; PrototypeRecipe è una realizzazione separata. Il nuovo montaggio è opzionale, le associazioni manuali dev.1 restano utilizzabili. Breadboard, perfboard e stripboard possono coesistere. PCB rimane nel LayoutService, non ancora nella medesima ricetta fisica. Massimo 32 basette, 20.000 fori e 400 pin complessivi, inclusi quelli derivati; massimo 100 mounts.

## Basetta
Coordinate locali zero-based row/column. `origin` indica la posizione XYZ del primo foro sulla superficie superiore; `rotation` (0/90/180/270) attorno a Z. `pitch` uniforme se assi assenti. `x_positions` (colonne) e `y_positions` (righe) sono opzionali, crescenti, iniziano a zero e contengono una coordinata per colonna/riga: rappresentano anche fessure non uniformi. `margin` (default 2 mm) è uniforme sui quattro bordi; `thickness` (default 1,6 mm) va sotto la superficie. `hole_diameter` opzionale. Misurare dimensioni e contatti della basetta reale. La geometria non altera la topologia: `split` e `groups` mantengono il significato dev.1. Nessuna libreria commerciale verificata.

## Posizionamento dei componenti
`mounts`: una ricetta per istanza, non combinabile con placements manuali della medesima istanza. `anchor` è il foro di riferimento; `anchor_pin` è il terminale coincidente. `source='pins'` usa coordinate locali di Pin.x/y esplicitamente dichiarate THT; `source='footprint'` usa pad THT KiCad importati, biunivoci con i pin. Non vengono accettati SMD diretti, pad duplicati, pad meccanici o pad non mappati. Per SMD su adattatore, descrivere il modulo adattatore completo con ingombri e pin passanti verificati; nessun remapping automatico SMD→THT. Coordinate locali centrate sul corpo; footprint importato centrato sull'ingombro, con avvisi da verificare. `rotation` locale relativa alla basetta; `side='bottom'` specchia X prima della rotazione (solo basette saldabili). `tolerance` default 0,15 mm, max 0,5 mm; un solo foro candidato entro tolleranza. `lead_diameter` opzionale, verifica nominale rispetto a hole_diameter, non verifica l'inseribilità fisica; `standoff` distacco del corpo dalla superficie. Nessuna piegatura automatica dei terminali.

```python
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototyping import PrototypeService
recipe = PrototypeRecipe(
    boards=[dict(id='BB1',kind='breadboard',rows=10,columns=10,split=5,
                 x_positions=[0,2.54,5.08,7.62,10.16,17.78,20.32,22.86,25.4,27.94],
                 thickness=8,hole_diameter=1)],
    mounts=[dict(instance_id='U1',anchor=dict(board='BB1',row=2,column=4),
                 anchor_pin='1',source='pins',rotation=0,lead_diameter=.6)],
    wires=[])
report = PrototypeService().check(project,recipe) # project deve contenere U1
print(report['geometry'],report['nets'])
```
HTTP invariato: POST /api/schematic/prototype/check, con {project,recipe}; aggiunto campo geometry. `complete` rimane continuità nominale; `geometry.valid` segnala solo assenza di errori geometrici rilevati. Verificare entrambi, warnings, unmodeled_instances, ERC, dati e hardware reale. Ingombri AABB di corpi e basette, non BRep; collisioni corpo/corpo, corpo/basetta, basetta/basetta. Posizioni dei pin derivate atomicamente per mount valido; netlist e ricetta non modificate. I fili mantengono lunghezze rettilinee minime tra superfici superiori, non un percorso reale o una lunghezza di taglio (soprattutto sul lato inferiore).

## Interfaccia
Pannello schema: modulo per istanza, pin di ancoraggio, basetta, riga, colonna, rotazione, lato, sorgente; aggiorna ricetta JSON locale. Coordinate speciali, diametri, margini e standoff editabili in JSON. Anteprima SVG basata su geometry con vista componente e inferiore specchiata, mostra terminali assegnati, non piste/saldature. Sorgenti aggiornati, build/browser non verificati. Non drag-and-drop.

## PCB e DRC
Project.layout.min_annular_ring (default 0,10 mm; 0,05–1 mm) e min_drill_clearance (default 0,20 mm; 0,10–3 mm). Usati da BoardRules per pad/via e distanza tra forature. Default storici conservati. DRC rame e bordo esistenti invariati; PCB 1/2 strati, nessuna nuova capacità multistrato >2. Le regole più restrittive possono bloccare export; non ottimizzano automaticamente il routing. Non sono regole di un produttore certificato.

## Demo
examples/physical-prototype-demo/example.py: 3 basette diverse, 3 componenti sintetici, 8 pin, 4 jumper e 4 reti connesse; zero errori di continuità e geometria. JSON e PNG derivati dal report; render.py opzionale (matplotlib). Il modello stripboard illustrato mostra strisce native; nessuna vista di saldatura costruttiva completa. Le terminazioni ibride jumper/millefori richiedono hardware appropriato. Nessuna prova fisica, elettrica, STL/STEP o validazione produttiva.
