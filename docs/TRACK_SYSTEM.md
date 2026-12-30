# Sistema modulare di piste stampabili

Sezione "Piste & Binari" di Forma Maker: montagne russe, binari per trenini,
scivoli d'acqua (waterslide) e piste per macchinine. Tutto stampabile in 3D,
modulare, con pezzi collegabili a diverse altezze tramite sostegni impilabili.

## Architettura

```
backend/forma/domain/track.py          comandi: modular_track, track_support, track_vehicle, track_layout
backend/forma/cad/track/
  __init__.py      entry point: generate(), run_command(), catalog(), plan_layout()
  path.py          linea d'asse + frame (T tangente, U alto, L sinistra), raccordi C2
  builder.py       Body: geometria B-rep esatta (sweep, tubi, prismi, cilindri, rivoluzioni)
  joints.py        giunti universali puzzle / dovetail / peg (femmina inizio, maschio fine)
  supports.py      sostegni impilabili: piede + prolunghe + testa a culla
  family.py        interfaccia TrackFamily, PieceDef, VehicleDef, PieceContext
  examples.py      esempi curati: caricamento + verifiche (chiusura, pavimento, incroci, sostegni)
  store.py         rigenerazione track_part dalla ricetta + cache LRU
  families/        coaster.py, train.py, waterslide.py, car.py  (FAMILY = istanza)
                   <famiglia>_examples.py  (EXAMPLES, CROSSING_CLEARANCE)
backend/forma/api/routers/tracks.py    GET /api/tracks/catalog, POST /api/tracks/plan
scripts/track_preview.py               anteprime PNG ombreggiate per controlli visivi
```

Ogni parte generata è un oggetto scena `type: 'track_part'` con
`track_recipe = {command, index}`: la geometria si rigenera dalla ricetta,
`mechanical_recipe` permette di riaprire il builder e `replace_group` rigenera.
Gli oggetti si esportano in STL/STEP come tutti gli altri.

## Regole geometriche (contratto)

- Unità mm, Z in alto. Ogni pezzo parte dall'origine in direzione +X.
- **Estremità in piano e senza sopraelevazione**; il dislivello fra inizio e fine
  è un multiplo di `height_step` della famiglia. Così ogni pezzo si collega a
  ogni altro, a qualunque quota, con i sostegni.
- `z = 0` del pezzo = **intradosso del piano binario alla giunzione** (dove
  appoggia la culla del sostegno). La zona di giunzione (±`cradle_length/2`
  attorno a ogni estremità) ha fondo piatto largo `deck_width`.
- Giunto **femmina all'inizio, maschio alla fine** (pezzi standard). Adattatori
  maschio-maschio e femmina-femmina invertono il verso.
- Sostegno di `n` livelli = `n * height_step`: piede (step/2) + (n-1) prolunghe
  (step) + testa (step/2) con culla. Tenone sopra, sede sotto.
- **I piedi poggiano sempre a terra** (z = 0) o sulla *soglia comune* `support_base`
  (base rialzata, es. un plastico): se la quota del giunto sopra la base non è un multiplo
  del passo, `support_plan.stack_parts` aggiunge uno *spessore di compensazione* esatto
  (prolunga di altezza pari al resto, ≥ tenone + 3 mm, altrimenti resto + un passo).
