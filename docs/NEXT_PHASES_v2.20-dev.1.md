# Prossime fasi — v2.20 e roadmap generale

Requisito aggiunto: realizzazioni alternative PCB, breadboard, millefori isolate, stripboard e assemblaggi misti con più basette diverse. Un unico schema; varianti fisiche separate con BOM e cablaggi per variante. Non eliminare le modalità precedenti.

| Fase | Obiettivo e criteri |
|---|---|
| v2.20 dev.1 (attuale) | ERC strutturato, verifica di continuità multi-basetta, ricette JSON; test topologici mirati superati. |
| v2.20 dev.2 | Footprint, piazzamento e DRC: editor fisico basette, vincoli dei fori e dei pin, sagome, rail spezzati, distanze pad/pista/via/bordo, strati PCB; verificare DIP/THT e componenti SMD/adattatori. |
| v2.20 dev.3 | Routing e CAD/ECAD: jumper e fili suggeriti, ponti e tagli stripboard, occupazione dei fori, percorsi/terminazioni tra carrier differenti, basette e PCB nello stesso assemblaggio, ingombri 3D e fissaggi automatici, persistenza delle varianti. Test di rollback, circuiti ibridi e modifiche schema. |
| v2.20 dev.4 | Produzione e SPICE: distinta per variante, mappa di montaggio breadboard, vista lato saldature e istruzioni millefori, lista jumper/tagli, Gerber e forature PCB, netlist SPICE e simulazione reale verificata. |
| v2.21 | Stampa e produzione, materiali, tolleranze, residui meccanici e provini. |
| v2.22 | Unified AI Designer, LLM agnostici e validazione operazioni. |
| v2.23 | Interfaccia CAD/ECAD, test browser, editor e gestione librerie. |
| v2.24 | Stabilizzazione, sicurezza, SQLModel reale, migrazioni, backup e test integrali. |
| v3.0 | Beta solo a gate superati. |

Numerazione indicativa, non cancellare residui. Conservare tutti i residui meccanici e di sicurezza di `NEXT_PHASES_v2.19-dev.23.1.md`. Nessuna promessa di equivalenza elettrica fisica sulla base della sola topologia; verificare proprietà e limiti dei componenti reali.
