# SAL — v2.20.0-dev.3.2

7 dicembre 2026. Base completa dev.3.1 (2431 file), tutti i percorsi conservati.

| Area | Stato |
|---|---|
| PCB/basette/moduli | Unico grafo nominale tramite HybridRecipe, senza cambiare Project.nets |
| Rame PCB | Riutilizzo del router 1/2 strati e DRC, gruppi ricavati da connessioni generate |
| Terminali | Espliciti, pin interni esclusi, SMD non direttamente cablabili, identità verificata |
| Cablaggio ibrido | Jumper, fili saldati, terminazioni miste, capacità nominale, rollback |
| Tagli stripboard | Planner e opzioni dev.3.1 conservati |
| Approvazione | Ricalcolo e controllo snapshot, ricetta parziale esplicita |
| Interfaccia | Pannello sorgente JSON, API tipizzate, build/browser non verificati |
| Test | 18 nuovi + 83 regressioni = 101 passati |
| Demo | 4 supporti, 6 pin, 2 reti, una connessione PCB e 3 fili nuovi |
| Residui | Varianti Project/DB, PCB esterni, connettori reali, 3D, case, BOM, SPICE |

Nessuna nuova percentuale arbitraria di maturità. Prossimo incremento dev.3.3, Spatial Wiring & Enclosure. Vedere NEXT_PHASES_v2.20-dev.3.2.md e VERIFICATION_v2.20-dev.3.2.md. Gate storici e tutti i residui v2.19 rimangono aperti.

Consegna: 2450 file; tutti i 2431 percorsi precedenti conservati; 19 nuovi percorsi.
