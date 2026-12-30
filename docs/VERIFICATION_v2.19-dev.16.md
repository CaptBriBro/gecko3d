# Verifiche e revisione mirata — v2.19-dev.16

- Nuovi test: 15 superati in 5,87 s (`test_nest_connector.py`), profili esatti/volume, accoppiamento X/Y con box diversi e disassati, due chiavi e tunnel centrale, incompatibilità, OOP e bridge Python. Regressione separata: 37 test superati in 43,78 s (`test_nest_accessories.py`, `test_tower_nest.py`, `test_modular_nest.py`).
- Esempio `removable-key-demo`: 10 STL + 10 STEP reimportati; ciascun volume concorda entro 0,0001 mm³; intersezione massima misurata fra i dieci solidi assemblati = 0 mm³. Chiave 1182 mm³; posizione modulo B X=110,25 mm; offset chiavi Y=±33 mm.
- Revisione del codice: rimossa l'esclusione indiscriminata di guide femmina su lati con tunnel mantenendo la riserva geometrica; maschi solidali ancora esclusi. Rifiutate guide non complementari, quote/giochi incompatibili e tunnel disallineati. Verifica finale e campionamento separati (cinque pose di accostamento, nove di inserimento per chiave). Validazione volume B-rep, non un'analisi di contatto o resistenza.
- TypeScript mirato dei modelli, API e helper spline: exit 0. `npm run check` non completato: `svelte-kit: not found`. GUI e browser non verificati. SQLModel non disponibile; test eseguiti con shim isolato Pydantic (`SQLModel=BaseModel`), kernel CadQuery 2.8.0/OpenCascade reale. Nessuna verifica DB o HTTP integrale, nessuna prova LLM reale.
- Limiti: inserimento dal basso, nessun fermo assiale o maniglia, nessun solver continuo; rettangolare non trattiene separazione trasversale; nessuna rete persistente nuova. Non utilizzabile come certificazione fisica/anti-fuga. Nessuna prova per animali vivi. Revisione mirata, non audit esaustivo.
- Prossime fasi e criteri: `NEXT_PHASES_v2.19-dev.16.md`. Consegna integrale con sorgenti e storico.

Consegna dev.16: 1798 file complessivi, tutti i 1763 percorsi della dev.15 conservati; esclusi cache e bytecode generati.
