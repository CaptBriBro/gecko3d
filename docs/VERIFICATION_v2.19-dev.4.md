# Verifica v2.19.0-dev.4 — Multi-Source Formula Engine

Base: archivio v2.19.0-dev.3. Revisione mirata di grafo, espressioni, serializzazione, migrazione e guardrail. Nuovo binding multisorgente senza cambiare la forma JSON affine; nuova sintassi non leggibile dalle versioni precedenti. Il controllo strutturale del grafo non valuta più le formule su valori transitori: un denominatore poteva risultare nullo prima di ricostruire una sorgente dipendente, pur essendo valido dopo la rigenerazione. Test specifico di regressione.

- 91 test superati (16 nuovi e 75 preesistenti), 36,93 s. CadQuery/OpenCascade reali; SQLModel sostituito esclusivamente nei test isolati da shim Pydantic. Log allegato.
- Comando: `PYTHONPATH=/tmp/forma218shim:. pytest -q tests/test_multisource_formulas.py tests/test_parameter_links.py tests/test_class_versioning.py tests/test_composite_classes.py tests/test_assembly_classes.py tests/test_composite_coupling.py tests/test_interference_formulas.py` da backend.
- TypeScript mirato modelli assembly e client API: exit 0. `npm run check` tentato: `svelte-kit: not found`. Nessuna build SvelteKit o verifica browser.
- Esempio Python: C = A + 2*B + 1, larghezze A 10→15, B 8→12, C 27→40 mm. Volumi A 240→360, B 192→288, C 648→960 mm³. Sei STL e sei STEP generati; tutti gli STEP reimportati, validi e concordanti entro 1e-5 mm³; ID stabili.
- Verificati: sorgenti multiple e derivate, link affini legacy, fan-in, catena, valori intermedi, rollback per divisione per zero, alias invalidi, codice non consentito, sorgenti mancanti, cicli, copia e unlink, protezione delle quote e delle parti sorgenti, JSON, Python e percorso LLM strutturato.

Limiti: grafo a livello di istanza, massimo 16 alias per formula; nessun sistema di unità o link ECAD diretto, nessuna migrazione strutturale arbitraria. Aggiornamenti consecutivi sono comandi distinti, rollback in memoria per singolo comando. Sicurezza console Python, API HTTP, persistenza SQLModel reale, build completa, browser, regressione integrale e prove fisiche ancora non certificate. Revisione mirata, non audit completo.
