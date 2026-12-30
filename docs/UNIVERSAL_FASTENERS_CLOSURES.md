# Universal Fasteners & Closures — dev.23

Quote in millimetri. Nuovi generatori autonomi, API `mechanical`, Python e classi assembly; wizard sperimentale. Geometria nominale, non certificazione di tenuta o resistenza.

## Flangia e guarnizione

```python
Seal = cad.define_assembly_generator('Flangia', 'gasket_flange', width=70, length=50,
    thickness=5, corner_radius=8, rim=10, groove_width=3, groove_depth=1.5,
    gasket_height=2, clearance=.15)
a = Seal(name='Flangia A')
a.update(width=80)
```
Due parti: flangia aperta e guarnizione rettangolare raccordata, di sezione rettangolare. La gola è centrata nel bordo; i contorni sono offset interni esatti. Il gioco è per lato della gola, la larghezza della guarnizione è `groove_width-2*clearance`. La sporgenza nominale è `gasket_height-groove_depth`. Il fondo e i due appoggi della gola devono conservare almeno 0,8 mm. Nessuna simulazione di compressione o verifica delle proprietà di un elastomero. La guarnizione non è automaticamente integrata nei box esistenti.

## Tappo circolare

```python
cad.port_plug(diameter=14, insert_depth=4, clearance=.25, flange_margin=3,
    flange_thickness=3, grip_width=8, grip_height=4)
```
`diameter` è il diametro della sede; gambo Ø13,5 mm nell'esempio, flangia Ø20 mm. La presa è opzionale (`grip_height=0`). Origine al fondo dell'innesto, asse +Z. Nessun autobloccaggio, filetto o tenuta: non utilizzare come chiusura anti-fuga non validata.

## Cornice di ritenzione

```python
cad.retaining_frame(width=50, length=30, thickness=3, opening_width=32,
    opening_length=12, mount_diameter=3.2, mount_inset=4.5)
```
Quattro fori agli angoli, distanza dai bordi uguale sui due assi. Diametro 0 per disabilitarli. Quote predefinite compatibili con griglia `vent_grille()` dev.21: appoggiare a Z=4 sopra la griglia. Rete e viti reali non incluse; verificare spessore rete e forza di serraggio. Può essere adattata per un pannello piano; nessun blocco automatico dello sportello o della provetta.

## Svasatura conica

```python
p = cad.box(70, 30, 8)
cad.fastener(p, style='countersink', x=22, diameter=6, bore=3, depth=1.5, clearance=0)
# Su faccia piana autonoma, alternativa (non ripetere sul foro già lavorato):
# cad.face_fastener(p, point=(0,0,4), normal=(0,0,1), style='countersink',
#                   diameter=6, bore=3, depth=1.5, clearance=0)
```
Loft rigato fra due cerchi, foro passante coordinato. Angolo incluso = `2*atan((diameter+2*clearance-bore)/(2*(depth+clearance)))` in radianti; scegliere quote in base alla ferramenta misurata. Con 6/3/1,5 e gioco zero si ottiene 90°. Verificare appoggio, profondità e materiale intorno al foro. Le sedi `nut_trap` e `heat_insert` sono preesistenti e conservate: non sono filettature reali. Comandi per corpi autonomi con controlli di materiale; l'integrazione nella generazione automatica dei case ECAD è residua.

## Riproduzione

Dalla radice con dipendenze backend installate:
`PYTHONPATH=backend pytest -q backend/tests/test_fastener_kits.py`
`PYTHONPATH=backend pytest -q backend/tests/test_access.py -k fastener`
`PYTHONPATH=backend python examples/universal-fasteners-demo/generate.py`
`python examples/universal-fasteners-demo/render.py`
