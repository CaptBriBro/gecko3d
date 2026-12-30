# Integrated Closures — v2.19.0-dev.23.1

Quote in mm. Generatori e lavorazioni condivisi, non esclusivi dei formicai. Tutti i nuovi parametri sono opzionali; il valore zero di `seal_width`, `lid_countersink_diameter` e `retainer_thickness` conserva la geometria precedente.

## Scatole, formicai e chiusure

```python
Box = cad.define_assembly_generator('ScatolaSigillabile', 'box_closure',
    style='flange', layout='assembly', width=100, length=80, height=30,
    wall=6, corner_radius=8,
    seal_width=2, seal_inset=3, seal_depth=1, seal_clearance=.1,
    lid_countersink_diameter=6, lid_countersink_depth=1,
    vertical_ports=[dict(face='upper', x=-10, plugged=True),
                    dict(face='lower', x=10, plugged=True)])
a = Box(name='Scatola A')
a.update(width=110)
```

La gola è un'unica estrusione sottrattiva a profilo misto (contorno esterno e foro interno), senza riempire cavità o lavorazioni precedenti. `seal_inset` è la distanza del **centro** della gola dal contorno XY esterno del corpo, non da quello della flangia sporgente. La quota Z è ricavata dalla battuta del coperchio o dal fondo della lastra nel caso `panel_frame`. Materiale minimo nominale 0,8 mm per lati e fondo della gola; appoggio del coperchio verificato geometricamente. La guarnizione separata è larga `seal_width-2*seal_clearance` e alta `seal_depth`: rappresenta l'ingombro assemblato a filo, non la geometria a riposo di una guarnizione compressa. Sezione rettangolare. Nessuna simulazione di forza, compressione, impermeabilità o durata.

Supportati `box_closure` con stile `flange`, `recess_adjustable`, `panel_frame`, e `modular_nest` con materiale sufficiente. Posa `assembly` richiesta. Esempio cornice: `width=100,length=80,height=30,wall=4,panel_inset=14,frame_width=17,seal_width=2,seal_inset=16`. Modello con più componenti: esportare ciascuno separatamente. Una gola chiusa per battuta. I raggi seguono il contorno XY; controlli conservativi in presenza di fori, scassi e altri accessori.

### Svasature

`lid_countersink_diameter` e `lid_countersink_depth` agiscono solo sui fori vite preesistenti (flangia/cornice o formicaio; ECAD piano con viti). Nessuna duplicazione del foro. Diametro testa > diametro del foro, materiale anulare verificato, fondo residuo ≥0,8 mm. Angolo incluso = `2*atan((diametro_testa-diametro_foro)/(2*profondità))`. Verificare la ferramenta misurata: non è una libreria di norme dimensionali. Non compatibile con ogni configurazione di vite. Dadi e inserti termici autonomi già disponibili nella dev.23.

### Tappi in Z

Ogni `vertical_ports` accetta `plugged` (default false), `plug_clearance` (default .25 per lato) e `plug_flange_margin` (default 2). Il generatore riusa `port_plug` e verifica l'appoggio anulare. Innesto pari allo spessore della sede; flange e presa sporgono esternamente anche sul fondo. Il tappo non è autobloccante e non garantisce tenuta; prevedere spazio/supporti se sotto. Su box, formicai, arena (anche posa esplosa). Un attacco chiuso non può essere utilizzato per `mate_vertical` o `vertical_connection_plan`, anche durante una modifica della ricetta: rollback. Rimuovere il vincolo prima di chiudere la porta. Per esempio, `a.update(vertical_ports=[dict(face='upper',x=-10,plugged=False),dict(face='lower',x=10,plugged=True)])`.

## Ritenzione rete

```python
cad.vent_grille(width=50, length=30, retainer_thickness=3)
```

Griglia e cornice avvitabile generate nella stessa ricetta, fori coordinati, sede rete richiesta. Rete e viti reali non modellate; verificare sovrapposizione, spessore e serraggio. Nessuna ritenzione automatica anti-fuga.

## Case elettronico

```python
# Progetto ECAD con componenti già posizionati
cad.generate_enclosure(lid_style='screws', wall=6, lid=3,
    seal_width=2, seal_inset=3, lid_countersink_diameter=6)
# Case spaziale (package 3D attivo)
cad.generate_spatial_case(wall=6, clearance=4, seal_width=2, seal_inset=3)
```

Case piano: guarnizione per stile `flat` o `screws`, svasature solo `screws`, componenti separati in posa di stampa e `assembly_pose` per la verifica assemblata. Case spaziale: gola e guarnizione, non nuovi fori vite. ID stabili per ruolo anche per la rigenerazione dipendente. Il fingerprint mantiene compatibilità con i default disattivati; numero massimo di solidi gestiti da case dipendente aumentato da 2 a 3. La capienza del dizionario parametri assembly è aumentata da 100 a 128 per le nuove quote di NestSettings; non aumenta i limiti geometrici dei singoli generatori. Niente migrazione DB eseguita.

## Riproduzione

Dalla radice, con dipendenze backend reali:

```
PYTHONPATH=backend pytest -q backend/tests/test_integrated_closures.py
PYTHONPATH=backend pytest -q backend/tests/test_fastener_kits.py backend/tests/test_accessories.py backend/tests/test_enclosure.py
PYTHONPATH=backend python examples/integrated-closures-demo/generate.py
python examples/integrated-closures-demo/render.py
```

Rendering dai file STL, richiede numpy/trimesh/matplotlib/numba. Wizard e pannelli ECAD aggiornati a livello sorgente, build completa non verificata. Residui: clip/molle, ritenzione positiva sportello e provetta, raccordi angolati, più cartucce per lato, integrazione automatica di sedi dadi/inserti nelle ricette, supporti strutturali, tenuta e prove fisiche. Non usare prototipi con animali vivi prima di validare ventilazione, tenuta, materiali e sicurezza anti-fuga.
