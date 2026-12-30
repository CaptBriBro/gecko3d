# Forma Maker Studio v2.19.0-dev.11 — pareti curve e ingressi multipli

## Utilizzo nel wizard
Selezionare `modular_nest`, quindi Schema camere → Pareti curve e ingressi multipli. Aggiungere una parete dritta o curva; ogni parete ha geometria propria, spessore e una lista di ingressi. Ogni ingresso ha posizione del centro, larghezza e altezza. I pulsanti aggiungono/rimuovono pareti e ingressi; l'anteprima SVG mostra le interruzioni in pianta e i centri dei fissaggi (non è una sezione B-rep e non mostra gli attacchi esterni). La verifica geometrica è esclusivamente nel backend, attraverso l'anteprima CAD normale. Il componente Svelte è sperimentale: compilazione e browser non verificati.

## Convenzioni e quote
- Origine XY al centro del corpo; Z=0 sul fondo esterno. Quote in mm, angoli in gradi, antiorari positivi. Il raggio è quello della linea mediana della parete; spessore simmetrico rispetto ad essa.
- `chamber_mode='paths'`, `path_walls` (0–24 elementi). Ogni elemento è una `line` con `start`, `end` oppure una `arc` con `center`, `radius`, `start_angle`, `sweep`. Raggio 2–250 mm e arco orientato da 1° a 270° in valore assoluto; la geometria deve entrare nella scatola. `thickness`: 1–8 mm.
- Ogni parete contiene `entrances`, da 0 a 8 elementi; nessun ingresso significa parete piena. `position` è la distanza lungo la linea mediana dall'inizio della parete (per archi, s = R × angolo in radianti). `width` è la larghezza lungo la linea mediana, 3–40 mm; nelle curve le larghezze sui due bordi differiscono. `height`: 2–30 mm e inferiore all'altezza utile sotto il bordo coperchio. Soglia al livello superiore del fondo, senza asportarlo. Restano almeno 1 mm alle estremità e fra ingressi. Le quote non valide vengono rifiutate. Il limite complessivo della timeline è 80 lavorazioni, quindi non tutti i massimi sono utilizzabili contemporaneamente.
- In modalità `paths` non si combinano le liste `free_walls`, `grid_edges`, `grid_*_splits`, `chamber_widths`, `chamber_splits`, `chamber_passages` delle altre modalità. Nessuna conversione automatica; i progetti precedenti mantengono le proprie ricette. Il numero di camere in questa modalità deriva dalle paratie effettivamente collegate, non dal campo `chambers` e non viene contato automaticamente. Le modalità serie/griglia mantengono il conteggio esistente.
- Invariati: `corner_radius`/`inner_corner_radius` per ogni box; colonnine o bordi viti, `lid_holes` e fori passanti, porticine e attacchi su quattro lati, accoppiamento esplicito X/Y. Il kernel verifica le intersezioni del taglio con il guscio, altre paratie, guide e colonnine. Il controllo finale conserva i passaggi liberi. Gli archi sono esatti B-rep, non approssimati da segmenti; lo STL e la vista SVG sono approssimazioni di rappresentazione.

## Python / API / LLM
Il comando esistente `modular_nest` con lo schema `NestSettings` viene usato da tutti i percorsi; non è necessario un nuovo endpoint. Esempio autonomo:

```python
cad.modular_nest(
    width=120, length=90, height=26, corner_radius=6,
    left_enabled=False, right_enabled=False,
    screw_style='boss', screw_count=0,
    chamber_mode='paths',
    path_walls=[
        dict(kind='arc', center=(0, 0), radius=22,
             start_angle=-90, sweep=180, thickness=3,
             entrances=[dict(position=15, width=7, height=5),
                        dict(position=45, width=8, height=6)]),
        dict(kind='line', start=(-40,-20), end=(-40,20),
             thickness=2, entrances=[dict(position=10,width=5,height=4)])
    ]
)
```

Per riuso OOP usare `cad.define_assembly_generator('ModuloCurvo','modular_nest', **settings)` con gli stessi parametri (senza `kind`), poi `a=ModuloCurvo(name='A')`. `a.update(corner_radius=10)` rigenera il singolo modulo conservando gli ID, se le quote restano valide. Le liste `path_walls` sono proprietà della ricetta della classe, non quote scalari modificabili per istanza via `update()`: definire ricette/classi differenti o usare il comando autonomo per geometrie interne differenti. Il wizard consente il controllo numerico dei singoli elementi durante la costruzione della ricetta.

## Esempio reale
`examples/curved-nest-demo/generate.py` genera un modulo da 174 × 87 × 26 mm, pareti 4,5 mm, raggio esterno 8 mm, due paratie curve semicircolari e una rettilinea con due aperture ciascuna, 8 colonnine forate, 3 attacchi esterni. Corpo, coperchio e tre porticine in STL e STEP; JSON completo e volumi in `results.json`. `render.py` crea due viste dai mesh STL e una sezione a Z=5 mm. Le immagini non sono uno screenshot del wizard.

## Limiti
Le curve sono solo archi circolari (non spline), le pareti sono a tutta altezza, gli ingressi partono dal fondo e sono settori radiali per gli archi. Il generatore non analizza automaticamente il numero di regioni chiuse, l'accessibilità globale o il percorso degli animali. Non sono ancora supportati profondità individuale delle camere, più attacchi per lato, porte attraverso fondo/coperchio, aggiornamento persistente di una rete, idratazione/ventilazione o guarnizioni anti-fuga. Nessuna validazione fisica o idoneità ad animali vivi. La build SvelteKit, SQLModel reale, API HTTP end-to-end, isolamento Python e regressione integrale rimangono aperti.
