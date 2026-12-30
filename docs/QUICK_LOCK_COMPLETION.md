# Universal Quick Lock — completamento v2.19.0-dev.17.4
Revisione `2.19.0-dev.17.4+completion.1`; non è una nuova macrofase della roadmap.

## Cartucce: baionetta protetta e perno trattenuto
`pin_lock` continua ad accettare `free` e `bayonet` (ricette precedenti). La variante `bayonet_guarded` aggiunge una tasca per il traversino alla quota bloccata. Per sbloccare: premere lungo −Z locale della cartuccia, ruotare 90°, poi sollevare. Per richiudere: abbassare con traversino allineato, ruotare, riportare il perno alla quota bloccata. La rotazione diretta è impedita dal materiale della tasca. Senza molla o detent il perno NON ritorna né resta automaticamente a tale quota: non è un dispositivo di sicurezza certificato.

| Campo | Default | Uso |
|---|---:|---|
| `pin_lock` | `free` | `free`, `bayonet`, `bayonet_guarded` |
| `pin_unlock_stroke` | 1,4 mm | Corsa di pressione della variante protetta |
| `pin_lug` | 1 mm | Sporgenza del traversino |
| `pin_captive` | false | Due mezzi ponti separati attorno allo stelo, manopola e testa maggiorate |
| `pin_embed` | 2,5 mm | Per il modo protetto usare ad esempio 4 mm |
| `frame_thickness` | 4 mm | Per il modo protetto usare ad esempio 5,5 mm |
| `mount_diameter` | 3,2 mm | Almeno 2,4 mm con ponte imperdibile |

Il ponte usa i due fori di montaggio inferiori del telaio con viti lunghe adeguate e deve essere fissato al corpo ospite prima dell'uso. Le due metà sono assemblate intorno allo stelo; la testa interna non passa nella sede. La manopola si solleva fino a liberare la corsa dell'inserto, restando trattenuta. Il kernel verifica collisioni nominali, pressione/rotazione/sollevamento campionati, arresto superiore e scorrimento con il perno sollevato. Non simula viti, molle, carico, gioco reale, stampa o fuga. Per la stampa esportare singolarmente i cinque solidi, e verificare la stampabilità dei sottosquadri e delle travi. La funzione imperdibile vale con entrambe le metà correttamente fissate; in caso di smontaggio della ferramenta il perno è rimovibile.

```python
Porta = cad.define_assembly_generator(
    'PortaProtetta', 'door_cartridge', pin_lock='bayonet_guarded',
    frame_thickness=5.5, pin_embed=4, pin_unlock_stroke=1.4,
    pin_captive=True, variant='open')
a = Porta(name='Porta A')
```

Il comando `face_cartridge` e `update_face_feature` riutilizzano la stessa ricetta. Attivare/disattivare il ponte aggiunge/rimuove le due parti connesse, mantenendo gli ID dei tre ruoli storici. Le parti sono in coordinate del corpo ospite.

## Chiave strutturale a quattro perni, senza attrezzi
La libreria `bayonet_lock.py` condivide le dimensioni geometriche delle baionette. `side_rails` e `joint_key`/`nest_connector` accettano `retainer_mode='bayonet'` (default `screw`). Per montaggio dall'alto: passante circolare nella testa della chiave e nel coperchio, sede cieca con camera di rotazione e asola nella parte superiore del supporto del box. Quattro perni indipendenti, con presa manuale, si inseriscono e ruotano di 90°. Il traversino trattiene il perno assialmente; la testa trattiene la chiave. Nessun avvitamento per l'operazione; i perni strutturali non sono imperdibili né autobloccanti. La variante rettangolare non trattiene la separazione trasversale. Il fermo a vite storico rimane disponibile.

```python
rail = dict(role='female', insertion='top', width=10, depth=9,
    height=20, z=10, grip_height=3, grip_overhang=7,
    retainer_mode='bayonet', retainer_diameter=4,
    retainer_pilot=1.8, retainer_depth=3, retainer_lug=.65)
# Per una coppia di formicai: stessa interfaccia su destra/sinistra o sopra/sotto.
# Con cornice incassata a filo, height del box=30 e z+height guida=30.
# Esempio: panel_inset=16, frame_width=19. Il piano verifica le quote reali.
plan = cad.nest_connector_plan(config_a, config_b, axis='x')
Key = cad.define_assembly_generator('Key', 'joint_key', **plan['keys'][0]['settings'])
k = Key(location=plan['keys'][0]['position']) # per X; per Y applicare anche la rotazione prevista
```

In modalità baionetta `retainer_pilot` indica il diametro dello stelo, non un foro per vite. `retainer_cover` è lo spessore del coperchio attraversato dal perno (il piano lo ricava dai box); deve coincidere con il coperchio effettivo. Il passante deve essere maggiore dell'ingombro del traversino. Per la chiave usata autonomamente le sedi corrispondenti devono essere realmente generate. Il piano controlla X/Y, collisioni campionate, fermo assiale e blocco della chiave; non salva una rete persistente. Per box generici le sedi vengono generate ma la posa della coppia resta esplicita. Per pannello/cornice lo scasso deve essere a filo.

## Cartuccia nella ricetta di box e formicaio
`box_closure` e `modular_nest` accettano `side_cartridges`, una lista opzionale di massimo quattro elementi (una cartuccia per lato). Ogni elemento usa i parametri della cartuccia montata più `side`, `offset`, `z`, `extract_direction` (`up` o `down`, default `up`). `wall_depth` omesso = spessore parete del box; un valore esplicito deve coincidere. Coordinate lungo il lato e quota Z sono mm locali al box. I riferimenti planari sono ricostruiti a ogni rigenerazione; i componenti dipendenti mantengono gli ID deterministici per ruolo e lato durante gli aggiornamenti OOP delle quote. Passaggio, scasso, fori pilota e componenti sono generati insieme. Una cartuccia non può sovrapporsi a un'apertura preesistente o a una guida; disabilitare i tunnel sovrapposti. Il kernel controlla materiale residuo, posa e traiettorie campionate rispetto ai componenti associati.

```python
Box = cad.define_assembly_generator('BoxRapido', 'box_closure',
    style='recess_adjustable', width=100, length=90, height=55, wall=4,
    corner_radius=5, layout='assembly', side_cartridges=[dict(
        side='right', offset=0, z=26, extract_direction='up',
        recess_depth=1, opening_width=12, opening_length=10,
        pin_lock='bayonet_guarded', frame_thickness=5.5,
        pin_embed=4, pin_captive=True, variant='open')])
a = Box(name='Box A'); a.update(width=110)
```

Le liste restano parametri di ricetta, non valori scalari modificabili per istanza. Scegliere `layout='assembly'`: esportare i pezzi singolarmente e disporli nello slicer. Nelle cartucce montate su facce piane autonome continuano a funzionare i comandi associativi della dev.17.3. La GUI ha controlli sperimentali; non è stata validata nel browser. Integrazione nei generatori ECAD automatici (con verifica interferenze dell'elettronica), più cartucce per lato, detent/molla e prove fisiche rimangono nel backlog. Prossimo incremento diretto: dev.18, attacchi passanti XYZ.