- **Pista appoggiata sul terreno** (`resting`): nei tratti indicati non ci sono sostegni. Lo scrive la scena quando la pista passa su una collina, vedi [scenari](SCENERY_KIT.md#binari-e-terreno).
- **Sostegni intermedi** (`support_mode='full'`, predefinito; `'joints'` = solo ai giunti):
  lungo salite, discese, colline, curve in salita, eliche e rettilinei sollevati più lunghi di
  `support_span` (default famiglia: `support_max_span` o 4 × `deck_width`, ≥ 120 mm). La testa
  a sella segue il frame locale (pendenza, sopraelevazione, direzione) ed è ricavata
  sottraendo il B-rep reale del pezzo, spostato del gioco `seat`, da un blocco: culla le rotaie
  tubolari e la spina del coaster, il fondo piatto dei treni, le vasche degli scivoli; il pezzo
  si toglie verso l'alto senza sottosquadri. Mai sopra un tratto più basso (incroci); entro il
  limite di 140 parti (le stazioni meno necessarie vengono omesse con una nota). Hook di
  famiglia opzionali: `support_frames(path, options, frames)`, `support_saddle(spec, frame,
  local, fits)`, `SupportSpec.extra['saddle_depth']`.
- **Quote modificabili** (`heights.py`, `POST /api/tracks/heights`): alza/abbassa giunti di
  ±1 passo, porta tutto (o una selezione) alla stessa quota, alza/abbassa tutto. Cambia solo la
  `rise` dei pezzi vicini (override `path`), entro la pendenza massima del catalogo e solo su
  curve se la famiglia ha curve in salita; errori in italiano con il pezzo da aggiungere.
- Veicoli: origine sulla linea d'asse a quota `z = 0` di un rettilineo, verso +X;
  il mezzo di testa davanti, i moduli trainati verso -X, agganciati fra loro.

## Qualità (nessuna approssimazione)

- Profili esatti: `circle()`, `rounded_rect()`, `Outline` (segmenti + archi
  tangenti, `fillet_to`), `rounded_polygon()`; mai cerchi poligonali.
- Rotaie tonde: `Body.tube()` (tubo esatto lungo spline a 0,01 mm dal percorso).
- Sezioni non circolari: `Body.sweep()` (spina ausiliaria: segue sopraelevazione,
  avvitamento e loop esattamente).
- Raccordi di percorso C2 (smootherstep): nessuno scalino di curvatura visibile.
- Evitare intersezioni quasi tangenti (es. rotaia appena appoggiata alla
  traversina): far compenetrare chiaramente gli elementi (≥ 0,5 mm), è più
  robusto e molto più veloce.
- Una parte = un solido unico; se la fusione fallisce il builder indica quale
  elemento la rompe.
- **Piatto di stampa** (`track/print_split.py`): campo `bed` dei comandi `modular_track`
  e `track_layout` (stesso formato del castello: un numero o `XxYxZ`, es. `256x256x256`;
  vuoto = nessuna divisione). Le parti di pista (ruolo `track`) che non entrano nel volume
  scelto sono divise in tratti da piani perpendicolari alla linea d'asse (rettangoli
  limitati alla sezione: le altre spire di un'elica non vengono toccate); n = 2…12 tratti
  uguali, il minimo per cui ogni tratto entra nel piatto (margine 4 mm su X/Y).
  Le due facce di un giunto interno sono la stessa sezione piana, quindi il piano di corsa
  è continuo (gradino 0 nel modello, verificato `< 0,1 mm`); ogni giunto ha fori ciechi
  sui due lati e spine di allineamento stampate (Ø5/4/3/2,5, la più grande che la sezione
  regge con 1,2 mm di parete; la seconda il più lontano possibile) con l'incastro
  **a pressione** dei fits; nelle sezioni sottilissime (rotaie del coaster) uno spezzone di
  filamento Ø1,75 (parte di riferimento, non stampata). Le facce si incollano.
  Ogni tratto porta `print_segment` {index, of, bed} e `print_frame` [roll, pitch, yaw]:
  la disposizione di stampa lo posa disteso lungo il suo telaio medio, oppure sul fianco
  se è molto più basso (giri della morte, eliche). Senza `bed` ogni pezzo o circuito
  riceve la nota `Stampa: N pezzi superano un piatto da 256 mm: «…» L×P×H mm (piatto
  minimo N mm)` (`print_footprint`) con l'invito a scegliere il piatto. Superano 256 mm,
  fra gli altri: rampe lunghe (treno `ramp_*_3` 497 mm, auto `ramp_*_4`), curve larghe,
  eliche, parabolica (650 mm), giro della morte del coaster. Il percorso acquatico
  (`splits_to_bed = True`) divide da sé ogni modulo (180/256/350 mm; da `XxYxZ` prende il
  più grande che entra). Test: `test_track_print_split.py`.
  Interfaccia: il riquadro «Piano di stampa» (`PrintBedPanel.svelte`, lo stesso del
  castello) in Pezzo singolo, Circuito e nell'ultimo passo della guida (non per il percorso
  acquatico, che ha il suo «Piatto»). Con «Dividi i pezzi troppo grandi» spuntata il comando
  riceve `bed`, altrimenti `null`. Il volume ricordato è condiviso col castello (localStorage
  `forma:print-bed:v1`). Le note di divisione compaiono in un riquadro verde. Le parti con
  ruolo `reference` (spezzoni di filamento) vengono segnate `manufacturing_reference` dal
  frontend, così non finiscono nell'export STL.
