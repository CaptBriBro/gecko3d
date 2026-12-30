# Scatola parametrica con flangia superiore — v2.19.0-dev.6

Nel wizard **Scatola e chiusure parametriche** scegliere `flange` (Flangia perimetrale con viti), calcolare l'anteprima, controllare e applicare i due pezzi. Il pannello è sperimentale, non verificato nel browser.

## Parametri (mm)
- `width`, `length`, `height`: dimensioni esterne del solo corpo, prima della flangia (25–300, 25–300, 10–200).
- `wall`, `floor`, `lid`: spessori parete, fondo e coperchio.
- `flange_x`, `flange_y`: sporgenza per ciascuno dei due lati opposti (2–40). Ingombro totale `width+2*flange_x`, `length+2*flange_y`.
- `flange_thickness`: 1–20; non oltre altezza meno fondo. La flangia termina alla sommità del corpo.
- `flange_hole_diameter`: diametro reale passante comune a corpo e coperchio, 0.5–15. Non è il diametro nominale della vite.
- `flange_edge_distance`: distanza centro foro dal bordo esterno corrispondente; `flange_corner_distance`: distanza lungo il lato dal vertice esterno al primo e ultimo centro. Per un solo foro il centro è a metà lato.
- `flange_front_count`, `flange_back_count`, `flange_left_count`, `flange_right_count`: interi 0–12 ciascuno, fino a 48 fori totali. Front = -Y, back = +Y, left = -X, right = +X.
- `flange_holes`: opzionale lista di coppie XY in mm nel riferimento locale centrato sul corpo. Se presente sostituisce tutte le posizioni automatiche; `[]` produce zero fori, `null` ripristina la distribuzione automatica. Nel wizard è editabile come JSON, non ancora mediante drag grafico. In una classe generator è un dato della definizione, non un parametro scalare d'istanza. Le quote scalari restano modificabili. Per cambiare la lista utilizzare una nuova definizione/revisione, oppure una ricetta standalone.
- `layout`: `print` (pezzi su XY con spazio sufficiente), `assembly` (coperchio a Z=height), `exploded`.

```python
parts = cad.box_closure(style='flange', width=80, length=55, height=24,
    wall=2.4, floor=2, lid=2.4, flange_x=10, flange_y=10,
    flange_thickness=3, flange_hole_diameter=3.4,
    flange_edge_distance=5, flange_corner_distance=8,
    flange_front_count=3, flange_back_count=3,
    flange_left_count=1, flange_right_count=1, layout='assembly')
# Ricetta standalone: posizioni XY personalizzate
cad.box_closure(style='flange', flange_holes=[(-34,0),(34,0)], layout='print')
# Classe riutilizzabile
Box = cad.define_assembly_generator('FlangedBox', 'box_closure', style='flange', layout='assembly')
a = Box(name='A', width=80, location=(150,0,0))
a.update(width=90, flange_front_count=3)
```

Il kernel costruisce il guscio e salda geometricamente la flangia superiore, riapre la cavità, applica gli stessi fori a flangia e coperchio e verifica la posa nominale. Lascia almeno 0,8 mm di materiale in pianta tra fori, bordo esterno e rettangolo del corpo. È un limite geometrico, non una regola di resistenza. I fori sono passanti per viti e dadi separati, non filettati. Non sono ancora previsti svasatura, sede dado, inserti nella ricetta, raggi angoli, flangia inferiore, tenuta, verifica utensili e resistenza/stampabilità. L'integrazione con generatore automatico da componenti elettronici resta separata. Il coperchio piano non ha labbro. Non usare il parametro `clearance` per aspettarsi una variazione del diametro dei fori in questo stile. Per modifiche stabili delle istanze usare la classe OOP; rigenerazione standalone segue il comportamento legacy del wizard (nuovi ID, protezione limitata delle personalizzazioni). Gli STEP/STL del demo `examples/flanged-box-demo/` sono geometrie reali. Eseguire `PYTHONPATH=backend python examples/flanged-box-demo/generate.py`.
