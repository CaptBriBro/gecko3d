# Forma Maker Studio — v2.18.0-dev.8

Base: archivio integrale v2.18.0-dev.7 recuperato e verificato. Incremento di sviluppo, non beta. Data: 6 dicembre 2026.

## Verifiche effettive
- 170 test mirati superati in 19,60 s: 25 nuovi casi in `test_mixed_holes.py` e 145 precedenti. Il totale include i test dev.7, non va sommato.
- CadQuery 2.8.0/OpenCascade reali; SQLModel non disponibile, sostituito esclusivamente nei test da uno shim locale Pydantic in `/tmp/forma218shim` (non incluso nella distribuzione). Nessuna certificazione di API HTTP o persistenza.
- Type checking TypeScript mirato dei modelli `parametric.ts`, `mechanical.ts` e `services/api.ts` e import transitivi: exit 0. Componenti Svelte non compilati in questa fase; build SvelteKit e browser non verificati.
- Test: due fori esatti, loop poligonale e arcuato, esterni/tangenti/annidati/sovrapposti, ID e limiti, vincoli e DOF, taglio anulare, estrusione orientata, replica associativa, rifiuto esplicito di loft/sweep/rivoluzione con fori, rollback, schema LLM, STEP round trip.
- Demo in `examples/mixed-holes-demo`: disco Ø20 × 2 mm, due fori, raggio sinistro 2→3 mm. STL/STEP reali, STEP reimportati validi con volume invariato entro 1e-5 mm³; ID corpo conservato. Immagine da tassellazione dei solidi STEP reimportati. `results.json` contiene misure e output del solver.

Comando da `backend/` con dipendenze reali installate:

```sh
PYTHONPATH=. pytest -q tests/test_mixed_holes.py tests/test_feature_pattern.py tests/test_mixed_sketch.py tests/test_sketch_constraints.py tests/test_sketch_update.py tests/test_advanced_cad.py tests/test_parametric.py tests/test_spatial_export.py tests/test_spatial_dependencies.py tests/test_assistant.py tests/test_templates.py
```

Nell'ambiente corrente `PYTHONPATH=/tmp/forma218shim:.`. Log allegato `VERIFICATION_v2.18-dev.8-tests.txt`.

## Revisione e decisioni
Il precedente profilo supportava un solo wire: aggiungere una lista senza modificare tutti i consumatori avrebbe potuto eliminare i fori durante la generazione. Ora le estrusioni usano wire esterno + wire interni e i consumatori single-wire rifiutano i fori. Il solver verifica ID globali e chiusure locali, la regione verifica containment e separazione esatti tramite OCCT e confronta l'area della faccia finale con quella attesa. Il servizio di aggiornamento e l'editor JSON conservano entrambi i gruppi di entità risolte. Non sono stati verificati tutti i percorsi GUI e di editing delle classi. Le bozze GUI non sono transazioni generali. Non è un audit completo del repository.

## Limiti
Un contorno esterno e fino a otto fori strettamente interni e disgiunti; 24 entità complessive, 72 vincoli. Niente isole/annidamento; soglia di separazione bordi >1e-5 mm, non è una tolleranza di fabbricazione. Nessuna garanzia di unicità globale della soluzione o robustezza per ogni topologia. Supporto fori limitato a estrusioni, anche orientate e strumenti di pattern; loft, sweep e rivoluzione multi-loop non supportati. Nessun nuovo test specifico della variante face-based o dei pattern espliciti multi-loop (percorso condiviso), testata estrusione orientata e pattern associativo. Nessuna modifica all'isolamento della console Python, alla persistenza, alla sicurezza multiutente, ai riferimenti topologici generali. Nessuna prova fisica. SAL percentuale invariato, stima storica.
