# SAL — Forma Maker Studio v2.20.0-dev.4.1

Base completa v2.20-dev.3.3, sviluppo Manufacturing & SPICE parziale.

| Area | Stato |
|---|---|
| Distinte per variante | BOM per istanza, quantità per tipo, supporti, pinmap, fili e tagli CSV |
| Mappe di montaggio | SVG lato superiore/inferiore specchiato, tagli nativi, riferimenti pin |
| Lunghezze fili | Stime da studio spaziale ricalcolato completo, non da segmenti diretti |
| Produzione PCB | Riutilizzo Gerber/Excellon per carrier validi, bloccato per variante incompleta |
| SPICE | Solver MNA DC lineare R/V/I verificato, export .op, ngspice esterno non eseguito |
| UI | Sorgenti aggiornati; TypeScript mirato OK; build Svelte non verificata |
| Verifica | 14 nuovi + 118 regressioni = 132 test; due pacchetti demo |
| Residui | Simulatore esterno, modelli non lineari e dinamici, BOM terminazioni reali, controlli CAM indipendenti, persistenza, prove fisiche |

Nessuna nuova percentuale arbitraria di maturità. Tutti i residui meccanici, elettronici e gate critici precedenti conservati. Specifica Tripo3D, rigging, gusci organici, cavità, tubi e reti idrauliche già formalizzata in ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md; nessuna implementazione in dev.4.1.

Consegna: 2504 file; tutti i 2476 percorsi precedenti conservati; 28 nuovi percorsi.
