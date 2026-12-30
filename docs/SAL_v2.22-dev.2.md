# SAL — v2.22-dev.2

- Implementato: piano DAG ordinato 1–8 nodi con azioni tipizzate, dipendenze project_from/asset_from e after, controlli cicli/forward reference e tipo degli output; ramo indipendente supportato.
- Implementato: ricalcolo prefisso, asset virtuali immutabili in memoria, hash piano/nodo/approvazioni precedenti, controllo coerenza stato progetto, blocco errori, preview GLB, export esplicito di input e artefatti con report e manifest.
- Implementato: pianificazione manuale o provider strutturato con consenso e testo esatto, API e pannello sorgente GUI; nessuna chiamata a Tripo o esecuzione di codice arbitrario.
- Verificato: 654 cumulativi prima variante + 21 dedicati finali (658 distinti in due esecuzioni); 13 geometrie reimportate, esempio a cinque nodi, mesh condivisa fra analisi e preparazione stampa. Regressione e reimportazioni dettagliate nel rapporto.
- Scelta: non pubblicare asset o modificare progetto/cronologia; nessuna transazione DB. Ricalcolo completo, approvazioni invalidate tutte dopo modifiche; niente cache persistente, import automatico o variabili inter-nodo. Limiti dei motori precedenti conservati.
- Prossimo: v2.22-dev.3 input multimodale e bridge Tripo con autorizzazioni distinte per trasferimento e costo; poi persistenza/ripresa, editor DAG e integrazione reale dei provider.