- **Limiti dei percorsi personalizzati** (`check_path_override`): ogni `path` diverso dal
  catalogo è confrontato con i limiti della famiglia ricavati dal suo stesso catalogo
  (`path_limits`: pendenza locale massima +30%, sopraelevazione max(45°, 1,5× catalogo)
  ≤ 80°, velocità di torsione del raccordo 1,5× catalogo; attributi `max_slope` /
  `max_bank` per forzarli) e il raggio delle curve deve lasciare il bordo interno ad almeno
  10 mm dal centro (raggio ≥ larghezza/2 + 10 mm); curve strette ma costruibili restano
  ammesse e le segnala il simulatore. Gli errori dicono cosa cambiare, es. «pendenza massima 1500% (86°) oltre il limite
  di 59% (31°) … Allunga il pezzo, riduci il dislivello o l'onda» oppure «porta il raccordo
  (ease) ad almeno 0,25».
- **Errori di validazione (422)** in italiano (`api/errors.py`): stessa forma di FastAPI
  (`detail: [{loc, msg, type, …}]`), `msg` tradotto per i tipi comuni (mancante, minimo,
  massimo, numero, testo, elenco, valori ammessi) e preceduto dal campo, es.
  `items.0.radius: deve essere almeno 20`; i tipi non mappati restano invariati.

## Catalogo per famiglia

Almeno 20 pezzi per famiglia (rettilinei di più lunghezze, curve di più raggi e
angoli, salite/discese di 1-2-4 passi, curve sopraelevate, S/cambio corsia,
elica, speciali della famiglia, adattatori e terminali), sostegni nello stile
della famiglia, almeno 3 veicoli di testa e 2 moduli trainati.

| Famiglia   | passo altezza | stile sostegni | giunto | veicoli |
|------------|---------------|----------------|--------|---------|
| coaster    | 25 mm         | traliccio      | peg    | vagoncino con ruote portanti/laterali/antisollevamento + carrozze |
| train      | 20 mm         | cavalletto     | puzzle | locomotive + carri, ganci magnetici/perno |
| waterslide | 30 mm         | torre          | dovetail | gommoni / slitte / personaggi in tubo |
| car        | 20 mm         | pilastro       | puzzle | auto da corsa, camion + rimorchio |

## Esempi pronti (curati)

Ogni famiglia ha 5-6 circuiti di esempio in `families/<famiglia>_examples.py`
(lista `EXAMPLES`), caricati in modo pigro dal core (`TrackFamily.examples()`,
vuoto se il file manca) e serviti da `GET /api/tracks/catalog` nel campo
`examples` di ogni famiglia:

```
{id, label, description, items: [{piece, path?, options}], elevation,
 supports, vehicle, closed, tags}
```

Contratto verificato da `tests/test_track_examples.py` con
`examples.check_example()`: i chiusi si chiudono (scarto < 1 mm, < 0,5°), gli
aperti (scivoli: torre → piscina) finiscono a terra, niente sotto il pavimento,
giunti sul passo dei sostegni, dove il tracciato passa sopra sé stesso il
dislivello è almeno `CROSSING_CLEARANCE` (altezza del veicolo + impalcato:
coaster 75, treno 80, scivoli 60, auto 40 mm), nessun sostegno poggia su un
tratto più basso, al massimo 140 parti con sostegni e veicolo. L'esempio più
piccolo di ogni famiglia viene anche generato in CAD.

