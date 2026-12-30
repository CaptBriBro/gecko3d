# Verifiche v2.19.0-dev.9 — Modular Nest XY

- 25 test legacy `test_modular_nest.py test_nest_maze.py` superati (45,61 s).
- 7 test nuovi `test_nest_grid.py` superati (51,77 s, prima dell'aggiunta del guardrail di budget); ulteriore test dedicato al limite di 80 feature superato (2,58 s), per un totale di 33 casi distinti. Le sessioni non costituiscono regressione integrale; i 32 casi precedenti non sono stati rieseguiti dopo il solo guardrail.
- CadQuery/OpenCascade reali; shim SQLModel in `/tmp/forma218shim` solo ambiente di test, non incluso nello ZIP. Test API HTTP e persistenza reale non eseguiti.
- Esempio Python OOP: due moduli, accoppiamento Y a (-2,87.25,0), 11 STL e 11 STEP esportati; ciascuno STEP reimportato, valido e volume concordante entro 1e-5 mm³. Immagini dal mesh STL effettivo.
- `tsc` mirato su modelli e client API: exit 0. `npm run check` frontend: fallisce prima di compilare perché manca `svelte-kit`. Nessuna verifica runtime del nuovo pannello Svelte.

## Revisione
Riutilizzato NestKernel con trasformazione degli assi per le porte Y, senza duplicare i servizi. Controllo conservativo degli ingombri delle porte, delle guide e delle sedi vite, controllo di apertura B-rep e corsa campionata. Corretto l'ordine dei tagli delle viti in modalità griglia: dopo le aggiunte delle paratie, per non riempire un foro con una parete. Liste non scalari escluse coerentemente dai valori di istanza nel servizio assembly e nel frontend. Preservate ricette legacy e ruoli delle parti. Gestito limite di timeline prima di costruire il corpo.

## Residui
Contorni solo ortogonali su griglia a divisioni non uniformi, non un editor CAD libero; un passaggio per tratto; possibilità di camere isolate con override. Interfacce con dimensioni comuni, offset e presenza indipendenti. Nessuna rete persistente o correzione automatica delle posizioni. Collaudo fisico, tenuta, ventilazione e anti-fuga non eseguiti. Restano aperti regressione integrale, sicurezza console Python, build/browser e SQLModel reale. Revisione mirata, non audit esaustivo.
