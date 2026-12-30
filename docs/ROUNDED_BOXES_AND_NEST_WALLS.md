# v2.19-dev.10 — Angoli arrotondati, fissaggi e pareti indipendenti

Tutte le quote sono in millimetri. Ogni ricetta conserva i propri raggi: non è una preferenza globale. Le geometrie usano quattro archi circolari B-rep esatti, non approssimazioni STL. I raccordi sono in pianta XY (spigoli verticali), non raccordi tridimensionali di tutti gli spigoli.

## Angoli di ciascuna scatola

- `corner_radius`: raggio esterno, 0 = angoli retti.
- `inner_corner_radius`: raggio della cavità; -1 = `max(0, corner_radius - wall)`; altrimenti specificare un raggio non negativo. Il raggio interno non può essere inferiore al raggio automatico perché ridurrebbe lo spessore agli angoli. Un raggio maggiore riduce la cavità.
- I valori ammissibili dipendono da dimensioni, spessore, attacchi, guide e fissaggi. Il backend rifiuta combinazioni incompatibili. Il coperchio segue il contorno, tenendo conto del tipo di chiusura.
- Disponibile per `modular_nest`, `box_closure` (flangia, incasso, snap, cerniera, scorrevole), case elettronico piano e spaziale. Nei case automatici si aggiunge una riserva laterale pari al raggio interno per non sottrarre spazio all'ingombro elettronico rettangolare. Le nuove coppie `box_portal` hanno `corner_radius_a`, `corner_radius_b`, `inner_corner_radius_a`, `inner_corner_radius_b`. Gli accoppiamenti di corpi esistenti non cambiano la ricetta originale: i raggi si modificano a monte. Per un corpo CAD arbitrario usare il motore parametrico e le lavorazioni fillet esistenti.

```python
Box = cad.define_assembly_generator('Scatola', 'box_closure',
    style='flange', width=80, length=55, height=24,
    corner_radius=0, inner_corner_radius=-1, layout='assembly')
a = Box(name='Squadrata')
b = Box(name='Arrotondata', location=(140,0,0), corner_radius=8)
b.update(corner_radius=10)
# a non cambia; b conserva gli ID delle parti se la rigenerazione riesce.
```

## Fissaggi del formicaio

- `screw_style='rail'` conserva i bordi interni longitudinali della ricetta precedente; `screw_style='boss'` costruisce colonnine cilindriche integrali dal fondo alla sommità.
- `screw_count`: quantità per ciascun lato lungo nella distribuzione automatica; `screw_edge`: distanza del primo/ultimo centro dal bordo X. `lid_holes=[(x,y),...]` sostituisce la distribuzione, massimo 12 centri XY locali (lista vuota = nessun foro).
- `screw_diameter`: diametro passante del coperchio; `pilot_diameter`: diametro pilota sul corpo; `screw_boss_diameter`: diametro esterno delle colonnine; `screw_pilot_depth`: profondità del pilota nella colonnina. Per i bordi si usa `rim_width` e `rim_thickness`.
- Nel wizard, pianta dedicata con colonnine/bordi in oro e fori bianchi; editor numerico XY per ogni vite, aggiunta/rimozione e distribuzione automatica. Pianta schematica, non simulazione fisica. Il backend controlla distanza e ingombro, conflitti tra colonnine, attacchi e passaggi. I fori sono pilota e passanti coassiali; non sono filettature modellate, né ferramenta inclusa.

## Ingresso indipendente per parete

Nella griglia XY ogni `grid_edges` rimane `[asse, colonna, fila, offset_dal_centro, larghezza, altezza]`. Larghezza -1 rimuove il segmento, 0 lo chiude. Nel wizard la distanza del **centro** del passaggio è misurata dall'inizio della singola parete (per parete X dal basso, per parete Y da sinistra); la conversione in offset del centro preserva la ricetta storica. Larghezza e altezza sono indipendenti. Per i layout straight/maze il wizard usa lo stesso concetto con `chamber_passages`, che conserva `[Y, larghezza, altezza]`.

## Pareti libere

`chamber_mode='free'`, `free_walls` è una lista di massimo 24 segmenti rettilinei anche diagonali, ciascuno `[x1,y1,x2,y2,spessore,centro_ingresso_da_inizio,larghezza_ingresso,altezza_ingresso]`. Coordinate XY locali con origine al centro del corpo; il centro è una distanza in mm misurata lungo il segmento orientato da (x1,y1) a (x2,y2). Larghezza 0 = parete piena. Le pareti sono alte fino alla sommità del box; i passaggi partono dal fondo interno. Collegare i segmenti alla parete esterna o ad altre pareti per ottenere camere effettivamente delimitate. Non si verifica automaticamente la connettività di tutte le camere. Un ingresso per segmento; per più aperture occorre dividere la parete. Non combinare con liste griglia o layout in serie.

```python
cad.modular_nest(width=120, length=90, height=26, wall=3,
    corner_radius=8, screw_style='boss', screw_count=2,
    chamber_mode='free', left_enabled=False, right_enabled=False,
    free_walls=[(-57,-30,57,30,2,27,8,6),
                (0,0,0,42,2,23,9,6),
                (0,-42,0,0,2,17,7,6)])
```

Per le classi OOP le liste di pareti/fori sono dati della definizione, come già in dev.9; non sono parametri scalari modificabili con `update()`. Si possono configurare attraverso la ricetta o una nuova definizione. Tutti i raggi e le quote scalari sono indipendenti per istanza. Non ancora pareti curve organiche, editor drag-and-drop, rete di accoppiamenti persistenti, più porte su uno stesso lato o aperture Z su fondo/coperchio.

## Esempio verificato

`examples/rounded-nest-demo/generate.py` genera il progetto con cinque configurazioni: due moduli della stessa classe da 174 × 87 × 26 mm, 6 celle e 3 attacchi, raggi R8/R12; un modulo con pareti diagonali e verticali; due scatole flangiate della stessa classe R0/R10. 16 STL e 16 STEP con reimportazione valida; massimo scostamento assoluto di volume circa 6.53e-8 mm³. `render.py` crea le quattro immagini dalle mesh STL reali. Usare l'ambiente del backend; il rendering richiede matplotlib, trimesh e numba facoltativi.

## Verifiche e limiti

110 test mirati superati in due sessioni finali (97 + 13, senza sovrapposizioni); test di geometria, rollback, compatibilità, raccordi, innesti, classi OOP e case. TypeScript mirato di modelli e client API superato. `npm run check` non riuscito: `svelte-kit` assente, componenti GUI non certificati. CadQuery/OpenCascade reali; shim SQLModel=Pydantic esclusivamente nell'ambiente isolato di test. Non certificati persistenza reale, regressione integrale, browser, stampa, resistenza, ventilazione, idratazione, tenuta o sicurezza anti-fuga. Non usare il prototipo per animali vivi prima di prove fisiche adeguate. La console Python non è isolata.