I tag guidano l'interfaccia: `ovale`, `otto`, `più livelli`, `aperto` sono le
forme del percorso guidato; gli altri (`loop`, `elica`, `4 livelli`…) sono
etichette sulle schede. Il frontend calcola gli esempi al volo dal catalogo
solo per una famiglia senza esempi curati.

## Prestazioni (cache, processi paralleli, anteprima)

Valgono per piste e castello (`forma/cad/shape_cache.py`, `parallel.py`, `mesh_cache.py`, `occ_fast.py`).

* **Cache su disco** `data/cache/cad/<sha256>.fmc`: BRep binario esatto (BinTools) dei pezzi,
  chiave = ricetta JSON (con i campi impostati esplicitamente) + *sale* del codice (hash dei
  sorgenti `cad/track`, `cad/castle`, `brep_kit`, modelli di dominio, versioni CadQuery/OCP):
  cambiare il codice invalida tutto. Scritture atomiche, LRU per dimensione
  (`FORMA_CAD_CACHE_MB`, default 2048; `FORMA_CAD_CACHE=0` la disattiva,
  `FORMA_CAD_CACHE_DIR` la sposta). Anche la ricetta completa di un gruppo viene salvata:
  dopo un riavvio del server l'anteprima rilegge le forme invece di ricalcolarle.
* **Pezzi uguali costruiti una volta**: pezzi di un circuito, sostegni della stessa altezza,
  convoglio, strutture del castello, varianti di pietra sono *task* `modulo:funzione(spec)`;
  le copie condividono la B-rep e hanno id propri.
* **Processi paralleli** (`FORMA_CAD_WORKERS`, default min(6, core−2); `0` = sequenziale):
  i task distinti di un circuito / castello / set di pietre girano su un pool di processi
  `spawn` caldo (avviato quando si apre il catalogo). Risultati bit-identici (BRep binario).
  Un crash di OpenCascade in un worker → nuovo pool e un secondo tentativo, poi un errore
  italiano pulito: il server non muore.
* **Anteprima**: ogni B-rep locale viene triangolata una sola volta (stesse tolleranze
  0,06 relativa / 0,18 rad, meshing OCC multi-thread) e le copie vengono solo spostate con
  numpy; una nuova chiamata `/cad/mesh` (ogni modifica della scena) non ritriangola nulla.
* **Interferenze** (`/cad/mesh` con `check_interference`, a ogni modifica della scena): per le
  parti da ricetta (`cad/interference_fast.py`) il filtro AABB usa il box locale in cache
  (8 spigoli trasformati, conservativo), la verifica esatta è un task del pool condiviso con
  chiave (ricetta A, ricetta B, posa relativa, gioco) + sale: spostare il gruppo intero o
  modificare altro non la ricalcola, ed è annullabile con avanzamento. Le parti dello stesso
  `mechanical_group` (giunti, tenoni nelle sedi) sono progettate per toccarsi: si segnala solo una
  compenetrazione oltre `group_tolerance` (0,5 mm³).
* `occ_fast.install()` (importando `forma.cad`) sostituisce `Shape._entities` di CadQuery:
  iterare i contenitori OCP da Python costa ~3 ms a ciclo, l'accesso indicizzato restituisce
  gli stessi elementi nello stesso ordine ~100× più in fretta (`Edges()/Faces()/Solids()`).

## Simula marcia (simulatore di marcia dei veicoli)

`POST /api/tracks/simulate` (`forma/cad/track/simulate.py`) fa correre il convoglio reale
sul circuito e controlla se si monta e se passa; `POST /api/tracks/fit` posa il mezzo di
testa su un solo pezzo ("Prova di montaggio", volume di interferenza B-rep esatto).

* **Contratto cinematico** (`sim_kinematics.py`): ricavato dalle parti B-rep del convoglio
  (assali/ruote → appoggi, quota di contatto, carreggiata; punti campionati della scocca;
  sonde ruota/guida). Le differenze per famiglia stanno in `families/<fid>_simkin.py`
  (ripartizione delle parti per carrozza, perni d'aggancio reali, tolleranze, profilo:
  gravità, attrito, lancio, catena, freni, limiti del gancio). I file dei veicoli non sono
  toccati; `coaster_kinematics.py` resta quello del generatore del coaster.
