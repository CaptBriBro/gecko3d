# Verifica v2.8 — Timing & Iris Motion

## Risultati realmente ottenuti

- `tests/test_timing_iris.py`: 8 passed in 38.81s.
- `tests/test_shaft_motion.py tests/test_drives.py tests/test_mechanical.py`: 32 passed in 57.15s. Totale 40 test distinti; non è una regressione integrale.
- SQLModel non disponibile nell'ambiente: per i test di dominio è stato usato un modulo esterno temporaneo `from pydantic import BaseModel as SQLModel`. Non è incluso nello ZIP. CadQuery/OpenCascade, Shapely e Pydantic sono reali.
- Compilazione individuale con compilatore Svelte già disponibile: 52 componenti, 0 errori e 0 warning; non equivale a type checking o build SvelteKit completa.
- `examples/timing-iris-demo/example.py` eseguito nel Bridge Python: 33 oggetti, 28 pezzi iride con actuation=1, due pulegge, riferimento cinghia, vite e madrevite.
- Esempi: 32 STL e 32 STEP, 5 progetti JSON (tre pose iride, trasmissione, vite), tre rendering da mesh B-rep e report JSON. I 28 solidi dell'iride esportati nella posa nominale iniziale; ciascun file può essere orientato nel slicer. Nessuna cinghia esportata.

## Iride

| Corsa | Area libera proiettata stimata (mm²) | Coppie B-rep controllate | Interferenze segnalate |
|---|---:|---:|---:|
| 0 | 1256.58 | 56 | 0 |
| 0.5 | 1256.58 | 58 | 0 |
| 1 | 751.18 | 58 | 0 |

Il controllo di tutte le coppie candidate è risultato completo nelle tre pose. I dischi dei perni attuatori sono contenuti nelle asole in quelle pose. Riduzione di area 40,22%; NON chiusura completa. La traiettoria è prescritta, non una simulazione del contatto, né controllo continuo. L'area è una stima planare conservativa della luce assiale, non diametro equivalente garantito.

## Trasmissioni

Pulegge Z20/Z24, passo nominale 3 mm, interasse 45 mm; lunghezza primitiva teorica 156,08 mm, circa 52,03 passi. Profilo generico non GT2/HTD; cinghia solo inviluppo non esportabile. I controlli nominali non validano fase, carico, tensione o compatibilità con componenti commerciali. Vite/madrevite a profilo trapezoidale non normalizzato, passo 3 mm, corsa 1,5 mm verificata nel test. Resta la limitazione delle booleane OCC dei filetti: assenza di intersezione rilevata non garantisce accoppiamento. Controlli locali campionati.

## Non verificato

Build frontend completa, type checking TypeScript, browser, persistenza SQLModel reale, chiamate LLM reali, regressione integrale, montaggio e stampa fisici. Le nuove funzioni condividono il dispatcher esistente; equivalenza Python/proposta strutturata verificata per pulegge. Vite senza fine, cinghia con dentatura effettiva, chiusura completa dell'iride, solver di contatto, animazione continua e nuovi mozzi non sviluppati in questo incremento. Le vecchie definizioni di classe possono richiedere ricreazione per esporre i nuovi parametri.
