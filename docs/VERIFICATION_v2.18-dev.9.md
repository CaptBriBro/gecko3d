# Forma Maker Studio — v2.18.0-dev.9 — Planar Topological Reference Engine

Data: 6 dicembre 2026. Base: archivio integrale v2.18.0-dev.8. Incremento di sviluppo, non beta.

## Verifiche effettive
- 220 test mirati superati in 58,05 s: 15 nuovi (`test_topological_reference.py`), 170 del set dev.8, 35 ulteriori regressioni su accoppiamenti e lavorazioni su facce. Non sommare i conteggi delle release.
- CadQuery/OpenCascade reali; SQLModel assente, sostituito esclusivamente nei test da shim Pydantic `/tmp/forma218shim` non distribuito. API HTTP, persistenza reale, build SvelteKit, browser, prove fisiche e suite integrale non verificati.
- TypeScript mirato: `parametric.ts`, `mechanical.ts`, `services/api.ts` e import transitivi, incluso `face.ts`: exit 0. Nessuna compilazione Svelte completa.
- Demo in `examples/topological-reference-demo`: piastra 20→30 mm, rilievo invariato, foro Ø1 centrato a (-5,0,4) mm prima e dopo. Volumi 430,4292036732 e 630,4292036732 mm³; stesso ID corpo. STL e STEP reali; STEP reimportati validi con scarto volume <1e-5 mm³. Immagine da tassellazione dei solidi STEP reimportati. La modifica della larghezza nel demo avviene su una copia JSON, non è un nuovo comando di editing transazionale.

Comando da backend (dipendenze reali installate):

```sh
PYTHONPATH=. pytest -q tests/test_topological_reference.py tests/test_mixed_holes.py tests/test_feature_pattern.py tests/test_mixed_sketch.py tests/test_sketch_constraints.py tests/test_sketch_update.py tests/test_advanced_cad.py tests/test_parametric.py tests/test_spatial_export.py tests/test_spatial_dependencies.py tests/test_assistant.py tests/test_templates.py tests/test_face_attachment.py tests/test_face_coupling.py tests/test_advanced_coupling.py tests/test_composite_coupling.py
```

In questa sessione `PYTHONPATH=/tmp/forma218shim:.`. Log allegato. Il primo tentativo del nuovo set mostrava un difetto: alla rimozione del rilievo poteva essere scelta la faccia superiore della base. Corretto usando un confronto simmetrico più restrittivo delle impronte; il test è incluso nel set finale. Nessuna regressione fallita nel set finale.

## Revisione e decisioni
Prima: riferimento normalizzato sull'intera bounding box del corpo. L'estensione a monte poteva spostare il punto sulla faccia sbagliata o rendere il riferimento irrisolvibile anche quando la faccia era rimasta invariata. Ora `FaceReference.anchor` opzionale contiene `PlanarFaceAnchor` v1: coordinate UV frazionarie della bounding box della faccia nel frame locale, quota del piano normalizzata nel frame del corpo, impronta UV normalizzata nel corpo, tipi geometrici degli spigoli per contorno esterno e interni. `FaceKernel` cattura la faccia B-rep reale e verifica una risoluzione riproducibile; per ogni build cerca normali concordanti, piano previsto entro 0,02 mm, firma dei contorni identica e sovrapposizione delle impronte su ciascun asse >=40% dell'intervallo maggiore. Richiede un unico candidato e il punto sulla faccia reale. Non sceglie il candidato più vicino né ripiega sul riferimento legacy quando un anchor v1 fallisce.

Test coprono estensione remota, modifica delle dimensioni della faccia, split ambiguo, rimozione, variazione contorno, punto in foro, sostituzione disgiunta, frame obliquo, schema/JSON, comando Python e legacy. Il percorso condiviso copre anche fastener, aperture, sportelli e accoppiamenti; regressioni mirate di questi consumatori passate. Nuovi riferimenti creati dai servizi ricevono il descrittore; progetti esistenti senza anchor continuano con resolver precedente. Non migrazione automatica; eventuale serializzazione normalizzata può aggiungere `anchor: null`. Nessuna migrazione DB introdotta. Frontend: tipo TS aggiornato; non nuovi controlli grafici.

## Limiti aperti
Non è un'identità topologica persistente fornita da OCCT: firma geometrica grossolana, impronta e piano normalizzati sono euristici; una sostituzione con descrittore equivalente può non essere distinguibile. Variazioni marcate, fusioni, split, contorno modificato, faccia inclinata diversamente o punto nel vuoto possono richiedere riselezione. Il controllo è conservativo, non garantisce riconoscimento di ogni ambiguità o provenienza. Solo facce planari; nessun riferimento persistente a spigoli/vertici, nessuna migrazione automatica dei riferimenti legacy né editor di riassociazione universale. Le bozze GUI generiche non sono transazioni; i servizi condivisi esistenti conservano i guardrail. Console Python non isolata, persistenza reale, build e test end-to-end ancora aperti. Audit mirato non esaustivo. SAL percentuale invariato.
