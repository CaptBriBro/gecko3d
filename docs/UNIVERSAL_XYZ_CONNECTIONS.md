# Universal XYZ Connections — v2.19.0-dev.18

Tutte le quote in millimetri. Le precedenti giunzioni strutturali XY e l'impilamento con perni/sedi rimangono invariati. Il nuovo attacco è un passaggio di comunicazione, non un vincolo strutturale. `upper` e `lower` indicano +Z e −Z, non i lati `top` e `bottom` della pianta XY.

## Aperture nella ricetta box/formicaio
`vertical_ports`: lista opzionale di massimo 8 record, ciascuno con `face` (`upper`/`lower`), `x`, `y` (dal centro del box), `diameter` (4–60). Default nessun foro. Si usa `layout='assembly'`; esportare le parti separatamente. Scatole con chiusura mobile slide/snap/hinge non supportate per i nuovi fori. In un box con cornice la sede superiore è lavorata nella lastra nominale, non sulla cornice; il backend verifica che il foro sia libero attraverso l'intero pacchetto. Il pannello reale va forato con tecnica adatta al materiale. Il fondo deve avere una cavità libera nei primi 2 mm interni; stessa riserva sotto la lastra/coperchio. La verifica locale non dimostra l'accessibilità dell'intero labirinto. I fori sono cilindrici esatti; si richiede materiale continuo per la sede e un bordo minimo nominale radiale di 0,8 mm. Più aperture della stessa faccia devono essere separate da almeno 1,6 mm. Le liste appartengono alla definizione della classe, non agli override scalari delle istanze.

```python
A = dict(kind='box_closure', style='recess_adjustable',
         width=100,length=80,height=30,wall=4,floor=3,lid=3,
         layout='assembly',vertical_ports=[dict(face='upper',x=12,y=0,diameter=14)])
B = dict(kind='modular_nest', width=100,length=80,height=30,wall=4,
         floor=3,lid=3,chambers=1,left_enabled=False,right_enabled=False,
         layout='assembly',vertical_ports=[dict(face='lower',x=-10,y=0,diameter=16)])
R = dict(lower_diameter=14,upper_diameter=16,bore=9,
         lower_insert=2,upper_insert=2,bridge_height=5,clearance=.25)
plan = cad.vertical_connection_plan(A,B,R)
Box = cad.define_assembly_generator('Inferiore',A['kind'],**{k:v for k,v in A.items() if k!='kind'})
Nest = cad.define_assembly_generator('Superiore',B['kind'],**{k:v for k,v in B.items() if k!='kind'})
Adapter = cad.define_assembly_generator('Raccordo','tube_adapter',**R)
a = Box(name='Modulo inferiore')
b = Nest(name='Modulo superiore', location=plan['offset'])
c = Adapter(name='Raccordo', location=plan['adapter_position'])
```

Il piano è non distruttivo e relativo al modulo inferiore in origine. `lower_index` e `upper_index` selezionano gli indici a partire da zero nella lista filtrata della faccia di accoppiamento (superiore del modulo inferiore, inferiore del modulo superiore). Il raccordo è orientato lungo Z; rotazioni e aggiornamenti automatici della relazione non sono implementati. Verifica cinque pose di inserimento del raccordo e cinque di discesa del modulo superiore, oltre alla luce cilindrica finale. È un campionamento locale, non una simulazione continua o una verifica dell'intero percorso di montaggio. Scegliere una struttura di sostegno indipendente. Non modificare la dimensione di uno dei moduli aspettandosi riallineamento automatico: ricalcolare il piano.

## Raccordo circolare universale
`cad.tube_adapter(**settings)`: un solido autonomo a doppio innesto, disponibile anche come generatore OOP e comando meccanico strutturato. `lower_diameter`, `upper_diameter` sono i diametri nominali interni delle sedi o dei tubi; i diametri esterni degli innesti sono questi valori meno due volte `clearance` (gioco radiale per lato). `bore` è il diametro effettivo della luce continua. `lower_insert` / `upper_insert` sono le lunghezze di inserimento; `bridge_height` è la distanza nominale fra le due superfici di sede; `flange_margin` è la sporgenza radiale del corpo del raccordo rispetto al maggiore diametro nominale. Parete radiale minima 0,8 mm. Non è un portagomma a tenuta, non ha filetti, barbigli, guarnizioni, fermo o tenuta a pressione; i tubi reali devono essere misurati. `layout='print'` sposta il pezzo sul piano di stampa, mentre per il piano di accoppiamento serve `assembly`.

## Torre
`top_port` conserva il comportamento precedente. `top_port_x`, `top_port_y` controllano la posizione superiore; `top_plug=False` lascia il bocchettone aperto. `bottom_port=True`, `bottom_port_diameter=10`, `bottom_port_x=24`, `bottom_port_y=0` abilitano l'apertura della base. Il foro inferiore deve stare dentro la luce del primo ripiano; altrimenti il kernel rifiuta. La torre può essere sia sotto sia sopra un box. Se una torre inferiore ha il tappo montato, il piano lo esclude dalla verifica e lo segnala in `excluded_lower_roles=['plug']`; per l'assemblaggio reale rimuoverlo o generare con `top_plug=False`. Non si tratta di una valvola anti-fuga.

## Esempi e riproduzione
`examples/xyz-connection-demo/generate.py` genera due progetti OOP, esporta 14 STEP e 14 STL e reimporta i 14 STEP; `render.py` crea viste dai triangoli STL. Le posizioni degli STL sono quelle di montaggio; orientare i singoli componenti nello slicer. Esempi: due nidi sovrapposti, e torre sopra una scatola. Le immagini della lastra e del tubo sono colorazioni illustrative opache, non simulazioni ottiche. I componenti illustrati non includono i sostegni strutturali dell'impilamento.

## Limiti
Compatibilità geometrica nominale: nessuna prova di tenuta, resistenza, stabilità, montaggio fisico, animali vivi o anti-fuga. I fori inutilizzati dei box devono essere chiusi prima dell'uso; non è inclusa una nuova cartuccia cieca circolare. Restano aperti raccordi angolati, riduttori con transizione conica, fissaggi positivi dei raccordi, supporti strutturali coordinati, interfacce circolari laterali automatiche, rete XYZ persistente e collegamenti ECAD automatici. Build SvelteKit, SQLModel reale, sicurezza e test integrali restano non verificati.
