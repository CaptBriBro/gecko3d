# Kit castello stampabile — servizi interni, fossato e aspetto dei muri

Questo documento copre servizi interni, fossato e aspetto dei muri (pietre in rilievo, inserti, intonaco, ruderi). I primi due moduli:

- `backend/forma/cad/castle/services.py`: primitive per interni e impianti (cavi, luci, acqua, irrigazione, elettronica, solai, scale).
- `backend/forma/cad/castle/moat.py`: tratti di fossato a tenuta d'acqua, con circolazione reale dell'acqua tramite pompa.

Riferimenti visivi in `docs/castle_reference/`: `habitat_castello_frontale.png`, `castello_tubi_cascata.png`, `diorama_tunnel_ponte.png`, `nicchia_irrigazione.png`.

Unità in mm. Le coordinate sono quelle locali della struttura: Z verso l'alto, piano di stampa a Z minima. Tutti gli errori sono `ValueError` con messaggio in italiano.

## Convenzioni comuni

- **Body** (`forma.cad.brep_kit.Body`): tutte le primitive *su un corpo* aggiungono o tagliano su un `Body`. Le aggiunte sono fuse, poi i tagli vengono applicati in un unico passaggio. Le primitive che *generano pezzi* restituiscono una lista di dict `track_part` (con `_shape`), da posizionare con `place()`.
- **Fori stampabili**: ogni foro orizzontale ha sezione a goccia (`teardrop`, 45°, apice in alto) oppure ad arco a tetto piatto. In questo modo non serve materiale di supporto.
- **Curve esatte**: canaline, tubi e guide luce sono composti da prismi dritti e raccordi di rivoluzione esatti, senza approssimazione a spezzata. Lunghezza e raggio minimo sono validati con il modello cavi condiviso (`CableCurve`, `track/path.py`).
- **Attenzione OCC**: un taglio con un bordo esattamente sulla superficie del corpo, oppure due cilindri coassiali coincidenti, possono fallire *in silenzio*: il risultato è valido ma il taglio manca. Le primitive evitano questi casi. Un percorso che entra in un pozzo cavi deve finire sulla parete del pozzo, non proseguire coassiale al pozzo.

## SERVICE PORT standard (connessioni impianti tra strutture)

Una faccia di connessione (muro↔torre, muro↔muro) porta fino a tre aperture allineate sulla mezzeria della faccia (`u = 0`). Dal basso verso l'alto:

| ordine | tipo | foro | default (tubo 6, cavo 6) |
|---|---|---|---|
| 1 | `water` | tubo + 0.6 | Ø6.6 |
| 2 | `cable` | cavo + 1.0 | Ø7.0 |
| 3 | `light` | 3.4 (guida luce Ø3) | Ø3.4 |

- Il passo verticale è `P = course · ceil(max(12, foro_max + 4) / course)`, cioè multiplo del corso di muratura (default 12 mm). Le quote sono `v = P, 2P, 3P` dalla base della faccia (`port_layout`).
- I fori della tabella sono quelli dei canali interni. Sulla faccia il foro d'ingresso è più largo di 0.4 mm sul diametro (`PORT_ENTRY` = 0.2 mm sul raggio). Questo dà tolleranza al giunto ed evita che il foro e il canale che prosegue all'interno abbiano la stessa superficie coassiale: in quel caso le operazioni booleane di OCC falliscono.
- `service_port` verifica prima di tagliare che attorno a ogni foro restino almeno 1.2 mm di materiale. Se non c'è spazio solleva un `ValueError` in italiano, invece di produrre un pezzo diviso.
- Il lato `female` ha un invito conico di 1.0 mm, il lato `male` di 0.4 mm. Con `sleeve=True` si aggiunge un collare di 3 mm, solo per connettori a spina.
- La terna di riferimento è `normal` (uscente dalla faccia) e `x_dir` (orizzontale nel piano della faccia). La verticale `normal × x_dir` deve essere +Z.
- Due facce che si accoppiano usano `x_dir` opposti. In questo modo i fori sono coassiali (verificato nei test).
- `check_ports_fit(height, thickness)` controlla che altezza e spessore del muro bastino per i tre fori.

