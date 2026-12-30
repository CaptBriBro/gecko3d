# SAL — Forma Maker Studio v2.20.0-dev.1
7 dicembre 2026. Primo incremento Advanced Electronics & PCB. Nessuna stima arbitraria di copertura o maturità.

| Area | Stato |
|---|---|
| Schema/netlist | Modello unico conservato; ERC strutturato e condiviso con controlli legacy |
| Breadboard | Gruppi conduttivi, fessura logica, rail personalizzati, più formati |
| Millefori | Fori isolati, fili saldati, ponti di stagno |
| Stripboard | Strisce native e gruppi espliciti per tagli/interruzioni |
| Multi-basetta | Fino a 32 basette diverse; pin e fili espliciti, controllo corti e reti aperte |
| Varianti | Ricetta JSON indipendente; salvataggio automatico Project/DB da completare |
| PCB | Motore esistente conservato, integrazione con nuove basette da fare |
| UI | Pannello JSON e client aggiornati; build e browser non verificati |
| Test | 16 nuovi + 23 regressioni = 39; demo topologica riproducibile |
| Residui | Footprint/piazzamento, editor grafico, routing, PCB ibrido, CAD/ECAD, BOM per variante, SPICE e produzione |

Restano tutti i residui dei SAL storici, compresa la fase meccanica v2.19 e i gate critici di rilascio. Vedere `SAL_v2.19-dev.23.1.md` e `NEXT_PHASES_v2.20-dev.1.md`.
