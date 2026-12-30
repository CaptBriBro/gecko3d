# Verifica mirata — dev.23.1 Integrated Closures

6 dicembre 2026. Non audit esaustivo. Codice della dev.23 esteso conservando tutti i percorsi originali. Test eseguiti con CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito nei test isolati dal precedente shim Pydantic. Nessuna prova del database reale o API HTTP/browser.

## Sessioni finali
- `test_integrated_closures.py`: **18 passed** (63,49 s). Copre flange e raggi, incasso e cornice, controlli invalidi, OOP/rollback e ID, tappi su entrambe le superfici, blocco connessione e modifica di attacco occupato, arena/esploso, ritenzione rete, ECAD piano e spaziale, rigenerazione dipendente con tre solidi.
- `test_fastener_kits.py`, `test_accessories.py`, `test_enclosure.py`: **42 passed** (25,37 s). Totale 60 test conclusi in due sessioni disgiunte. Non sommare le sessioni intermedie.
- Progetti prima/dopo di `examples/persistent-xyz-demo` della dev.22 ricaricati: 14 oggetti per progetto. Non equivale a testare ogni progetto storico.
- `tsc` mirato su modelli e client API: exit 0. `npm run build`: exit 127, Vite mancante. Componenti Svelte modificati, non compilati in questa sessione. Nessuna affermazione di GUI verificata.
- Quattro esempi CAD generati: box (5 solidi), formicaio (5), griglia (2), case ECAD (3), 15 STL + 15 STEP; tutti gli STEP reimportati, validi e con volume relativo entro 1e-5. Intersezione massima dei solidi esportati: 0 mm³ in tutti i quattro esempi (ECAD in posa di stampa; la posa assemblata è verificata separatamente dal servizio). Risultati in `examples/integrated-closures-demo/results.json`.

## Revisione del codice
- Gola ad anello con profilo misto e foro interno: evita di ricostruire l'isola centrale e quindi di riempire cavità o fori già presenti. Verifica conservativa dell'appoggio e del fondo prima del taglio. Guarnizione a filo in posa assemblata, non modello elastico a riposo.
- Svasatura applicata soltanto a fori vite già esistenti: guardia anulare e spessore residuo; nessun secondo foro passante.
- Tappi generati separatamente, verifica appoggio e interferenze. `vertical_connection_plan` e controllo nominale su progetto ricaricato rifiutano una porta chiusa; rollback OOP verificato. L'arena esclude i tappi dalla lista delle quattro lastre nei controlli di montaggio; supporto dell'esploso per i nuovi pezzi. Non è verifica continua dei movimenti.
- Cornice rete riusa `retaining_frame`, coordinate fori condivise. Viti e rete non incluse.
- ECAD: ID deterministici per gola, guarnizione e svasature; i case dipendenti ora possono gestire tre solidi. Esclusione dei nuovi default disattivati dal fingerprint spaziale per non invalidare inutilmente i progetti precedenti. Dizionario parametri istanza esteso a 128 chiavi, senza cambiare i limiti delle ricette.
- Nessuna verifica esaustiva delle combinazioni fra tutti gli accessori, delle migrazioni delle classi storiche o della regressione integrale. I controlli sono nominali e conservativi; non attestano resistenza, tenuta, anti-fuga, forza di serraggio o stampa. Rimangono fermi sportello/provetta, clip/molle, raccordi angolati, sedi dadi/inserti automatiche e altri residui storici. Non usare prototipi con animali vivi prima di validazione fisica.

Log inclusi accanto al presente documento; manuale `INTEGRATED_CLOSURES.md`, piano `NEXT_PHASES_v2.19-dev.23.1.md`.
