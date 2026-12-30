# Forma Maker Studio v2.18.0-dev.2 — verifica e revisione mirata

## Risultati
- CadQuery 2.8.0 / OpenCascade effettivi. 45 test superati (test_advanced_cad.py, test_parametric.py, test_cad.py, test_templates.py); 28 test in test_advanced_cad.py, inclusi 15 introdotti dopo dev.1. SQLModel è stato sostituito soltanto nell'ambiente esterno di test con Pydantic BaseModel; non è un cambio delle dipendenze distribuite.
- Log della fase dev.1: 301 test superati, 429,73 s, escluso test_api.py; precedente alle ultime modifiche, non sommare ai 45 test.
- TypeScript: controllo mirato dei modelli parametric.ts e mechanical.ts, senza errori. Non equivale a svelte-check o alla build SvelteKit. Le dipendenze frontend non sono presenti nell'ambiente.
- Otto esempi con STL e STEP realmente esportati, progetto JSON e misure numeriche. Non sono prove di fabbricabilità.

Ripetere in un ambiente con dipendenze reali installate:
```sh
cd backend
python -m pytest -q
cd ../frontend
npm install
npm run check
npm run build
```

## Revisione del codice precedente (mirata, non audit esaustivo)

| ID | Evidenza | Rischio / azione | Stato |
|---|---|---|---|
| R01 | cad/script_worker.py esegue exec(compile(...)); services/cad.py avvia un subprocess con timeout | Script Python con permessi del processo, accesso a file/rete e possibili processi figli; non esporre pubblicamente; sandbox OS, limiti risorse e separazione utenti | Critico, aperto; già dichiarato in ARCHITECTURE.md |
| R02 | cad/geometry.py solid() originariamente saltava utensili booleani mancanti/non solidi e non controllava il risultato vuoto | Rifiutare utensili mancanti e risultato non valido/vuoto, test export | Corretto dev.1 |
| R03 | cad/geometry.py export_step e services/cad.py export avevano criteri di esclusione riferimenti non uniformi | Escludere electronics e manufacturing_reference dai due percorsi | Corretto dev.1 |
| R04 | services/spatial_dependencies.py rigenera solo su comando; services/cad.py export riceve oggetti, non Project | Stato obsoleto del piano non può essere verificato da tutti gli export; introdurre export contestuale al progetto senza rompere esportazioni legacy | Alto, aperto |
| R05 | services/spatial_dependencies.py cerca ID dei case gestiti in str(o) | Controllo conservativo può produrre falsi positivi; sostituire con riferimenti tipizzati quando si generalizza il grafo | Medio, aperto |
| R06 | SQLModel reale non disponibile nell'ambiente; test_api escluso | Validare schema, persistenza, migrazioni, revisione concorrente e rollback reale | Alto, aperto |
| R07 | frontend senza dipendenze installate; niente lockfile | Build/typecheck/browser e installazione riproducibile con lockfile | Alto, aperto |
| R08 | cad/parametric.py e cad/advanced.py richiedono un singolo solido valido | Operazioni disgiunte o copie senza effetto vengono rifiutate; non confondere con un pattern arbitrario di corpi | Limitazione esplicita, mantenuta |

Punti da conservare: timeline e backend condiviso; DTO discriminati; servizio meccanico su copie con identificatori stabili; separazione dei riferimenti elettronici dai solidi stampabili; vincoli di approvazione AI; nessuna duplicazione dei calcoli nel frontend. Revisione parziale dei percorsi CAD, assembly, export e console; non certifica l'intero progetto.

## Backlog v2.18
- Solver generale sketch con vincoli, gradi di libertà, conflitti; riferimenti associativi alle facce e gestione dei cambi topologici.
- Sweep su archi/spline; pattern di lavorazioni precedenti, shell multifaccia/arbitraria.
- Misure angolari e selezione interattiva di entità; esposizione GUI/LLM delle misure read-only.
- Test additivi e sottrattivi più ampi, forme degeneri e stress test, build SvelteKit, regressione integrale con SQLModel e test E2E.

Versione di sviluppo, non beta. Non incrementare le percentuali SAL a partire dal solo numero dei test.