* **Linea** (`sim_space.Line`): la stessa terna T/U/L dei pezzi (sopraelevazione del coaster,
  banking delle auto, scivolo) composta con le pose di `plan_layout`.
* **Posa**: mezzo di testa su due appoggi (corda tra carrello anteriore e posteriore +
  correzione di beccheggio sulle ruote); i moduli pendono dal perno del precedente e
  appoggiano il carrello posteriore sulla linea (soluzione lungo il binario).
* **Controlli a ogni passo** (≤ 600 passi): angoli e gioco dei ganci (`aggancio`), sonde
  ruota/guida fuori sede (`scartamento`, `uscita dal binario`), luce sotto la scocca su
  dossi e avvallamenti (`sottoscocca`), carrozzeria contro i pezzi reali del circuito e
  tra carrozze (`ingombro`, hash spaziale sui triangoli della tassellazione condivisa con
  `/cad/mesh`, distanza esatta punto-triangolo), velocità per gravità con attrito, catena,
  stazione e freni, g verticali e laterali (`velocità`, distacco su giri della morte).
* **Uscita**: pose per carrozza (posizione + quaternione), angoli dei ganci, problemi
  raggruppati con posizione e pezzo, riepilogo, profilo quota/velocità/g, ricette dei
  veicoli e dei pezzi (meshate dal client con `/cad/mesh`).
* **Cache**: pezzi, sostegni, convoglio e mesh di collisione restano in memoria: una
  seconda simulazione dello stesso circuito costa solo la marcia (qualche secondo).
* **Interfaccia**: scheda «Simula marcia» del costruttore piste
  (`components/track/sim/`): animazione nella vista 3D principale (livello temporaneo) o
  nel pannello, play/pausa, ×0,25–×4, cursore, ciclo, camera libera/insegui/a bordo,
  zone rosse/gialle, angoli dei ganci dal vivo, profilo 2D, elenco problemi cliccabile.
* **Regole di compatibilità veicolo/pezzo**: l'hook `layout_issues(piece_ids, modules,
  vehicle=None)` riceve anche il veicolo (`dict(lead, module, modules)`; gli hook a due
  argomenti continuano a funzionare). Auto: niente rimorchi nel giro della morte e niente
  camion nel giro della morte (il fondo tocca l'anello di raggio 110 mm): errore
  «aggancio» nella simulazione e nota nel circuito. Coupé e monoposto passano rampe, salti
  e loop (`test_light_cars_run_ramps_jumps_and_the_loop`).
* **Veicoli senza flangia (scivoli)**: profilo `channel = dict(axis, limit)` → `_settle`
  in `simulate.py`: a ogni passo controllato il mezzo ruota rigidamente attorno all'asse del
  canale (si sposta di lato e risale la parete come un vero bagnante), partendo
  dall'angolo dinamico atan(g laterale / g normale) e, se tocca ancora, cercando l'angolo
  più vicino che libera (±70°); nelle curve chiuse può anche scivolare di lato (±1,5 mm) e
  imbardare (±2,5°) dentro la sezione rotonda. Tutti i veicoli percorrono tutti gli esempi
  senza errori (`test_every_lead_rides_every_example`: ciambella con 2 gommoncini, gommone
  da solo e con 2 gommoncini, materassino da solo e con 2 moduli). Il gommone a due posti è
  lungo 66 mm (`RAFT_A`), appoggi a b/√2; il materassino è curvato più stretto del canale
  (raggio RI − 3,5, gioco 1,2 mm sul fondo), con punta e coda rialzate.

## Tolleranze (fits)

Giochi per tipo di incastro (scorrevole, pressione, rotante, scatto, impilamento, sedi) con preset, materiale e ugello, e il «Provino tolleranze»: vedi [FITS.md](FITS.md).

## Verifica

```
cd backend
PYTHONPATH=. .venv/bin/python -m pytest -q tests/test_track_*.py   # simulatore: tests/test_track_simulate.py
PYTHONPATH=. .venv/bin/python ../scripts/track_preview.py /tmp/coaster.png --family coaster --all-pieces
```