## API services.py

### Geometria di base
```python
teardrop(r, cu=0., cv=0., flat=None) -> Outline              # goccia 45°, apice +v (flat: tronca l'apice)
arch_section(w, h, cu=0., cv=0.) -> Outline                   # arco a tetto piatto
tapered(profile, z0, z1, slope, grow=0.) -> cq.Solid          # prisma a scarpa esatto (piani/coni rigati)
rock(center, size, seed=1, points=14, squash=.7) -> cq.Solid  # masso poliedrico (inviluppo convesso)
run_solids(points, section, min_bend_radius, extend=0.)       # solidi di un percorso con raccordi esatti
```

### Cavi, luce, acqua
```python
raceway(body, points, diameter=None, width=None, height=None, min_bend_radius=0., label='Canalina cavi',
        op='cut', extend=0., round_only=False) -> {'length', 'bends'}
cable_shaft(body, x, y, z0, z1, diameter, label='Pozzo cavi', funnel=True)   # forato a diameter + 2 (vedi sotto)
light_pipe(body, path, diameter=3, min_bend_radius=None)        # foro d+0.4, raggio ≥ 5d
water_passage(body, path, tube_diameter=6., min_bend_radius=None) # foro d+0.6, raggio ≥ 2d
port_bores(services) / port_pitch(masonry, services) / port_layout(masonry, services)
check_ports_fit(height, thickness, masonry=None, services=None, kinds=PORT_KINDS)
service_port(body, face_origin, normal, x_dir, kinds=('water','cable','light'), role='female'|'male',
             services=None, masonry=None, depth=None, sleeve=False, clearance=.2) -> {kind: (x, y, z)}
```

