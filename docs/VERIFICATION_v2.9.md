# Verifica v2.9 — Curved Iris Designer

## Risultati

- `tests/test_curved_iris.py tests/test_timing_iris.py`: 16 passed in 99.48s (8 nuovi e 8 precedenti, prima dei due test aggiuntivi).
- `tests/test_curved_iris.py -k 'structured_proposal or profiles_not_all_close'`: 2 passed in 5.99s. Totale 18 test distinti, 10 nuovi. Non è una regressione integrale.
- 52 componenti Svelte compilati individualmente, 0 errori e 0 warning del compilatore; non equivale a type checking/build completa.
- I test utilizzano CadQuery/OpenCascade, Shapely e Pydantic reali. SQLModel non disponibile: shim temporaneo Pydantic esterno, non incluso nel pacchetto.
- Verificate creazione/copia indipendente di classi Python, aggiornamento della corsa, calcolo curva senza modificare la scena, comando strutturato dell'assistente identico al servizio diretto, mantenimento del default classico, rifiuto di profili infeasibili.
- Rendering delle geometrie B-rep e 28 STL + 28 STEP separati esportati in coordinate locali, cinque progetti JSON con posa assemblata. I file non sono stati stampati fisicamente.

## Esempio: iride Ø80, luce nominale Ø40, 6 lamelle

| Corsa | Area proiettata stimata mm² | Coppie B-rep controllate | Interferenze rilevate |
|---|---:|---:|---:|
| 0% | 1256.58 | 66 | 0 |
| 25% | 842.35 | 71 | 0 |
| 50% | 436.13 | 59 | 0 |
| 75% | 108.05 | 57 | 0 |
| 100% | 0.00 | 58 | 0 |

Il controllo è risultato completo per le cinque pose. I dischi dei perni attuatori sono contenuti nelle asole in quelle pose. Il profilo classico lascia circa 751,18 mm² a fine corsa; quello curvo dell'esempio ha area proiettata stimata zero. A parità di diametri e corsa, la variante a quattro lamelle lascia circa 151 mm², a cinque circa 46 mm². Il profilo è una sagoma poligonale ottimizzata, non una spline esatta. La proiezione ignora i fori delle lamelle; non certifica tenuta ottica o montabilità.

## Limiti

Il controllo geometrico del moto è campionato, non continuo e non è un solver di contatto, attrito o carico. Non sono verificate stampa fisica, ritenzione dei perni e montaggio; la pila assiale è spessa. Non tutte le configurazioni si chiudono. La regressione integrale, SQLModel reale, build SvelteKit completa, type checking, browser e provider LLM effettivi non sono stati verificati. Vite senza fine, cinghia effettivamente dentata, nuovi mozzi, animazione e ottimizzazione elettronica volumetrica restano da sviluppare.
