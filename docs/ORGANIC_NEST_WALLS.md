# v2.19.0-dev.12 — Pareti organiche Bézier

In `modular_nest`, modalità `paths`, oltre a `line` e `arc` è disponibile `kind='spline'`, una Bézier cubica aperta definita da quattro punti XY in mm. P0 e P3 sono gli estremi; P1 e P2 controllano le tangenti e la forma. Non sono necessariamente punti attraversati dalla curva. Ogni parete ha spessore 1–8 mm e da zero a otto ingressi indipendenti.

```python
cad.modular_nest(width=174, length=87, height=26, wall=4.5,
    corner_radius=8, screw_style='boss', screw_count=4,
    chamber_mode='paths', path_walls=[
        dict(kind='spline', points=[(-42,-40),(-62,-15),(-20,15),(-42,40)],
             thickness=3, entrances=[dict(position=21,width=9,height=7),
                                     dict(position=62,width=8,height=6)])])
```

Il centro e la larghezza dell'ingresso sono distanze in mm lungo la polilinea campionata della linea mediana, non lungo l'asse X. Il taglio parte dal pavimento, non sotto di esso. Altezza e distanza minima di 1 mm tra aperture/estremi restano come nella dev.11. Il backend usa un campionamento adattivo: criterio di piattezza e differenza poligonale-corda <=0,04 mm per sottocurva, corda <=4 mm, massimo 128 segmenti per parete. Non è una garanzia certificata di errore sugli offset o sulle dimensioni stampate. Le due facce della parete sono costruite con offset delle normali campionate, e tutte le aperture interpolano i medesimi vertici. Sono veri solidi B-rep poligonali, NON superfici spline esatte; gli archi circolari legacy restano esatti. Il kernel rifiuta profili non semplici, cuspidi/raggi insufficienti rilevati nel campionamento, limiti geometrici e interferenze secondo i guardrail `nest_paths`.

Nel wizard scegliere Pareti curve e ingressi multipli, poi + Parete organica Bézier; modificare P0–P3, spessore e singoli ingressi. La vista usa la medesima suddivisione della linea mediana, non un solver o un controllo delle interferenze. Build/browser non verificati. Le ricette OOP continuano a mantenere `path_walls` come lista della definizione, non come parametro scalare per istanza. Per ricette interne diverse definire classi diverse; i raggi del box restano indipendenti. Nessuna modifica alle ricette linea/arco/griglia. Limite generale: 24 pareti, 80 feature per corpo; i massimi non sono combinabili liberamente.

Esempio completo: `examples/organic-nest-demo/generate.py`. Non ancora supportati spline esatte B-rep, catene Bézier con continuità imposta, editor a trascinamento, conteggio/accessibilità automatica delle camere, profondità indipendenti, porte in Z, rete persistente o prove fisiche/anti-fuga. Vedere `SAL_v2.19-dev.12.md` e `VERIFICATION_v2.19-dev.12.md`.
