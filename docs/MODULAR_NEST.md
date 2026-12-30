# Formicaio modulare — Modular Nest Engine

Versione originale v2.19.0-dev.7 · tutte le lunghezze in mm, asse X lungo la catena, Z verticale. Prototipo geometrico, non certificato per animali vivi.

## Uso
Nel wizard meccanico scegliere **Formicaio modulare**, configurare i parametri, calcolare l'anteprima e applicarla. Le tre liste avanzate si inseriscono come JSON. Il wizard Svelte non è ancora verificato nel browser.

```python
cad.modular_nest(width=100, length=64, height=26, chambers=3,
                 opening_width=12, opening_height=8,
                 right_offset=3, right_open=True, layout='assembly')
```

Per riutilizzare una definizione parametrica e accoppiare due moduli:

```python
A = dict(width=100, right_offset=3, right_open=True)
B = dict(width=120, left_offset=-2, left_open=True, chambers=2)
Nest = cad.define_assembly_generator('Formicaio', 'modular_nest', layout='assembly')
offset = cad.nest_mating_offset(A, B)
a = Nest(name='A', **A)
b = Nest(name='B', location=offset, **B)
# Per una modifica che cambia l'innesto, ricalcolare l'offset e riallineare esplicitamente.
```

`nest_mating_offset` verifica due ricette su un piano comune e restituisce una traslazione, non un vincolo di assemblaggio permanente. Verifica le parti in cinque pose di inserimento; non è una prova continua o fisica. Per creare una serie, ripetere il calcolo fra coppie e sommare gli offset; verificare anche gli ingombri dell'intera serie. L'innesto maschio è sul lato +X e femmina sul lato -X; le luci, il collare, il gioco e la profondità di innesto devono coincidere. Le quote inferiori dei due passaggi devono coincidere. Gli offset Y possono differire: il servizio li compensa. I moduli possono avere dimensioni e camere diverse.

## Parametri
| Gruppo | Chiavi | Significato |
|---|---|---|
| Corpo | width, length, height, wall, floor | Dimensioni esterne del corpo senza sporgenza maschio; pareti e fondo |
| Coperchio | lid, rim_width, rim_thickness | Spessore piastra e bordi interni di appoggio sui lati lunghi |
| Viti coperchio | screw_count, screw_diameter, pilot_diameter, screw_edge, lid_holes | Numero per lato lungo (0–6), fori passanti, piloti e distanza dalle estremità X; lista XY opzionale (max 12) |
| Innesti | opening_width, opening_height, overlap_depth, collar, clearance | Luce comune dei due attacchi, profondità, spessore e gioco per lato |
| Posizione | left_offset, right_offset, left_bottom, right_bottom | Centro Y e quota Z inferiore indipendenti |
| Porticine | gate_thickness, gate_overlap, gate_rail, gate_grip, left_open, right_open | Spessore, sovrapposizione, guida, presa e stato di ciascuna porta |
| Arresto | lock_screw, lock_diameter, lock_pilot, lock_depth | Vite opzionale, foro e pilota (filettatura/ferramenta non modellate) |
| Camere | chambers, chamber_splits, chamber_wall | 1–8 camere, posizioni normalizzate delle paratie, spessore |
| Passaggi interni | passage_width, passage_height, passage_offset, chamber_passages | Luce e posizione Y comuni oppure una terna [Y, larghezza, altezza] per paratia |
| Disposizione | layout | assembly, print, exploded |

Esempio di tre camere asimmetriche e due passaggi differenti:

```python
cad.modular_nest(chambers=3, chamber_splits=[.36, .70],
    chamber_passages=[(-5,5,4), (7,10,7)],
    lid_holes=[(-20,-25.5), (10,25.5)], left_open=True)
```

Le frazioni delle paratie si riferiscono alla lunghezza interna in X. I vincoli geometrici possono rifiutare combinazioni di valori che singolarmente rientrano nei limiti del modello. Le liste `chamber_splits`, `chamber_passages`, `lid_holes` sono configurabili nel generatore standalone, nel wizard o nella definizione della classe; nella classe OOP sono impostazioni della ricetta, non quote scalari modificabili con `update`. Le quote scalari sono aggiornabili tramite `update` con rigenerazione dei quattro pezzi e conservazione degli ID nei test.

## Esempio verificato
`examples/modular-nest-demo/generate.py` genera il progetto pair.json, 8 STL e 8 STEP e results.json. Eseguire dal root `PYTHONPATH=backend python examples/modular-nest-demo/generate.py` con le dipendenze installate. Offset fra centri: (110.25, 5, 0). I render in PNG derivano dagli STL esportati; nelle viste esplose/separate alcune parti sono traslate solo per illustrare l'assemblaggio.

## Limiti e prossimi passi
Camere rettilinee, niente forme organiche o altezze individuali; un attacco per ciascuno dei due lati opposti, stessa sezione per entrambi, nessuna rete a T/L, raccordo tondo o porta su altri lati. Un tipo di coperchio avvitato; nessun vetro, guarnizione, svasatura o inserto modellato. Le porticine sono estraibili e la posizione aperta/chiusa è parametrica; non hanno ancora arresti di corsa dedicati. Il gioco, le fessure, la ventilazione, l'idratazione, le fughe delle formiche e la resistenza meccanica non sono verificati. Non usare per animali vivi prima di verifiche fisiche, ventilazione, umidità, materiali e dimensionamento specifici. Nessun display o sensore integrato. La modifica di un modulo non riallinea automaticamente gli altri. Verifiche API HTTP, SQLModel reale, browser e build completa restano aperte.

## Estensione dev.8
Passaggi alternati e larghezze individuali in mm: vedere [NEST_MAZE.md](NEST_MAZE.md). Restano valide le ricette storiche senza i nuovi campi. I limiti di accoppiamento, altezza comune, sicurezza fisica e ventilazione rimangono.
