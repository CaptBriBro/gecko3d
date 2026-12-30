# Terrari componibili

Menù **Terrari e formicai**. Un terrario è una pila di pezzi: ognuno può stare sopra un altro, di fianco, o a terra.

## Uso

| Voce | A cosa serve |
| --- | --- |
| Costruisci un terrario passo passo | Percorso in 6 passi: modello, telaio e giunti, pezzi e piani, finestre, luci e sensori, distinta |
| Componi un terrario | Stesse funzioni in un pannello unico |
| Un pezzo solo | Apre l'editor con un solo pezzo, a cui aggiungerne altri |
| Vano con vaschetta estraibile | Apre un vano già pronto con la vaschetta sulle guide |
| Metti dentro un pezzo già fatto | Porta pezzi, gruppi e modelli GLB a contatto con fondo, piani, pareti e soffitto |
| Distinta con disegni e giunti | L'elenco dei pezzi del terrario in scena, ognuno con il suo disegno quotato |

L'anteprima mostra subito la vista frontale, poi il 3D esatto. Con «Live» spento il 3D si aggiorna a richiesta.
Il cursore «Apri cassetti e finestre» serve solo per guardare: nella scena il terrario entra sempre chiuso.
Un pezzo aggiunto sopra un altro si inserisce fra i due; spostandolo su o giù prende le misure del nuovo posto.
«↶» annulla, «⟲» ricomincia; cambiando strumento il lavoro resta finché l'app è aperta.
Un secondo terrario viene messo di fianco a ciò che è già in scena.
Un terrario già in scena si riapre con **Modifica**: si aggiorna restando dov'è.

### Distinta con i disegni

Clicca una riga della distinta: si apre il disegno del pezzo con le viste quotate e, sotto, la tabella dei giunti (che cosa, con quale pezzo, posizione, larghezza, altezza, profondità o diametro).
I pezzi uguali di misura ma con lavorazioni diverse hanno schede separate (A, B, …). Si può stampare, oppure scaricare in HTML e in CSV.
Funziona anche dopo, dalla scena: pulsante **Distinta** sul gruppo, «Misure e giunti di questo pezzo…» con il tasto destro, oppure dal menù. La distinta si ricalcola dalla ricetta salvata nel gruppo.
I tagli meno profondi di 0,6 mm (i giochi) non sono elencati.

### Telaio stampato in 3D

Con il materiale «Stampa 3D» compare la misura della stampante: montanti e traversi troppo lunghi vengono divisi e uniti con spine. I pezzi di legno restano interi.

### Pezzi

- **Base con cassettiera**: fino a 6 × 6 cassetti estraibili, uniti a dita, coda di rondine, battuta o testa a testa.
- **Vano terrario**: ogni lato si sceglie da solo (vedi sotto); frontalino, fino a 6 piani interni anche parziali, vaschetta estraibile.
- **Vano elettronica**: piastra forata, ventole, passacavi, feritoie.
- **Coperchio** e **supporto con gambe**, con ripiano basso per tanica, pompa o termostato.
- **Piedini** regolabili, in gomma o ruote, sotto qualunque pezzo che poggia a terra.

### Chiusure dei lati

Vetro, plexiglas, legno, rete, doghe o vuoto; oppure apribile: anta singola, doppia o scorrevole. Sopra e sotto solo chiusure fisse.

- **Ante**: vetro, plexiglas, legno o rete (la rete solo in ante con telaio); la parte bassa può essere di un altro materiale. Cerniere e pomello si possono mostrare.
- **Fascia fissa** (solo vano terrario): una striscia sopra o sotto la chiusura, per esempio rete sopra le ante.

### Vaschetta estraibile

È una vaschetta comprata: si danno le misure esterne, bordo compreso (0 = la più grande che entra). Il bordo scorre su due guide di legno.
Con «Guide: sul fondo» scorre invece su due pattini avvitati al fondo, con le sponde e un fermo dietro: va bene per le ciotole piccole, anche senza un bordo largo.
Quando si aggiunge la vaschetta, l'app adatta da sola il lato di uscita (anta a battente, via il frontalino) e dice che cosa ha cambiato.
Il lato di uscita deve essere vuoto o con un'anta a battente, senza frontalino né fascia bassa. Se la vaschetta è larga quasi quanto il vano, l'app avvisa che l'anta va aperta a 180°.

