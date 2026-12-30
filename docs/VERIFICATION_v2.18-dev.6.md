# Forma Maker Studio v2.18.0-dev.6 — Mixed Sketch Engine

Base: v2.18-dev.5-docs.1. Data: 6 dicembre 2026.

## Risultati
- 108 test mirati passati, 16,52 s (log allegato), inclusi 20 nuovi casi mixed sketch; non sommare alle precedenti release.
- CadQuery 2.8.0 / OpenCascade effettivi. SQLModel non disponibile: shim locale `SQLModel = pydantic.BaseModel` solo nel PYTHONPATH di test, non distribuito. Persistenza e API HTTP non verificate.
- Type checking TypeScript mirato di `models/parametric.ts`, `models/mechanical.ts`, `services/api.ts` (dipendenze transitivamente importate): exit 0. Non è compilazione SvelteKit né verifica Svelte/browser.
- Demo: STEP/STL prima/dopo, JSON del progetto, risultati e immagine ottenuta dalla tassellazione dei solidi STEP reimportati. Raggio 5→4 mm; volume 357,0796326795→260,5309649149 mm³; corpo con ID invariato; 0 DOF locali in entrambi i casi. Test STEP reimportato e volume verificato.

Comando test (con dipendenze reali installate, da `backend/`):

```sh
PYTHONPATH=. pytest -q tests/test_mixed_sketch.py tests/test_sketch_constraints.py tests/test_sketch_update.py tests/test_advanced_cad.py tests/test_parametric.py tests/test_spatial_export.py tests/test_spatial_dependencies.py tests/test_assistant.py
```

Nell'ambiente corrente il comando ha utilizzato `PYTHONPATH=/tmp/forma218shim:.`.

## Revisione del codice
- Il precedente solver poligonale usa indici di vertici/lati: riutilizzarlo direttamente per archi avrebbe reso ambigui i riferimenti. Il nuovo DTO distingue entità con ID univoci e punti tipizzati; il profilo legacy rimane invariato.
- Il solver misto non considera sufficiente il solo residuo numerico: verifica chiusura, validità OCCT, area, lunghezza dei segmenti. Testa anche rifiuto di profili auto-intersecanti, dati non finiti, ID duplicati e riferimenti errati.
- Le modifiche dei profili base misti usano il guardrail dei corpi autonomi e ricostruzione delle lavorazioni dipendenti prima della pubblicazione. Test di rollback, schema comando LLM e conservazione ID. Il frontend resta da verificare: gli altri percorsi generici di modifica timeline non sono stati sottoposti a audit completo.
- Nuove API HTTP e componente Svelte sono implementati ma non testati end-to-end. Nessuna garanzia di compatibilità con persistenza reale. Nessuna modifica all'isolamento della console Python, ancora critica per distribuzione remota.

## Limiti e scelte
Singolo contorno orientato (chiusura implicita) oppure un cerchio autonomo. Tangenza fra entità consecutive, non qualsiasi coppia. Niente spline, fori interni, loop multipli, solver globale o identificatori topologici persistenti universali. Il rango è locale e numerico, non certificazione di unicità. Gli archi mantengono il verso iniziale. Massimo 24 entità e 72 vincoli; iterazioni numeriche limitate, possibile mancata convergenza. L'editor JSON non è un editor grafico di archi. Il comando di aggiornamento sostituisce l'intero profilo e richiede quote esplicite; non è un solver continuo. Le nuove funzioni non sono state validate fisicamente.

Prossimo: pattern generali, riferimenti topologici, editor misto e test integrati; priorità trasversali isolamento Python, persistenza reale, build completa e regressione integrale.
