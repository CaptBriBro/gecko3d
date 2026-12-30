# Connettori modulari, idratazione e torre — v2.19-dev.15

Tutte le quote sono in millimetri. Il generatore `modular_nest` conserva le ricette precedenti; i nuovi accessori sono disattivati per default. Il generatore `tower_nest` è una nuova ricetta indipendente, con timeline CAD e classi assembly.

## Guide meccaniche laterali
`side_rails` contiene fino a 8 guide (liste nella ricetta, non quote scalari modificabili per istanza). Ciascuna guida dichiara `side` (left/right/top/bottom in pianta XY), `role` (male/female), `style` (dovetail/rectangular), `offset` (lungo il lato, rispetto al centro), `width`, `depth`, `flare` (per la coda di rondine), `height`, `z` (quota inferiore). Il gioco è `clearance` del modulo. L'inserimento è verticale; la guida femmina ha un supporto con cava a tutta altezza utile. Nella dev.15 il servizio rifiutava tutte le guide sullo stesso lato di un tunnel attivo. Dalla dev.16 consente guide femmina disassate se gli ingombri non interferiscono; le guide maschio restano escluse. Vedere [chiavi removibili](REMOVABLE_NEST_CONNECTORS.md). Non confondere guida meccanica e passaggio biologico.

```python
common = dict(width=100, length=80, height=30, chambers=1,
              left_enabled=False, right_enabled=False, screw_count=0)
a = common | dict(side_rails=[dict(side='right',role='male',style='dovetail')])
b = common | dict(side_rails=[dict(side='left',role='female',style='dovetail')])
offset = cad.nest_mechanical_offset(a,b,axis='x')
A = cad.define_assembly_generator('ModuloA','modular_nest',**a)
B = cad.define_assembly_generator('ModuloB','modular_nest',**b)
A(name='A'); B(name='B',location=offset)
```

La funzione verifica 5 pose campionate; non simula forze, flessione, detent o attrito. Non crea un vincolo persistente. Le connessioni a porticina della dev.13 conservano il loro servizio X/Y separato.

## Impilamento Z
`stack_posts=True` crea quattro supporti esterni collegati al corpo. `stack_top` e `stack_bottom` abilitano separatamente sedi e perni. `stack_post_diameter`, `stack_pin_diameter`, `stack_pin_length`, `stack_socket_depth`, `stack_offset_y`, `stack_gap`, `clearance` governano l'interfaccia. I moduli devono avere le dimensioni di interfaccia compatibili (anche larghezza); la distanza Z nominale è `height + stack_gap`.

```python
s = common | dict(stack_posts=True)
print(cad.nest_mechanical_offset(s,s,axis='z'))  # (0,0,33)
```

È solo impilamento strutturale, senza passaggio verticale. Non è previsto un blocco antisollevamento. Le guide laterali e i supporti esterni possono estendere l'ingombro oltre il corpo.

## Cartuccia di idratazione removibile
`hydration_enabled=True` aggiunge vaschetta rettangolare e piastra forata con labbro. Parametri: `hydration_x/y`, `hydration_width/length/height`, `hydration_wall/floor`, `hydration_plate`, `hydration_hole/holes`. Gli stoppini non fanno parte del modello. Il volume nominale della cavità è `(width-2*wall)*(length-2*wall)*(height-floor)`; non è capacità utile garantita con stoppini e labbro. Le interferenze con pareti, ingressi e livelli sono rifiutate. Non verificati perdita d'acqua, capillarità, ventilazione, umidità, sicurezza anti-fuga o materiali.

## Torre cilindrica
```python
Tower = cad.define_assembly_generator('Torre','tower_nest',diameter=80,
    tube_height=120, tube_wall=2, levels=7, shelf_thickness=3,
    passage_diameter=12, passage_offset=24, top_chamber_height=8,
    top_port=True, top_port_diameter=12, top_port_x=0)
a=Tower(name='A')
a.update(tube_height=130,levels=8)
# Generazione autonoma, senza classe:
cad.tower_nest(diameter=80, tube_height=120, levels=7)
```

Componenti: base con sede, tubo cilindrico nominale, nucleo con albero centrale e ripiani circolari, coperchio con battuta, tappo cieco opzionale. `levels` (2–16) è il numero di ripiani con un passaggio circolare alternato ±X. `tube_height` è la lunghezza del tubo, non l'ingombro totale. `top_chamber_height` mantiene spazio fra ultimo ripiano e battuta del coperchio. Parametri aggiuntivi `base_height`, `base_margin`, `seat_depth`, `lid_thickness`, `clearance`, `shaft_diameter`, `top_port_wall`, `top_port_height`, `top_port_x`, `layout` (assembly/print/exploded). Il diametro esterno del bocchettone è diametro passaggio + due pareti; verificare il tubo reale. Le cinque parti sono modelli B-rep esatti; l'involucro è una geometria nominale da realizzare o acquistare nel materiale appropriato, non una garanzia di trasparenza. Il tappo non è una valvola anti-fuga; non è assicurato meccanicamente.

Limiti: ripiani circolari, non camere scolpite organiche in 3D; nessun passaggio alla base, adattatore universale, attacco strutturale torre-box, porta scorrevole Z, ventilazione o idratazione integrata nella torre. Il montaggio statico delle parti è controllato, non l'accessibilità biologica o l'intero percorso di montaggio. Il wizard sperimentale contiene i parametri, ma non è stato compilato integralmente né testato nel browser.

Esempi riproducibili in `examples/nest-3d-demo` e `examples/tower-nest-demo`. Per riprodurre usare l'ambiente documentato, con CadQuery e SQLModel reali; i test isolati della consegna hanno utilizzato lo shim SQLModel riportato nel rapporto.
