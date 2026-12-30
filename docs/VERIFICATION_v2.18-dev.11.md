# Verifiche dev.11 — Planar Reference Repair

Base: archivio completo dev.10. Revisione mirata del percorso di riselezione e delle dipendenze delle feature.

- 205 test backend mirati superati in 44,75 s (14 nuovi, 191 regressioni). CadQuery 2.8.0/OpenCascade e SciPy reali; SQLModel sostituito esclusivamente nell’ambiente isolato con shim Pydantic, non incluso nel progetto.
- Nuovi casi: recupero di una faccia eliminata, prefisso invece del solido finale, identità della feature, input geometrici errati, scala/ricette/feature non ammesse, posa trasformata, rollback se una lavorazione successiva fallisce, pattern associativi, Python e schema dei comandi.
- TypeScript mirato dei modelli e client API: `tsc --noEmit` completato con codice 0. Non è compilazione del componente Svelte.
- Revisione: la geometria finale non è una sorgente valida per selezionare il piano precedente; il nuovo endpoint restituisce solo mesh del prefisso e la mutazione sostituisce unicamente il riferimento in una copia, validando tutti i solidi. Non rende automaticamente valido un progetto che contiene più riferimenti incompatibili.
- Esempio reale: rilievo disattivato, riferimento precedente non risolvibile; riselezione a (3,0,2), STEP originale e riparato reimportati con volume invariato entro 1e-5 mm³; ID invariati. Vedi risultati del demo.
- Non verificati: build SvelteKit/browser, API HTTP end-to-end, SQLModel reale, regressione integrale, deployment, sicurezza della console Python e prove fisiche. Dipendenze Svelte e SQLModel non presenti. Non costituisce audit esaustivo o release stabile.