Robustezza dei percorsi:
- `raceway` alza automaticamente il raggio di curvatura fino a *portata della sezione + 0.5 mm* (apice della goccia = 1.25 r, spigolo dell'arco). Il risultato riporta `bend_radius` e `adjusted`. Prima, una curva più stretta faceva incrociare all'anello di rivoluzione il proprio asse, con errore OCC «BRep_API: command not done».
- I tratti troppo corti per le curve tangenti e le inversioni di 180° vengono rifiutati subito, con un messaggio in italiano.
- I tratti dritti sono costruiti sempre in una direzione canonica. Due canali che si incontrano di fronte sullo stesso asse condividono quindi la stessa parametrizzazione della superficie. Con cucitura specchiata, l'unificazione delle facce dopo il taglio produceva facce «UnorientableShape» e il pezzo risultava non valido.
- Il pozzo cavi è forato 2 mm più largo del canale cavi: due cilindri di raggio uguale o quasi uguale che si incrociano danno un'intersezione degenere.
- `electronics_bay` controlla prima di tagliare che vano, battuta e tetto a capanna stiano nel corpo con almeno 1.6 mm di materiale attorno.
- `floor_level`, `floor_ledges`, `roof_access`, `barb_fitting` e `bulkhead_seat` validano interno minimo e giochi (0–1 mm), così nessun raggio derivato può diventare ≤ 0.

### Luci
```python
led_seat(body, origin, normal, led_diameter=5., kind='window'|'torch'|'flicker', wire_length=12., wire_diameter=3.)
    -> {'seat', 'wire_end'}
led_strip_channel(body, kind='spiral'|'straight', center=(0,0), radius=20., z0=0., z1=60., turns=2.,
                  strip_width=8., strip_depth=1.6, outside=True, exit_holes=True,
                  origin=None, direction=(0,0,1), normal=None, length=None)
torch_sconce(led_diameter=5., arm=9., peg_diameter=None, peg_length=6., wire_diameter=1.8) -> parts
```
- `led_strip_channel` è la gola per strisce LED adesive da 5, 8 o 10 mm. `spiral` è un'elica sul fusto di una torre, in esterno o in interno. La parete laterale inferiore della gola è inclinata, quindi la gola si stampa senza supporti. Il passo deve superare `strip_width + 2`. Con `exit_holes=True` i fori d'uscita dei fili sono alle due estremità. `straight` usa `origin`, `direction`, `normal` e `length`.

### Acqua e fontane
```python
barb_dims(tube_diameter, tube_wall=1.) -> {'tip','ridge','bore','body'}
barb_fitting(tube_diameter=6., kind='bulkhead'|'straight'|'elbow', wall=4., tube_wall=1., clearance=.2) -> parts
bulkhead_seat(body, origin, axis, tube_diameter=6., wall=None, clearance=.2)  # foro + controfresatura
fountain_outlet(kind='spout'|'lip', tube_diameter=6., width=30.) -> parts      # doccione / labbro cascata
```
- Il raccordo `bulkhead` ha una flangia di diametro `body + 2.4` e spessore 1.6, con una gola per un O-ring o per un filo di silicone. Si blocca con un fermaglio a C stampato.

### Irrigazione (nicchia irrigata, micro-goccia)
```python
irrigation_channel(body, path, tube_diameter=4., drip_points=(), drip_diameter=1.2, drip_dir=(0,0,-1), drip_length=10.)
irrigation_line(path, tube_diameter=4., drippers=(), body=None, wall_normal=(0,-1,0), standoff=None,
                clamp_spacing=40, dripper_stem=4.) -> {'parts', 'clips', 'peg_holes', 'length'}
planter_trough(length=60., width=24., height=18., wall=2.4, drainage=5., overflow=True, tube_diameter=4.,
               masonry=None) -> [vasca, piastra separatrice]
```
- **Tubo reale** da micro-irrigazione, diametro esterno 4–6 mm.
- **Fascette** (`irrigation_line`): sono anelli a C, con diametro interno tubo + 0.3, apertura pari al 78 % del diametro e presa a scatto sul tubo. Hanno un perno Ø **2.0 mm** × 4 (`CLAMP_PEG_DIAMETER`), in alternativa filamento da 1.75. Il passo massimo è **40 mm** (`DRIP_TUBE_CLAMP_SPACING`), con una fascetta a ciascun capo. Se si passa `body`, nel muro vengono tagliati fori Ø2.1, profondi 5 mm, nelle posizioni `peg_holes`. → **Per `decor_pipe_clamp`**: usare diametro interno = tubo + 0.3, perno Ø2.0 lungo ≤ 4 mm e passo ≤ 40 mm, e infilare i perni nei `peg_holes`. Così le fascette decorative restano intercambiabili con queste.
- **Gocciolatori**: supporti stampabili che tengono un gocciolatore commerciale (stelo `dripper_stem`) sopra la fioriera.
- **Fioriera**: è a tenuta. Sul fondo ha una sacca di drenaggio profonda `drainage`, coperta da una piastra separatrice forata che regge la terra. Un troppo-pieno a goccia, alla quota della piastra, restituisce l'acqua in eccesso al fossato o al pozzetto tramite un tubo Ø `tube_diameter`. Lo spigolo è in pietra squadrata, allineata al corso di muratura.

### Elettronica
```python
electronics_bay(body, origin, size=(40,25,12), battery='none'|'coin_cr2032'|'aa_2'|'aa_3'|'li_18650',
                usb_port=False, x_dir=(1,0,0), clearance=.25, standoff=4., usb_side=1) -> [sportello]
```
- Il vano si apre verso il basso, dal fondo della struttura, con soffitto a capanna stampabile. Ha una battuta per lo sportello, fori pilota M2 e una finestra USB 13×7 con angoli raccordati. Lo sportello ha distanziali per la scheda e un alloggio batteria dimensionato sulle misure reali (`BATTERIES`).

### Interni
```python
hollow_interior(body, shape='round'|'square', center=(0,0), outer=30., z0=2., z1=100., wall=4., ceiling='open'|'cone')
floor_heights(height_courses, floors, course, base_courses=1) -> [z, ...]      # quote a multipli del corso
floor_ledges(body, shape='round', center=(0,0), inner=24., levels=(), ledge=2.)
floor_level(shape='round', inner=24., thickness=2.4, clearance=.25, hatch=(10,10), hatch_at=None,
            stair='none'|'spiral'|'straight', stair_radius=None, newel=None, stair_size=None, shaft=None) -> parts
spiral_stair(radius, z0, z1, newel=3., step_rise=None, steps_per_turn=None, handed='ccw', start_angle=0., masonry=None) -> parts
straight_stair(width=12., rise=None, run=None, steps=6, masonry=None) -> parts
roof_access(body, origin, size=(12,12), thickness=3., clearance=.25) -> [botola]
```
- I solai sono removibili e appoggiano sulle battute. Hanno assi di legno incise, una botola con coperchio, un'apertura per la scala e un passaggio per il pozzo cavi (`shaft=(x, y, d)`). L'alzata dei gradini è derivata dal corso di muratura.
- Le battute (`floor_ledges`) sono fuse al corpo **dopo** i tagli (`Body.post`): aggiunte come gli altri solidi venivano tolte dal taglio dell'interno cavo e i solai restavano senza appoggio.
- **Baionetta** (torri tonde): `floor_ledges(tabs=n, phase=...)` fa `n` denti da 40° invece dell'anello continuo, `floor_level(notches=n)` le tacche corrispondenti sul bordo. Il solaio entra dal fondo aperto della torre con le tacche sui denti, supera la sua battuta, ruota di 180/n gradi e appoggia. Con l'anello continuo nessun solaio poteva entrare: dal basso lo fermavano le battute, dall'alto la volta conica. Le torri usano 3 denti; con la scala a chiocciola 2 denti a 90° dall'apertura della scala. Ogni solaio ruota in modo che l'apertura sia centrata sui gradini che lo attraversano; la scala si avvita dal fondo attraverso i solai montati. Il solaio con scala ha un foro per la colonna e il suo pomolo.
- Torre quadrata: la battuta resta continua (un solaio quadrato non può ruotare in una stanza quadrata), quindi la torre con solai viene **stampata a sezioni tagliate un corso sopra ogni solaio**, con perni di centraggio. Si posa il solaio sulla sua battuta dalla cima aperta della sezione, poi si impila la sezione sopra. Lo stesso vale per la torre tonda con il vano elettronica (base chiusa).
- Con `cable_shaft` ogni solaio ha il passaggio cavi in asse col pozzo (la botola si sposta verso il bordo). Con la scala a chiocciola il passaggio non c'è (la scala occupa il vano): lo dice una nota.
- I canali servizi delle torri finiscono 1 mm **dentro** l'interno cavo (prima si fermavano 0.5 mm prima, lasciando una pellicola che chiudeva il canale).
- Mastio: le sedi dei muri del primo livello hanno le porte servizi standard (acqua, cavi, luce alle quote di `port_layout`), con i canali fino alla sala. Ogni livello superiore ha nel pavimento un passaggio cavi, in asse da un livello all'altro (lato N), così i cavi salgono di sala in sala. I pavimenti dei livelli fanno già da solai. Il vano elettronica e le scale interne nel mastio non ci sono ancora; lo dice una nota.
- Porta fortificata: i canali passano da E a O sopra l'arco. Per la guida luce (raggio ≥ 5 d) il percorso a gradini non ha spazio per i raccordi. Il generatore prova allora rampe inclinate a 45°, 60° e 70° nei piedritti, subito sopra la ghiera. Se nessun percorso entra (porta stretta, es. `width` 56), lo dice una nota per quel canale.
- Habitat: con `options.habitat` (lo mette il preset `habitat_castle`) la porta della torre diventa un passaggio ad arco senza anta, largo il 30 % della torre (50–90 mm), che un criceto passa. Se la torre è troppo piccola resta la porta normale, con una nota. Lo stile «habitat» cambia solo l'aspetto, non la geometria.

### Piano di stampa
`generate` aggiunge una nota «⚠» con i pezzi che non entrano nel volume di stampa in nessun orientamento ad assi paralleli. Il volume predefinito è 220×220×250 mm, come lo strumento «Dividi». `options['bed']` accetta un numero (cubo) o `XxYxZ`.

**`options.fit_bed: true`** divide davvero i pezzi. Il preset `habitat_castle` lo attiva da solo e lo passa alle strutture del layout.
- **In altezza**: un pezzo più alto del piano va a sezioni con perni di centraggio (gioco `stacking`). Il numero di corsi per sezione si riduce finché la sezione, perni compresi, entra.
- **In pianta** (`bedsplit.py`): un pezzo più largo del piano (livelli del mastio da 320 mm, sale, tetti) viene tagliato in tessere (2×2, 2×3 …, massimo 16). I tagli sono equidistanti, spostati di mezzo modulo se serve a non staccare pezzi.
  - Dove il taglio attraversa un muro, una **chiave a farfalla** (coda di rondine doppia a 15°) entra dall'alto in una sede scavata a cavallo del giunto, con gioco `sliding`. Il labbro di centraggio o la copertina in cima al muro fanno parte del muro: la sede li intaglia. Un merlo invece no, e lì la chiave non va.
  - Dove una chiave non entra (pavimenti, falde del tetto), il giunto riceve **spine** cilindriche in fori a goccia (stampabili orizzontali, gioco `press`), da incollare.
  - Le chiavi e le spine uguali diventano un solo pezzo con il numero di copie. Una nota per pezzo dice quante tessere, chiavi o spine ci sono.
- **Tetti e altri pezzi non divisibili a corsi** più alti del piano: tagli orizzontali equidistanti con perni di centraggio, poi eventualmente le tessere.
- Esempio: `habitat_castle` su 220×220×250 mm dà 103 pezzi in 4–6 minuti (un solo processo), tutti dentro il piano.
- **Interfaccia**: il riquadro «Piano di stampa» (`PrintBedPanel.svelte`) nelle modalità Rapida, Castello intero e Strutture (non per fossato, decori e moduli habitat) e nell'ultimo passo della guida. Ha la casella «Dividi i pezzi per il piano di stampa» (`fit_bed`, sempre esplicito) e il volume (`bed`): 180, 220×220×250, 256 o 350 mm, oppure personalizzato. È già spuntata per `habitat_castle` e per la misura «Habitat 120 × 50 cm» della guida. «Ricorda come la mia stampante» salva il volume sul computer (localStorage `forma:print-bed:v1`, lo stesso delle piste). Le note di divisione compaiono in un riquadro verde a parte.

Limiti noti: le falde del tetto tagliate in tessere hanno solo spine (nessuna chiave). Nella scansione delle pareti sottili restano spigoli a lama sotto 0.8 mm: l'orlo di ogni fila di tegole, che sporge di `lip` ≈ 0.07 M, e i vetri della lanterna da 0.8 mm (2 perimetri con ugello 0.4).

## Fossato (moat.py)

`build_moat(settings) -> (parts, notes)`. Il catalogo `MOAT` contiene voci `{id, label, group: 'Fossato', description, defaults}`. Le strutture con prefisso `moat_` passano da `forma.cad.castle`.

| id | tratto | parametri principali (`length`, `radius` sono campi della struttura; gli altri in `options`) |
|---|---|---|
| `moat_straight` | dritto | `length` |
| `moat_corner` | angolo 90° | `turn` left/right |
| `moat_curve` | curvo | `radius` ≥ Wt/2 + modulo, `angle` 5–180 |
| `moat_end` | chiuso (abside) | — |
| `moat_t` | a T | `branch` left/right |
| `moat_bridge_crossing` | ponte | `landing` arch/drawbridge, `bridge_width` |
| `moat_pump_sump` | pozzetto pompa | `pump_w/l/h` (default 26×36×24) |
| `moat_inlet_outlet` | raccordi | `fittings` both/inlet/outlet |
| `moat_waterfall` | cascata | `drop` (corsi), `style` steps/fall |

**Sezione standard** (default: larghezza 40, profondità 12, sponda in pietra). È identica su tutte le facce di giunzione:
- Pelo libero a `-fb`, con `fb` = 1 corso (6 mm) sotto il ciglio. La sommità della sponda esterna è a Z=0, cioè alla quota del terreno del castello.
- Pareti a scarpa: pietra 0.2, liscia 0.12, terra 0.5. Larghezza totale `Wt` arrotondata a 2 moduli (80 mm).
- Fondo e pareti hanno uno spessore minimo imposto dal tipo di tenuta: gola 3.2, sovrapposizione 2.4, nessuna 1.2. Se l'utente chiede meno, il valore viene alzato e una nota lo segnala.
- **Canale di ritorno** (`flow='loop'`): canale a goccia, aperto sul fondo, sotto la sponda sinistra, per il tubo Ø6 dalla pompa all'ingresso a monte. È continuo attraverso tutti i tratti. Raggio minimo 2·tubo.

**Giunzioni**:
- Perni di allineamento: filamento da 1.75 mm lungo 11 mm, in fori a goccia Ø2.0 profondi 6 mm su entrambe le facce.
- `seal='groove'` (default): la faccia femmina ha una gola 1.6×2.0 a U attorno al bacino, per un cordino O-ring Ø1.5 o un cordolo di silicone. La faccia maschio ha un bordino da 0.8 mm che comprime la guarnizione.
- `seal='overlap'`: la faccia maschio ha un labbro di 1.0×4.0 mm stampato sul piano. Il labbro entra in una sede sotto il fondo del tratto successivo.
- Interferenza tra tratti accoppiati ≈ 0 (verificato).

**Tenuta**: ogni tratto è un solido unico. Il test verifica che un guscio continuo di 0.2 mm, posto a 0.9–1.1 mm dietro ogni superficie bagnata, sia interamente pieno, ad eccezione dei fori dei raccordi dichiarati. Un foro Ø2 viene rilevato. L'acqua (`water_solid`) non interseca materiale.

**Circolazione**: il pozzetto ospita la pompa (vasca più profonda, passacavo con coperchio). La pompa spinge l'acqua nel tubo del canale di ritorno fino al raccordo d'ingresso della cascata. L'acqua scende sui gradini di roccia, oppure dal gocciolatoio nella variante `fall`, e torna nel pozzetto.

**Stampa** (anche nelle note di `build_moat`): PETG o ASA, 4 perimetri, 6 strati sopra e sotto, nessun supporto, ugello 0.4. Per l'acqua vera, sigillare l'interno con resina epossidica bicomponente (2 mani), poi fare una prova di tenuta di 24 h. La vasca del pozzetto scende sotto il fondo degli altri tratti: va incassata nella basetta oppure gli altri tratti vanno rialzati con spessori. La cascata rialza di `drop` corsi il tratto a monte.

## Aspetto dei muri: pietre in rilievo, mattoni, intonaco

Il codice sta in `cells.py` (pietre in 2D), `relief.py` (pietre in 3D), `plaster.py` (intonaco) e `landscape.py` (muretto, arco, rupe, ruderi).

Campi di `Masonry` (pannello «Aspetto della pietra»):

| campo | valori | effetto |
|---|---|---|
| `style` | `fieldstone`, `worn`, `drystone` (oltre ai precedenti) | sassi tondi, pietra consumata, pietra a secco |
| `inserts` | 0–0.6 | quota di pietre sostituite da mattoni o da pietre di altro colore |
| `insert_kind` | `brick`, `stone` | tipo di inserto |
| `plaster` | 0–1 | quota di muro ancora coperta; 0 = senza intonaco |
| `plaster_depth` | 0.4–3 mm | spessore dell'intonaco |
| `two_tone` | vero/falso | malta grigia e pietre in due toni, come pezzi di colore diverso |
| `seed` | intero | stessa variante, stesse pietre e stesse chiazze |

Opzioni di struttura (`options`, pannello «Finiture»):

| opzione | valori | effetto |
|---|---|---|
| `arch_trim` | `none`, `brick`, `stone` | contorno di porte, finestre e passaggi ad arco |
| `ruin` | 0–1 | cima rotta |
| `roof_cover` | `tiles`, `slabs` | tegole o lastre di pietra |
| `coping` | `stones`, `flat` | cima del muretto a secco |
| `door_width` | mm | larghezza dell'arco in `wall_arch` |
| `split_colors` | vero/falso | falso = un solo pezzo anche con più colori |
| `stretch`, `slope` | 1–3, 45–85° | allungamento e pendenza di `rock_base` |

Strutture: `garden_wall` (muretto a secco), `wall_arch` (muro con arco), `rock_base` (rupe con cima piana). Stili pronti: `calcare`, `borgo`, `scrostato`, `presepe`, `secco`.

Con questi stili un castello completo da 200×140 mm ha circa 1,1 milioni di triangoli.

**Come nasce un muro in rilievo.** Volumi pieni, faccia abbassata al fondo della malta, pietre fuse, poi aperture e incastri. Le aperture tagliano anche le pietre, quindi restano libere.

**Dettagli del rilievo.** Le pietre grandi hanno il contorno arrotondato due volte. Nei vuoti fra tre o più pietre entrano schegge (`chips`, con `roughness` oltre 0.15). Gli inserti sono mattoni interi, mai tagliati a punta. L'intonaco cade a strati: la mano di finitura si ritira più di quella ruvida (con `plaster_depth` da 0.6 mm).

**Colori.** Con `two_tone` anche le pietre sono pezzi separati dalla malta. Mattoni e pietre sotto l'intonaco escono come pezzi a parte (`castle_inlay`, più solidi in un pezzo), già nella loro sede: servono a una stampante a più colori. Restano uniti al muro con la disposizione di stampa, le sezioni, la divisione sul piano di stampa e nei castelli con più di 24 strutture.

Limiti:

- La costruzione a pietre singole mette i sassi su file regolari e ignora intonaco, inserti e contorni; lo dice una nota.
- Il contorno si applica alle aperture ad arco, non a feritoie e finestre dritte.
- `ruin` non agisce sulle torri col tetto e non scende mai sotto gli incastri.
- Sulle torri tonde gli spigoli delle pietre larghe sporgono fino a circa 0,6 mm. Dove si appoggia un muro la faccia resta liscia.
- Se una combinazione non dà un solido unico, il muro torna alla lavorazione semplice e una nota lo segnala.
- Una torre in rilievo richiede circa 10–15 secondi, un muro 2–4.

## Tolleranze (fits)

Giochi per tipo di incastro (scorrevole, pressione, rotante, scatto, impilamento, sedi) con preset, materiale e ugello, e il «Provino tolleranze»: vedi [FITS.md](FITS.md).

## Test
```
cd backend && PYTHONPATH=. OMP_NUM_THREADS=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_castle_services_moat.py
cd backend && .venv/bin/python -m pytest -q tests/test_castle_relief.py   # pietre in rilievo, circa 6–9 minuti
```
