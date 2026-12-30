# Verifiche e revisione mirata — v2.19-dev.14

- 15 test finali completati in 6,17 s (`tests/test_nest_levels.py`): volumi per quattro rampe e gradino, vincoli e interferenze, roundtrip OOP con cornice, ricetta vuota equivalente e luce sotto pannello.
- Regressione estesa: interrotta al limite di esecuzione dopo 18 esiti positivi visibili, non certificata. Non sommare con i test conclusi.
- Demo: sei STL e sei STEP; log e results.json attestano le sei reimportazioni valide con volumi concordanti. Il comando demo ha raggiunto il limite subito dopo l'ultimo esito; tutti i dodici file e risultati sono presenti.
- TypeScript mirato modelli e client API: comando concluso senza errori. Nessuna build SvelteKit completa; eseguibile assente. UI non verificata nel browser.
- CadQuery/OpenCascade reali; shim SQLModel nei test, non verifica del database.

## Revisione
Riutilizzata la timeline esistente. Nuova lista esclusa dalle quote scalari assembly. Rispetto degli ingombri delle porticine, delle aperture e dei fissaggi, controlli B-rep prima dell'aggiunta e feature budget prima della ricostruzione. Il modello non certifica l'accessibilità degli animali; zone rettangolari, nessun collegamento rialzato tra camere, nessuna prova fisica. Rimangono i problemi storici: sicurezza Python, DB reale, API HTTP, regressione integrale e browser. Non è un audit esaustivo.
