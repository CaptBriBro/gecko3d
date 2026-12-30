# Organic 3D Nest — v2.19.0-dev.19

La ricetta `tower_nest` conserva `core_style="shelves"` come default storico. Con `core_style="organic"` il nucleo cilindrico viene scavato mediante rivoluzioni B-rep esatte di profili radiali con archi circolari tangenti. Non si tratta di una mesh scolpita o di spline libere. Le camere possono essere anulari (360°) oppure settori con parete radiale residua. Tutte le misure sono in mm, gli angoli in gradi.

## Parametri

- `levels`: numero di ripiani (2–16); camere interne fra ripiani = levels−1, oltre allo spazio superiore e alla geometria di base. `shelf_thickness`: spessore comune dei ripiani.
- `organic_chambers`: lista opzionale di esattamente levels−1 ricette. Ogni ricetta ha `height` (3–100), `depth` (0–75; 0 = fino al nucleo centrale nominale), `rounding` (0–12, minore di metà altezza e profondità), `start_angle` (−360…360), `sweep` (90…360). Se la lista è vuota il software distribuisce uniformemente le camere nell'altezza utile e usa `chamber_rounding`.
- `passage_twist`: rotazione per ripiano (−360…360, default 180); 0 allinea i fori, 180 li alterna, 60 produce una successione angolare. I fori sono cilindrici verticali, non un tunnel elicoidale continuo. `passage_diameter` e `passage_offset` mantengono il significato precedente.
- `side_ports`: fino a 8 fori radiali circolari nel tubo, con `angle`, `z` misurata dal fondo del tubo e `diameter` (4–25). Il kernel rifiuta l'interferenza con le battute, con altri fori o con il nucleo. Sono aperture nude, non raccordi, sportelli o sedi di tenuta.
- `bottom_port`, `top_port`, `top_plug` e le quote precedenti rimangono disponibili. L'asse del primo foro interno è +X; il foro inferiore deve essere contenuto nella sua luce.

Il nucleo organico mantiene il materiale centrale di diametro almeno `shaft_diameter` e una successione di ripiani. Il totale altezze + ripiani non può eccedere l'altezza utile; se è minore, rimane più spazio sopra il nucleo. I controlli delle aperture sono geometrici locali (sonde cilindriche), non una verifica di percorribilità per una specie animale o di tenuta dell'involucro.

## Esempio Python

```python
Torre = cad.define_assembly_generator(
    "TorreOrganica", "tower_nest", core_style="organic",
    diameter=80, tube_height=120, levels=5, shelf_thickness=3,
    bottom_port=True, top_port=True, top_plug=True,
    organic_chambers=[
        dict(height=17, depth=28, rounding=3, start_angle=-35, sweep=290),
        dict(height=25, depth=29, rounding=2, start_angle=140, sweep=290),
        dict(height=19, depth=30, rounding=3, start_angle=-35, sweep=290),
        dict(height=20, depth=29, rounding=4, start_angle=140, sweep=290),
    ],
    side_ports=[dict(angle=0, z=12, diameter=8), dict(angle=180, z=35, diameter=8)]
)
a = Torre(name="Torre A")
a.update(tube_height=130)
```

Le liste appartengono alla definizione OOP, non sono ancora modificabili per istanza. Per cambiare il numero di livelli di una classe con lista esplicita, occorre aggiornare coerentemente la ricetta; per l'aggiornamento scalare usare camere automatiche. Esempio: `cad.tower_nest(core_style="organic", levels=7, chamber_rounding=3, passage_twist=60, top_plug=False)`.

Il wizard sperimentale espone i nuovi parametri; non è stato validato in browser. Per ricreare i due esempi, dalla root `PYTHONPATH=backend python examples/organic-tower-demo/generate.py` con dipendenze backend installate. Le pose nominali esportate non sono layout ottimizzati per stampa. Non usare il modello con animali vivi prima di verificare ventilazione, materiali, stabilità, supporti, tenuta, arrampicabilità e anti-fuga. Le aperture laterali o superiori prive di chiusura sono intenzionalmente aperte.

## Residui
Camere a forma libera non radiale, rampe e tunnel elicoidali continui, raccordi laterali curvi, chiusure e tenuta, supporti strutturali, liste OOP per istanza, validazione fisica. La prossima macrofase è dev.20 (arena esterna modulare).