### Telaio

Materiali: abete, pino, faggio, rovere, multistrato, profilo di alluminio con cave, stampa 3D.
Giunti: tenone e mortasa, spine, mezzo legno, testa a testa con viti, angolari. L'alluminio accetta solo gli angolari.
Sezione, lunghezze, diametri, quantità e giochi sono regolabili; un pezzo può avere un telaio suo.
Le spine di centraggio fra un pezzo e l'altro non sono incollate: i pezzi si sollevano.

### Luci, sensori, elettronica

Neon e tubi LED, UVB, strisce e barre LED, faretti; temperatura, umidità, terreno, luce, telecamera; scheda ESP32, relè, alimentatore, display; termoigrometro; tappetino, lampada in ceramica, pannello radiante, termostato a 1 o 4 canali, pannello isolante; pompa, ugelli, tanica, filtro.
Il **raccordo per tubo da roditori** attraversa una parete fissa: si stampa con il suo anello di fermo; la misura è il diametro interno.
Si fissano a soffitto, pareti fisse, fondo o piani, con foro per il cavo quando il pannello è di legno.

### Agganciare i propri pezzi

Scegli pezzo, superficie e uno dei nove punti. «Solo contatto» non lo sposta di lato. Se il pezzo è più grande dello spazio compare un avviso.
Contano gli ingombri: un modello irregolare tocca con il suo punto più basso. I terrari ruotati non offrono superfici.
Trascinando con «Snap 3D» acceso, a meno di 12 mm da una superficie il pezzo va a contatto da solo.

## Limiti

- Una finestra scorrevole occupa quasi tutto il montante da 30 mm: su quel lato non restano sostegni per piani, cassetti o barre delle luci. L'app usa gli altri lati o spiega cosa cambiare.
- Le misure di luci, sensori e schede sono **indicative**: vanno verificate sul prodotto comprato. Non sono collegate allo schema elettrico.
- Il peso è una stima dai volumi e da densità medie; vaschetta, piedini e accessori sono esclusi.
- I tubi dell'acqua e i cavi non sono disegnati. Le guide non hanno fermo: oltre metà corsa la vaschetta va sorretta.
- Non si calcolano portata, resistenza, tenuta all'acqua, sicurezza elettrica (umidità, distanza dalle lampade) né idoneità per una specie.
- Vetri, reti e accessori sono riferimenti da comprare: non entrano fra i pezzi da stampare.
- Massimo 300 pezzi per terrario e 400 oggetti per scena.

## Per chi sviluppa

- `backend/forma/domain/terrarium.py`: il comando e i suoi limiti.
- `backend/forma/cad/terrarium/`: i costruttori producono `Piece` (dati puri), usati da `plan` senza CAD; `solids.py` li trasforma in solidi. Per un pezzo, pannello, giunto o accessorio nuovo si aggiunge una classe o una voce al registro relativo: il catalogo lo porta all'interfaccia.
- `GET /api/terrarium/catalog`, `POST /api/terrarium/plan`; i solidi passano dal comando meccanico `terrarium`.
- `frontend/src/lib/editor/terrariumPlan.ts` (operazioni sulla pila), `terrariumDesign.svelte.ts` (stato e anteprima), `surfaceSnap.ts` (aggancio); pannelli in `components/terrarium/`, comuni a guida ed editor.
- Le superfici d'appoggio arrivano dal backend (`snap_faces`): qualsiasi altro kit può dichiararle.
- I pezzi già in scena si rigenerano per posizione nell'elenco: ogni opzione nuova parte spenta e non cambia l'ordine dei pezzi esistenti.
- Test: `backend/tests/test_terrarium.py`, `backend/tests/test_terrarium_parts.py`, `frontend/tests/terrarium.test.cjs`.
