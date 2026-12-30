# SAL — Forma Maker Studio v2.20.0-dev.3

| Area | Stato |
|---|---|
| Schema e ERC | Conservati; regressioni mirate positive |
| Topologia multi-basetta | Contatti nativi, gruppi personalizzati, tagli espliciti stripboard |
| Piazzamento | Footprint THT e pin di ancoraggio, coordinate e orientamenti precedenti conservati |
| Routing nominale | Proposta non distruttiva di jumper, fili ibridi e saldati, ponti; tagli standard opzionali; limiti e rollback |
| UI | Sorgenti aggiornati con anteprima/applicazione e vista collegamenti/tagli; build/browser non verificati |
| PCB | Motore separato 1/2 strati e DRC precedenti conservati |
| CAD/ECAD | Routing 3D, basette ibride PCB, contenitori/supporti e persistenza da integrare |
| Produzione e SPICE | Prossime attività, ancora da completare |
| Verifica | 21 nuovi test + 56 regressioni = 77 test superati; demo 3 basette, 16 pin, 8 reti, 5 fili nuovi, 1 taglio |

Dev.3 parziale rispetto al piano originale: continuità nominale implementata, non routing fisico. Nessuna nuova percentuale arbitraria di maturità. Conservati residui v2.19 e gate storici.

Consegna: 2411 file complessivi, tutti i 2391 percorsi della release precedente conservati; 20 nuovi percorsi. Cache e bytecode esclusi.
