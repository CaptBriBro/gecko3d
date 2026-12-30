# Modular Outworld — v2.19.0-dev.20

Nuovo generatore generale `modular_outworld`: contenitore a pannelli piani indipendenti, utilizzabile come arena esterna, teca o involucro sperimentale. Tutte le quote sono in mm. Non è un prodotto validato per animali vivi.

## Componenti e montaggio

Sette solidi, ruoli stabili: `body` (basamento e quattro montanti integrati), `roof_frame` (cornice avvitabile), `lid` (sportello appoggiato con presa opzionale), `sheet_front`, `sheet_back`, `sheet_left`, `sheet_right` (lastre rettangolari nominali). Le lastre entrano dall'alto nelle quattro guide inferiori; la cornice, rimossa la ferramenta, scende sulle estremità superiori. Quattro fori passanti nella cornice e quattro piloti nei montanti. Inserire le lastre prima della cornice, avvitare e appoggiare lo sportello per ultimo. Per smontare invertire la sequenza. Non è una cerniera né un fermo positivo dello sportello. Materiali, ferramenta e finitura dei pannelli da definire in produzione.

## Parametri

| Parametro | Default | Significato |
|---|---:|---|
| width / length | 120 / 100 | Dimensioni esterne del basamento, esclusi innesti |
| height | 80 | Quota inferiore della cornice rispetto al fondo esterno, non altezza totale |
| base_height / floor | 24 / 3 | Altezza basamento e spessore fondo |
| rim / corner_radius | 10 / 4 | Larghezza bordo e raggio esterno in pianta, raggio massimo metà bordo |
| panel_thickness / clearance | 3 / 0.25 | Spessore lastre laterali e gioco per lato |
| seat_depth | 3 | Profondità guide inferiori e superiori |
| roof_thickness | 9 | Spessore cornice |
| hatch_thickness / hatch_overlap | 2.5 / 2 | Spessore sportello e appoggio nominale per lato |
| hatch_grip | 5 | Presa integrata; 0 elimina la presa |
| screw_diameter / pilot_diameter / pilot_depth | 3.2 / 2.2 / 5 | Quattro fissaggi angolari coordinati |
| layout | assembly | assembly, exploded, print (separazione nominale, non ottimizzazione orientamento) |

Luce interna X = width − 2 rim; Y = length − 2 rim. Lunghezza lastra frontale/posteriore = X − 2 clearance, laterale = Y − 2 clearance. Altezza lastra = height − base_height + 2 seat_depth − 2 clearance. Guida larga panel_thickness + 2 clearance. Sportello = (X + 2 hatch_overlap) × (Y + 2 hatch_overlap). Altezza massima = height + roof_thickness + hatch_grip (senza accessori esterni). Esempio: lastre da 99,5 × 61,5 e 79,5 × 61,5, entrambe spesse 3, sportello 104 × 84 × 2,5. Altezza con presa 94. I giochi non sono una garanzia di tenuta; gli interstizi alle estremità dei pannelli possono consentire fughe.

## Attacchi indipendenti

`side_ports` (max 8) comprende `side` (left/right/top/bottom in XY), `offset` lungo la parete, `z` dal fondo esterno, `diameter`. I fori sono cilindrici nel basamento, non nelle lastre, e devono stare sopra il pavimento e sotto la guida. Il kernel verifica luce passante e rifiuta sovrapposizioni.

`side_rails` (max 8) usa la ricetta `SideRail` e i profili condivisi rettangolare/coda di rondine: `side`, `role` male/female, `style`, `offset`, `width`, `depth`, `flare`, `height`, `z`. Supporto limitato all'inserimento dal basso (`insertion='bottom'`), senza fermi superiori. La cava femmina è aperta dal fondo e termina sotto la sede del pannello; non si genera una chiave esterna con fermo in questa ricetta. `grip_height` e i parametri della testa non modificano le guide dal basso. Le guide rettangolari non trattengono trasversalmente. La funzione generale `cad.side_rail_connection_plan(first, second, axis='x')` accetta ricette complete arena/formicaio/box, verifica profili e posa e restituisce offset e direzione Z di montaggio; campionamento, non certificazione continua. Non crea un passaggio laterale fra moduli.

`vertical_ports` (max 8) accetta `face` upper/lower, `x`, `y`, `diameter`. Il foro superiore è ricavato nello sportello, quello inferiore nel fondo. `cad.vertical_connection_plan()` usa il raccordo `tube_adapter` già esistente. Il raccordo non sostiene il peso dell'arena: prevedere sostegni indipendenti. Nessuna guarnizione o valvola automatica. Eventuali fori inutilizzati devono essere chiusi prima dell'uso reale.

## Python / OOP

```python
Arena = cad.define_assembly_generator('Arena', 'modular_outworld',
    width=120, length=100, height=80, panel_thickness=3,
    side_ports=[dict(side='bottom', offset=0, z=12, diameter=10)],
    side_rails=[dict(side='right', role='male', width=10, depth=4,
                     flare=2, height=12, z=3)],
    vertical_ports=[dict(face='lower', x=0, y=0, diameter=16)])
a = Arena(name='Arena A')
a.update(width=130, panel_thickness=3.5)
```

Oppure `cad.modular_outworld(width=120, length=100, height=80)`. Le liste restano nella ricetta della classe; le quote scalari possono essere aggiornate per istanza. L'API meccanica strutturata usa `kind='modular_outworld'`. Wizard sperimentale con quote, liste delle guide e aperture e scelta layout; build completa e browser non verificati.

## Produzione e sicurezza

Il kit contiene progetti JSON, STL/STEP nominali e viste reali degli STL. Le lastre sono solidi separati e possono essere tagliate da fogli trasparenti anziché stampate: non è generato un file CAM/DXF. Nessuna proprietà ottica viene simulata. I quattro piloti rappresentano geometria, non viti. Verifiche campionate di inserimento, validità dei solidi e assenza di compenetrazione nominale. Restano necessari sportello con fermo, guarnizioni, ventilazione, supporti, tolleranze, prove fisiche, stabilità e anti-fuga. Non impiegare con animali vivi prima di tali verifiche.
