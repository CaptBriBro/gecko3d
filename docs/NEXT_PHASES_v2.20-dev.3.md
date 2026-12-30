# Prossime fasi — v2.20 e roadmap generale

| Fase | Obiettivo e criteri |
|---|---|
| v2.20 dev.1 | Schema/ERC, ricette di continuità multi-basetta; consegnata con residui |
| v2.20 dev.2 | Footprint THT, piazzamento e DRC; consegnata con residui |
| v2.20 dev.3 | Routing topologico, fili e tagli proposti; consegnato parzialmente, 77 test mirati |
| v2.20 dev.3 — completamento consigliato | Collegare PCB/moduli e basette alla stessa realizzazione, definire terminali fisici e raccordare cablaggio al motore 3D; CAD case/supporti, ingombri sopra/sotto, ostacoli e lunghezze; dimostrare rigenerazione e rollback, preservando la netlist. |
| v2.20 dev.4 | Manufacturing & SPICE: vista lato componenti/saldature con coordinate, BOM, distinta fili e tagli, procedure stampabili, Gerber e forature, simulazione reale; completare DRC e multistrato secondo test |
| v2.21 | Stampa e produzione, materiali, tolleranze, provini, residui meccanici |
| v2.22 | Unified AI Designer, LLM agnostici e validazione operazioni |
| v2.23 | Interfaccia CAD/ECAD, editor, librerie, browser |
| v2.24 | Stabilizzazione, sicurezza, SQLModel, migrazioni, backup e test integrali |
| v3.0 | Beta solo a gate superati |

Non eliminare residui meccanici e gate critici precedenti. Breadboard, millefori, stripboard e PCB sono modalità di pari importanza, anche combinate e in più esemplari. Nessuna equivalenza elettrica fisica implicita dalla sola continuità.
