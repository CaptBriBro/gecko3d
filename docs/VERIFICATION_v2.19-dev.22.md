# Verifica mirata del codice — Forma Maker Studio v2.19.0-dev.22

6 dicembre 2026. Base: archivio completo v2.19-dev.21 (2.201 percorsi). Revisione mirata, non audit completo.

## Sessioni effettivamente concluse

- Suite finale `tests/test_persistent_xyz.py`: **9/9**, 65,47 s (log `VERIFICATION_v2.19-dev.22-tests.txt`), sul codice con modalità rail/key/vertical, liste e validazione nominale. Include catena Z, rigenerazione X/Y chiavi, box–torre, box–arena, copia e override lista, rollback, ciclo, porta occupata, serializzazione, istanza legacy e transazione, manomissione offset e ricarica.
- Sessione di regressione precedente alla validazione nominale finale e alla modalità chiave: **50/50**, 150,16 s (`test_nest_network.py`, `test_assembly_classes.py`, `test_parameter_links.py`, `test_xyz_ports.py`). Non è una regressione finale completa. Sessioni successive non cumulabili se contengono test comuni.
- Una sessione intermedia di 9 test ha avuto 8 esiti positivi e un fallimento nella regex del messaggio di errore (il backend ha rifiutato correttamente la posa incoerente con messaggio più specifico). Uniformato il prefisso del messaggio e ripetuti tutti i 9 test con esito positivo. Un primo comando di regressione aveva indicato un nome di file inesistente e non ha eseguito test; il comando corretto è la sessione da 50 test.
- CadQuery/OpenCascade reali; SQLModel non disponibile. Nei test isolati è stato utilizzato uno shim locale `SQLModel=BaseModel` di Pydantic, non incluso nel progetto e non valido per persistenza reale. Nessuna prova fisica.

## Esempio CAD

`examples/persistent-xyz-demo/generate.py` genera box + arena + torre e un raccordo gestito, quindi cambia larghezza box 100→110, altezza 30→38 e attacco X 12→16. Arena X 110,25→115,25; torre X −12→−8, Z 35→43. I 14 ID restano identici. Due stati con 14 solidi ciascuno, 28 STEP reimportati e 28 STL, compenetrazione massima misurata 0 mm³ in entrambi. Ogni STEP valido, un solido e differenza di volume relativa < 1e-5. File STL in posa nominale, non preparati per stampa. Le PNG derivano dalle mesh; tubo/lastre opachi o nascosti nelle viste di dettaglio. I sostegni strutturali della torre non sono inclusi. Ricaricamento dei due JSON riuscito anche dopo l'irrobustimento della validazione nominale.

## Revisione e decisioni

| Controllo | Esito / limiti |
|---|---|
| Riuso motore legacy | `NestMate` mantenuto; `ModuleMate` separato; planner CAD riutilizzati |
| Identificativi | Raccordo UUID da istanza, chiavi da istanza/indice/ruolo; parti stabili se struttura/ordine invariati |
| Sovrascrittura manuale | Impronte dei gruppi controllate nel servizio, dipendenze esterne rifiutate prima di rigenerare/rilasciare |
| Geometria | Verifica nominale in ricarica, verifica B-rep campionata per relazione creata/modificata, confronto finale fra istanze partecipanti; non sweep globale o collisioni contro ogni oggetto esterno |
| Rete | Una relazione in ingresso per figlio; 12 istanze collegate; assi positivi, porte occupate; cicli rifiutati |
| Liste | Generatori accettano override JSON completi; schemi per famiglia applicati; link/formule numerici. Non tutti i generatori o combinazioni delle liste testati singolarmente |
| Transazioni | Rollback in memoria; nessuna persistenza atomica DB certificata |
| Chiavi | Planner limitato ai formicai; prove dedicate su due chiavi semplici X/Y; varianti con fermi avanzati riusano il planner ma non sono state ritestate come rete persistente |
| Raccordo | Specifica esplicita, non auto-adattata al diametro; scollegare/rifare il mate per cambiarla; indici relativi alla lista di faccia |
| TypeScript | Controllo mirato dei modelli, client API e file di supporto superato; GUI Svelte non compilata |
| SvelteKit/Vite | check/build bloccati per dipendenze/eseguibili assenti; browser non testato |
| Migrazioni classe | Figlio con ModuleMate deve essere scollegato prima della migrazione |
| Rotazioni | Non introdotto solver generale; rimangono i precedenti giunti rotazionali terminali, incompatibili con i nuovi mate |

Residui: orientamenti arbitrari e vincoli multipli, reti chiuse, accessori montati come mate, stabilità semantica dei riferimenti su liste riordinate, scelta di attacchi laterali più fine, simulazione dell'intera sequenza di montaggio, carichi/tenuta e anti-fuga, qualità/DB/sicurezza. La funzione di controllo nominale deve rimanere sincronizzata con le convenzioni dei planner; unificare i descrittori geometrici in un futuro incremento. Le firme interne controllano coerenza, non autenticità o sicurezza del documento.

## Riproduzione

Con backend installato e dipendenze reali, dalla radice:

```sh
PYTHONPATH=backend pytest -q backend/tests/test_persistent_xyz.py
PYTHONPATH=backend pytest -q backend/tests/test_nest_network.py backend/tests/test_assembly_classes.py backend/tests/test_parameter_links.py backend/tests/test_xyz_ports.py
PYTHONPATH=backend python examples/persistent-xyz-demo/generate.py
python examples/persistent-xyz-demo/render.py
```

La verifica reale di database, build SvelteKit, isolamento della console Python, API HTTP e browser è un gate critico per la beta. Non esporre pubblicamente il prototipo e non utilizzare questi modelli con animali vivi prima di prove fisiche adeguate.

Consegna dev.22: 2278 file complessivi; tutti i 2201 percorsi della dev.21 conservati, 77 nuovi percorsi. Cache e bytecode esclusi.
