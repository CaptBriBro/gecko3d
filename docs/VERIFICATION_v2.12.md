# Forma Maker Studio v2.12 — verifica riproducibile

Incremento: pose rigide XYZ per moduli autonomi e carrier completi, anteprima statica mista CAD/ECAD. Base di partenza: archivio v2.11. Le funzioni meccaniche precedenti sono conservate, non rivendicate come nuovamente validate.

## Prove eseguite

- Pytest finale: `pytest -q tests/test_spatial_package.py tests/test_placement.py tests/test_layout.py tests/test_assistant.py tests/test_schematic_manufacturing.py` → **31 passed in 7.87s** (7 nuovi + 24 regressione mirata). Verifica con CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito esclusivamente nel percorso di test con `from pydantic import BaseModel as SQLModel`. Nessuno shim distribuito nel progetto.
- Posa rigida: distanze, volume e centro preservati con rotazioni arbitrarie; trasformazioni coordinate di carrier, componenti, piste locali e porte; rifiuto di chiavi inesistenti, unità bloccate, angoli fuori limite e NaN. Serializzazione JSON e reset verificati. Controllo positivo di sovrapposizione con CAD. Guardie per layout, case e fabbricazione. Equivalenza del servizio diretto, Python e comando LLM strutturato.
- Script `examples/spatial-package-demo/example.py` eseguito nel processo `CadService.script` sul `planar-project.json`: 6 oggetti CAD finali, nessuna sovrapposizione elettronica rilevata, una rete inter-unità irrisolta. Console senza repository STEP: fallback a ingombri.
- Compilazione individuale locale del compilatore Svelte: 53 componenti, 0 errori e 0 avvisi Svelte. TypeScript strict sui modelli `project.ts`, `design.ts`, `assistant.ts`: uscita 0. Non è una build SvelteKit completa né un test browser.
- Demo `render.py`: tre progetti JSON, immagini renderizzate dalle mesh effettive del servizio; 4 solidi CAD validi esportati ciascuno in STEP e STL (piastra, flangia, due appoggi manuali). Le due geometrie di riferimento del motore e dell'albero sono escluse. L'elettronica non è inserita nei CAD esportabili.

## Risultati dell'esempio sintetico

| Posa | Ingombro sensore XYZ mm | Coppie candidate con B-rep verificate | Sovrapposizione rilevata |
|---|---|---:|---|
| Planare | 26 × 34 × 5 | 0 | Nessuna |
| Verticale 90° | 26 × 5 × 34 | 2 | Nessuna |
| Batteria spostata | 26 × 5 × 34 | 3 | 910 mm³ di ingombri sovrapposti |

Il controllo elimina le coppie disgiunte via bounding box prima delle operazioni booleane. I volumi sono riferiti agli ingombri conservativi, non alla reale forma delle schede. L'area in pianta del solo sensore passa da 884 a 130 mm²; il telaio non è stato ridimensionato e non è stata svolta un'ottimizzazione volumetrica globale. Il report JSON contiene le pose e le coordinate. La posizione del connettore è sintetica, non verificata; nella posa verticale punta verso il basso, quindi occorre controllare l'accessibilità.

## Limiti non risolti

- Regressione integrale, SQLModel reale, API/persistenza, build completa, browser e provider LLM live non verificati in questo incremento. Non sono state eseguite prove fisiche.
- Rotazione statica, non motion solver. Nessun controllo di montabilità, accesso, raggi dei cavi, keepout, resistenza, dissipazione o mating dei connettori. STEP visualizzato quando disponibile nel server; anche in questo caso il controllo elettronico resta conservativo per ingombri.
- Le pose attive sospendono layout/ottimizzatore planare, generazione case e fabbricazione. Le reti inter-unità sono esplicitamente non instradate. Non si modificano i solidi CAD già esistenti, inclusi eventuali case da rivalutare prima della stampa. Rimuovere tutte le pose per ripristinare il flusso planare; gli appoggi manuali restano.
- Telaio e supporti sono un esempio manuale, non un generatore automatico di fissaggi. Restano aperti anche corona coniugata della vite senza fine, accoppiamento cinghia-pulegge, telaio comune servo-iride e libreria motori commerciali.
