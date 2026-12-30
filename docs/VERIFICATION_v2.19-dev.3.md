# Verifica v2.19.0-dev.3 — Class Versioning Engine

Base: archivio v2.19.0-dev.2. Revisione mirata delle definizioni, registrazione, rigenerazione, gestione degli ID e fingerprint.

- 81 test backend mirati superati in 41,69 s: 16 nuovi casi di versionamento e 65 regressioni (classi, composite, link, template, accoppiamenti, assistant). Log allegato. CadQuery/OpenCascade reali; SQLModel sostituito da shim Pydantic esclusivamente nell'ambiente test. Nessun test HTTP/DB reale o suite completa certificato.
- Controllo TypeScript mirato dei modelli e client API: exit 0. `npm run check` tentato: `svelte-kit: not found`. Pannello Svelte sperimentale, build e browser non verificati.
- Demo: sei STEP e sei STL generati; sei STEP reimportati, validi e concordanti con misure originali. Tre stati JSON: prima, migrazione, ritorno esplicito. A conserva ID, width pubblica 12 e passa da 288 a 576 a 288 mm³. B resta invariata (240 mm³).
- Controlli nuovi: genealogia, import in ordine, default vs personalizzazioni, no-op/field allowlist, rollback geometrico e propagazione dipendenti, dirty guard, parametri collegati, struttura, binding e riferimenti esterni, Python e percorso LLM strutturato. Il fingerprint storico omette `predecessor_id` nullo. La revisione ha evidenziato il rischio di riutilizzare ID di feature derivati dall'ordine con sorgenti riordinate: la migrazione snapshot controlla anche gli ID e l'ordine originali, non solo i nuovi ID generati.

Comando test: `PYTHONPATH=/tmp/forma218shim:$PWD/backend pytest -q backend/tests/test_class_versioning.py backend/tests/test_composite_classes.py backend/tests/test_parameter_links.py backend/tests/test_assembly_classes.py backend/tests/test_templates.py backend/tests/test_composite_coupling.py backend/tests/test_assistant.py`.

Decisioni conservative: revisioni per classi assembly, stesso formato e schema per migrazione, no nuovi ID figli o feature riordinate in migrazione, una istanza per comando, no giunti attivi; no migrazione automatica; definizioni collegate protette dalle modifiche anchor via servizio. Il ritorno non è undo storico. Non è audit esaustivo. Sicurezza console Python, persistenza SQLModel, API HTTP, build SvelteKit, browser, regressione integrale e prove fisiche ancora aperti.
