# Revisione e verifiche — v2.19.0-dev.11

Base: archivio completo v2.19-dev.10. Intervento mirato: `domain/nest.py`, `cad/nest.py`, nuovo `cad/nest_paths.py`, `services/assembly_classes.py`, modelli frontend, wizard e nuovo editor. Le altre ricette mantengono i loro percorsi. Aggiunte 13 prove specifiche in `tests/test_nest_paths.py`.

## Risultati realmente eseguiti
- Sessione finale: **62 passed in 134.72s**, incluse le 13 prove nuove e 49 regressioni dei file `test_nest_grid.py`, `test_nest_maze.py`, `test_nest_fasteners.py`, `test_rounded_boxes.py`, `test_modular_nest.py`. La sessione isolata di 13 prove (11.25s) è un sottoinsieme, non sommata.
- CadQuery/OpenCascade reali; SQLModel non disponibile: shim Pydantic isolato (`/tmp/forma218shim`), non incluso nel pacchetto di produzione. Non certifica la persistenza SQLModel.
- Controlli mirati TypeScript di modelli/client API e dello script di `NestPathEditor` con stub delle rune Svelte: passati. Non equivalgono alla compilazione dei template. `npm run check` fallisce perché `svelte-kit` non è disponibile. Nessun test browser.
- Esempio `curved-nest-demo`: 5 STL e 5 STEP, tutti gli STEP reimportati, validi e con differenza di volume inferiore a 1e-4 mm³. Le viste derivano dagli STL e dalla loro intersezione col piano Z=5 mm. Nessuna prova fisica.

## Revisione
- Durante i test volumetrici, il margine di tolleranza verticale dei tagli erodeva 0,02 mm di pavimento. Il nuovo generatore parte ora esattamente da Z=floor, mantenendo la sovrapposizione solo durante l'aggiunta delle pareti. Il confronto volumetrico analitico verifica arco positivo/negativo e linea con ingressi multipli.
- Rifiuto di archi degeneri, raggio insufficiente rispetto allo spessore, pareti fuori guscio, ingressi troppo vicini, troppo alti o fuori parete, tagli della parete esterna e conflitti con altre paratie. Schema tipizzato e test di rigenerazione OOP con raggi indipendenti e ID invariati.
- Tutte le pareti vengono aggiunte prima dei tagli; verifica finale dei testimoni geometrici. Controllo conservativo: il nuovo taglio non può invadere un'altra paratia anche se sarebbe possibile progettare un incrocio più complesso.
- `path_walls` non compare nelle quote scalari OOP; le ricette sono serializzabili. Non sono state introdotte formule arbitrarie o nuova esecuzione Python.
- Il pannello numerico non è un editor libero a trascinamento e la sua vista è illustrativa. Le liste rimangono legate alla definizione OOP. Non viene verificata l'accessibilità globale delle camere, né la tenuta anti-fuga. I tagli delle ricette legacy non sono stati modificati da questa correzione.

## Debito aperto
Build SvelteKit e browser, regressione integrale, SQLModel reale e API HTTP, console Python non isolata, prova fisica dei fissaggi/innesti e ventilazione/idratazione. Prossimo incremento consigliato: layout di camere con profondità individuali e collegamenti persistenti fra moduli (oppure integrazione idratazione e sensori), mantenendo la roadmap v2.19–v3.0.
