# Chiusure incassate e rete di moduli — v2.19.0-dev.13

## Tre configurazioni per il formicaio
- `lid_mode='surface'`: coperchio pieno tradizionale in appoggio (default legacy).
- `lid_mode='recess'`: coperchio pieno inserito dall'alto in uno scasso con battuta.
- `lid_mode='frame'`: lastra intermedia separata e cornice superiore aperta, entrambe alloggiate in due sedi concentriche. La cornice si sovrappone al bordo della lastra e presenta i fori per le viti.

Per le scatole generiche: `box_closure(style='recess_adjustable')` e `style='panel_frame'`. Il precedente `style='recess'` conserva la geometria legacy. La scelta si applica alla singola ricetta o istanza OOP; non modifica gli altri box. La chiusura a pannello non è ancora integrata nelle ricette automatiche dei contenitori ECAD.

### Quote in millimetri
| Nome | Significato | Default |
|---|---|---:|
| `lid` | spessore coperchio pieno o cornice | 2,5 (nest); 2,4 (box) |
| `lid_recess_depth` | profondità da sommità box al piano di appoggio cornice; -1 = spessore `lid`, a filo | -1 |
| `lid_rim` | bordo esterno residuo dello scasso superiore | 1,2 |
| `lid_fit_clearance` | gioco laterale per lato fra coperchio e scasso | 0,25 |
| `lid_support_thickness` | spessore del materiale sotto la battuta inferiore | 4 |
| `panel_thickness` | spessore lastra intermedia | 2 |
| `panel_fit_clearance` | gioco laterale per lato della lastra; -1 = come coperchio | -1 |
| `panel_inset` | rientro della lastra rispetto al contorno esterno del corpo | 10 |
| `panel_gap` | gioco verticale fra lastra e cornice | 0 |
| `panel_support_overlap` | sovrapposizione minima della battuta inferiore | 1,5 |
| `frame_width` | larghezza uniforme della cornice misurata dal suo bordo esterno | 14 |

Le quote sono indipendenti per istanza, salvo vincoli di fattibilità. Larghezza/profondità del corpo, raggi e pareti restano i parametri esistenti. La cornice e la lastra sono concentriche, con offset simmetrici. I raggi seguono il profilo esterno per offset. Non viene modellata una guida laterale a scorrimento: si inserisce la lastra verticalmente, quindi la cornice. Il piano della lastra è `H - recess_depth - panel_gap - panel_thickness`; il piano inferiore della cornice è `H - recess_depth`. Larghezza esterna cornice = `width - 2*(lid_rim+lid_fit_clearance)`. Larghezza finestra = larghezza cornice - `2*frame_width`; larghezza lastra = `width - 2*panel_inset`. Stesse formule per profondità. La finestra deve essere più piccola della lastra. Spessori, raggi, viti e guide vengono validati in backend; combinazioni non fattibili sono rifiutate.

### Fissaggi
Per il formicaio si conservano `screw_style`, `screw_count`, `screw_boss_diameter`, `screw_diameter`, `pilot_diameter`, `screw_pilot_depth`, `screw_edge` e `lid_holes`. Nei nuovi scassi il pilota viene ricalcolato dalla battuta effettiva; in modalità rail la profondità è limitata anche dal materiale della nuova battuta. Il kernel verifica il materiale disponibile sotto il pilota e le interferenze con la lastra e la finestra. Per la scatola generica `panel_frame`: `frame_screw_count` (per lato lungo), `frame_screw_diameter`, `frame_pilot_diameter`, `frame_pilot_depth`, `frame_screw_edge`, oppure `frame_holes` (lista XY, max 12; [] = nessun foro, null = automatico). Il coperchio generico `recess_adjustable` è a semplice appoggio, senza nuove viti dedicate. Le liste `frame_holes`/`lid_holes` fanno parte della ricetta, non delle quote scalari modificabili per istanza.

La lastra è un solido separato, non un modello di materiale trasparente: può essere tagliata da PMMA/policarbonato di spessore reale o stampata, secondo processo e requisiti. Le porticine del formicaio conservano fessure passanti nella lastra dove necessario e nella cornice dove ricadono. Verifiche B-rep campionate, non continue. Nessuna prova fisica di ritenzione, deformazione, serraggio, tenuta, ventilazione, idratazione o anti-fuga. Una cornice senza viti non ha ritenzione positiva. Non utilizzare il prototipo con animali senza validazione fisica.

## Python OOP
```python
Box = cad.define_assembly_generator(
    'BoxConLastra', 'box_closure', style='panel_frame',
    width=100, length=80, height=30, wall=4, lid=3,
    corner_radius=8, lid_recess_depth=-1, lid_rim=1.2,
    lid_fit_clearance=.25, panel_thickness=2,
    panel_fit_clearance=.4, panel_inset=10, frame_width=14,
    panel_gap=0, panel_support_overlap=1.5,
    frame_screw_count=2, layout='assembly')
a = Box(name='A')
b = Box(name='B', location=(150,0,0), panel_thickness=3)
b.update(panel_thickness=4, lid_recess_depth=4)
```

```python
Nest = cad.define_assembly_generator(
    'ModuloConLastra', 'modular_nest', width=174, length=87,
    height=26, wall=4.5, corner_radius=8, screw_style='boss',
    screw_count=4, lid_mode='frame', panel_inset=12,
    frame_width=15, panel_thickness=2, layout='assembly')
```

Per istanze già esistenti `update(lid_mode='frame', ...)` può aggiungere una nuova parte con ruolo `panel`; la migrazione tra revisioni resta conservativa. Le modalità legacy rimangono disponibili. Non cambiare direttamente solidi gestiti da classi. Vedere `examples/lid-stack-demo/generate.py`.

## Rete persistente (primo incremento)
```python
Nest = cad.define_assembly_generator('Modulo', 'modular_nest',
    width=100, length=64, chambers=1, layout='assembly',
    top_enabled=True, bottom_enabled=True, screw_count=0,
    lock_screw=False)
a = Nest(name='A')
b = Nest(name='B', location=(300,0,0))
c = Nest(name='C', location=(600,0,0))
b.mate_nest(a, axis='x')
c.mate_nest(b, axis='x')
a.update(width=110)  # B e C traslano di 5 mm
b.release_mate()     # rimuove il vincolo con A; B mantiene la posizione
```
`assembly_nest_mate` è il comando strutturato condiviso, con `instance`, `parent`, `axis` (`x` o `y`), disponibile anche nel pannello agganci. `assembly_anchor_release` rimuove il vincolo. I vincoli persistono in JSON; posizione e compatibilità nominali sono validate al caricamento. Quando cambia una ricetta o quota si rigenerano i moduli interessati, si verificano gli innesti a cinque posizioni campionate e si controllano le interferenze nominali tra tutti i moduli collegati. Le parti conservano i propri ID per ruolo. Modifiche incompatibili sono rifiutate prima di restituire il nuovo Project. Max 12 moduli collegati nel progetto, un genitore per figlio, un'uscita per asse per genitore. Solo traslazioni su porte complementari +X/-X o +Y/-Y, niente anelli chiusi, rotazioni o giunti cinematici. Nessun controllo continuo dei rami durante il montaggio, né verifica di collisione con solidi esterni alla rete. Rollback in memoria, non transazione database.

## Verifiche
Vedere `VERIFICATION_v2.19-dev.13.md` e log associati. Il wizard e il pannello agganci sono nei sorgenti, ma non sono stati verificati con una build SvelteKit o nel browser. Prove reali OpenCascade; shim SQLModel soltanto nell'ambiente dei test isolati.
