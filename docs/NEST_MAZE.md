# Labirinto parametrico — v2.19.0-dev.8

## Uso
Nel wizard **Formicaio modulare** scegli il numero di camere (1–8, subordinato agli ingombri reali), lo spessore delle paratie, e lo schema «Labirinto a passaggi alternati». Imposta la larghezza e altezza dei passaggi e lo sfalsamento Y: il segno determina il lato iniziale. Il segno si alterna a ogni paratia. Il pannello permette anche di impostare direttamente le larghezze nominali delle singole camere in millimetri, oppure di conservare la distribuzione automatica o le frazioni preesistenti. Calcola anteprima, controlla il B-rep e applica. GUI sperimentale, build/browser non verificati.

| Chiave | Significato |
|---|---|
| `chambers` | Numero camere da 1 a 8 |
| `chamber_mode` | `straight` (default legacy) oppure `maze` |
| `maze_offset` | Centro Y del primo passaggio, in mm con segno; gli altri alternano il segno |
| `chamber_widths` | Lista facoltativa di larghezze nominali nette X (mm), esattamente una per camera |
| `chamber_splits` | Alternativa: posizioni frazionarie delle paratie, come nella dev.7 |
| `chamber_wall` | Spessore paratie |
| `passage_width`, `passage_height` | Luce dei passaggi automatici |
| `chamber_passages` | Lista facoltativa di terne [Y, larghezza, altezza] per ciascuna paratia, prevale sugli offset automatici |

Le larghezze nette nominali devono sommare a `width - 2*wall - (chambers-1)*chamber_wall`; almeno 3 mm per camera. Non rappresentano la superficie utile effettiva: guide, collari e bordi del coperchio possono occuparne una parte. Non combinare `chamber_widths` e `chamber_splits`. Le liste rimangono nella ricetta della definizione, non sono quote scalari modificabili con `update()`. In modalità manuale, modificare numero camere o larghezza corpo richiede ridefinire la lista/ricetta. Nel wizard il pulsante di ridistribuzione ricalcola le quote; per modifiche scalari libere in OOP usare la distribuzione automatica. `chamber_mode='maze'` con passaggi individuali richiede comunque che i passaggi consecutivi siano disgiunti in Y con almeno 1 mm tra bordi. Non è un generatore generale di labirinti a grafo: le camere sono disposte in serie e i passaggi si trovano presso il fondo. Larghezze e altezze delle aperture sono indipendenti; le camere condividono la profondità e l'altezza del corpo. L'apertura laterale esterna è una quota distinta.

```python
cad.modular_nest(width=102, length=64, height=26, wall=4, chambers=5,
    chamber_mode='maze', maze_offset=14, chamber_wall=2,
    chamber_widths=[17,15,20,16,18], passage_width=8, passage_height=6,
    opening_width=11, left_offset=3, right_offset=3, screw_count=4,
    right_open=True)
# Per una classe ridimensionabile, omettere la lista di larghezze esatte:
Maze = cad.define_assembly_generator('Maze','modular_nest', width=102,
    length=64, wall=4, chambers=5, chamber_mode='maze',maze_offset=14)
a = Maze(name='A')
a.update(chambers=4, maze_offset=-12)
```

Il backend verifica le aperture su solidi B-rep, rifiuta sovrapposizioni delle aperture consecutive, paratie in conflitto con le guide, quote incompatibili e fori non validi. L'innesto resta quello maschio/femmina opposto in X; l'accoppiamento di due ricette rimane esplicito, campionato su cinque pose, con gli stessi requisiti di compatibilità della dev.7. Nessun riallineamento persistente, rete a T/L, profili organici, idratazione, ventilazione o certificazione anti-fuga. Non usare per animali vivi prima di verifiche fisiche, ventilazione, umidità, materiali e dimensionamento specifici.

## Esempio verificato
`examples/nest-maze-demo/generate.py` genera due moduli, un progetto JSON, risultati e 8 STL + 8 STEP; l'offset di accoppiamento è (111.25, 5, 0) mm. Modulo A: cinque camere da 17, 15, 20, 16, 18 mm, passaggi 8 × 6 mm con centri Y +14, −14, +14, −14; otto fori. Modulo B: 120 × 70 × 26 mm, quattro camere automatiche, passaggi 10 × 6 mm, sfalsamento −15 mm. `render.py` (dipendenze opzionali matplotlib/trimesh/numba) genera immagini dagli STL, inclusa una sezione a Z=5 mm con percorso indicativo sovrapposto. Non rappresenta una simulazione del movimento degli animali.
