# Revisione e verifiche — v2.19.0-dev.8

## Modifiche
- `NestSettings`, `NestKernel`: modalità maze, offset alternato e quote nominali esatte, controlli di lista e geometria, verifica B-rep delle aperture interne.
- `AssemblyClassService`: la lista di larghezze non entra nei valori scalari; rigenerazione con ID invariati nel percorso testato.
- Modello TS e wizard: campi individuali, somma delle quote, ridistribuzione e protezione contro un JSON errato che altrimenti avrebbe lasciato la vecchia bozza applicabile. Componenti Svelte non compilati.
- Compatibilità: caricamento del progetto storico `examples/modular-nest-demo/pair.json`, update di una classe senza cambio degli ID, default straight.

## Test effettivi
- `backend/tests/test_nest_maze.py` + `test_modular_nest.py`: 25 passati in 48,85 s (11 nuovi + 14 legacy). Prima esecuzione: 24 passati e un errore nella fixture che inizializzava Bridge senza gli oggetti; fixture corretta e intera suite rieseguita. Nessuna modifica alle protezioni per far passare il test.
- `backend/tests/test_access.py`, `test_box_closures.py`, `test_assembly_classes.py`: 27 passati in 43,06 s (suite distinta).
- `tsc` mirato su modelli assembly/mechanical e client API: exit 0. `npm run check`: fallito per `svelte-kit: not found`. Non è stata certificata la compilazione Svelte.
- Demo: 8 STL e 8 STEP, tutti gli STEP reimportati e validi con volume concordante a 1e-5 mm³; due moduli accoppiati in cinque pose, offset (111,25;5;0) mm. Render da STL.
- Test effettuati con CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito da shim Pydantic solo nell'ambiente isolato. Non è incluso lo shim nella distribuzione. Non certificati DB reale, API HTTP, intera regressione, browser, sicurezza della console Python, prestazioni o verifica fisica/animali vivi.

## Limiti e scelte
Camere rettilinee in serie, non percorsi liberi a grafo o camere organiche; quote individuali X nominali, profondità e altezza comuni. Liste immutabili come parametri scalari delle istanze; aggiornare la ricetta per ridefinirle. Innesti opposti X, nessun vincolo di riallineamento persistente; ventilazione, idratazione, tenuta e anti-fuga da verificare. Review mirata, non audit esaustivo. Vedi `NEST_MAZE.md`.
