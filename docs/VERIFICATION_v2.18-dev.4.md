# Forma Maker Studio v2.18.0-dev.4 — verifica e revisione mirata

## Risultati eseguiti
- 67 test superati in 6,25 s: `test_sketch_update.py`, `test_sketch_constraints.py`, `test_advanced_cad.py`, `test_parametric.py`, `test_cad.py`. Sono test mirati, non una regressione integrale. CadQuery/OpenCascade reali; SQLModel sostituito esclusivamente da shim Pydantic esterno alla distribuzione. Il precedente tentativo di regressione estesa non è terminato e non è contato.
- `tsc --noEmit` su modelli parametric/mechanical e client API: exit 0. Non comprende la compilazione Svelte o il browser. Dipendenze frontend non installate.
- Due configurazioni reali esportate STEP e STL, progetto JSON, misure numeriche, script riproducibile: `examples/associative-sketch-demo`. ID corpo e riferimento mantenuti; larghezza 10→20 mm; profondità 5 mm; altezza 2 mm; foro raggio 0,5 mm; volume 98,4292036732→198,4292036732 mm³. Il centro del foro segue la faccia da X=5 a X=10 mm.

## Funzionalità
- Recuperata dev.3: nove tipi di vincoli per poligono chiuso; DOF locali da Jacobiano, rifiuto incompatibilità, profilo serializzato, pannello Sketch.
- dev.4: comando condiviso `sketch_update`, API e Python; validazione scena prima della pubblicazione in memoria, preservazione ID; rimozione vincoli senza perdita della forma risolta.
- Estrusioni orientate con riferimento planare relativo (normale, direzione U, frazioni del bounding box). Riutilizzo FaceKernel. Non è un sistema generale di topological naming. Misura planare read-only, coppie limitate a 10.000. Pannelli UI con anteprima e controllo snapshot, da compilare e provare.

## Revisione del codice precedente
| Area | Esito |
|---|---|
| Advanced CAD e sketch | Protezioni condivise contro editing diretto di corpi gestiti, riferimenti elettronici, giunzioni, classi e sorgenti di sezioni; test di rifiuto. |
| Modifica quote | Precedentemente risolveva solo il profilo; nuovo percorso ricostruisce i solidi prima di pubblicare. |
| Timeline GUI | La modifica dei vincoli base usa il servizio condiviso; altri percorsi generici restano da consolidare. |
| Esportazione e dipendenze spaziali | Stato obsoleto non bloccato su tutti i percorsi; rimane aperto. |
| Console Python | Exec con privilegi del processo; timeout non equivale a sandbox. Critico, non esporre come servizio pubblico. |
| SQLModel e persistenza | Non verificati. |
| Frontend | Modelli/client verificati da tsc; build SvelteKit, typecheck Svelte e browser non verificati. |

## Limiti e prossimi passi
- Solver solo su segmenti di un poligono chiuso; niente tangenze, archi, coincidenze fra entità indipendenti o vincoli fra corpi. DOF/rango locale; non dimostra l'unicità della soluzione.
- Riferimenti a facce planari conservativi per estrusione; non applicabili a ogni altra feature e non robusti a modifiche topologiche arbitrarie. La faccia potrebbe diventare irrisolvibile.
- Le misure angolari non sono ancora misure tra spigoli o superfici curve; gli indici sono transitori.
- La validazione CAD in memoria non certifica transazioni DB, collisioni fisiche o qualità di stampa. Regressione completa, test API e di persistenza, build, browser, deployment e isolamento rimangono gate della beta.
- Non attribuire percentuali SAL automatiche al numero dei test. La v2.18 resta una release di sviluppo.

Ripetere con dipendenze reali: `cd backend && python -m pytest -q`; `cd ../frontend && npm install && npm run check && npm run build`.
