# Tolleranze di stampa condivise (Fits)

Un solo modello di gioco per tutti i kit stampabili (piste, castello, decori, fossato, percorso acquatico).
Sorgente: `backend/forma/domain/fits.py` (specchio TS in `frontend/src/lib/models/fits.ts`, test di parità in
`frontend/tests/fits.test.cjs` e `backend/tests/test_fits.py`).

Valori = gioco **per lato** in mm.

| tipo | uso | Stretto | Normale | Largo |
|---|---|---|---|---|
| `sliding` scorrevole | giunti puzzle/coda di rondine dei binari, code di rondine e incastri del castello, innesti dei tunnel | .15 | .25 | .35 |
| `press` a pressione | perni, spine, pioli, tasselli, filamento 1,75, cuscinetti | .05 | .10 | .18 |
| `loose` rotante | assi, ruote, cerniere, ponte levatoio, porte, ganci dei vagoni | .20 | .30 | .45 |
| `snap` a scatto | sfere di traino, clip, nervature a scatto | .12 | .20 | .30 |
| `stacking` impilamento | tenoni dei sostegni, bottoncini dei mattoni, tetti/livelli, pioli delle sezioni | .12 | .20 | .30 |
| `seat` sedi | LED, porte dei tubi, magneti, pannelli, cordoli, guarnizioni | .12 | .20 | .30 |
| `gasket` % compressione | O-ring e guarnizioni TPU | 25 | 25 | 20 |

Modificatori: PETG +.05 su tutto; ASA +.05 (press/snap +.03); TPU sliding/loose +.1, press/snap −.05,
stacking +.05; ugello 0,6 +.05. I valori sono limitati al campo di ogni tipo; ogni tipo è sovrascrivibile.

## Comandi

Tutti i comandi piste (`modular_track`, `track_support`, `track_vehicle`, `track_layout`) e castello
(`castle_brick`, `castle_structure`, `castle_layout`) hanno `fits: Fits | null`. `Project.fits` è il
predefinito del progetto (l'interfaccia lo usa per i gruppi senza tolleranze proprie).

- `fits = null` (o assente) → **geometria identica a prima**: ogni connettore usa il vecchio `clearance`
  (e le sue costanti storiche). Le chiavi di cache dei comandi legacy non cambiano.
- Circuiti e castelli propagano `fits` a pezzi, sostegni, veicoli e strutture; una struttura con le sue
  `fits` le conserva.
- Il simulatore di marcia usa ancora il `clearance` singolo.

## Provino tolleranze

Comando `fit_coupon` (`kit`: `general` | `track` (+ `family`) | `castle`, `steps` default
−0,1…+0,1, `bed` 180): barre con i connettori veri a 5 giochi incisi + chiavi. Va sul piatto da 180 mm e si
genera in 5–20 s. Si stampa, si prova ogni chiave e si imposta il valore della cella giusta in «Tolleranze».
