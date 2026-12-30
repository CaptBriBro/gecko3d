# Revisione mirata e verifiche — v2.20.0-dev.2

Base: archivio completo v2.20-dev.1. Revisionati domain/prototyping.py, services/prototyping.py, modelli Project/Footprint, motore PCB BoardRules, pannello PrototypePanel e client. Nuovo servizio geometrico indipendente, riuso della continuità esistente; nessun cambiamento alla netlist canonica. Scelta: coordinate esplicite anziché assumere una fessura commerciale; trasformazioni ortogonali, collisioni AABB, parametri DRC indipendenti. Nessuna revisione integrale di tutti i sorgenti.

- 56 test passati in 5,76 s: 17 nuovi (test_prototype_geometry.py) e 39 regressioni (test_prototyping_erc, test_pcb, test_schematic_manufacturing, test_layout, test_placement, test_design). Shim SQLModel=Pydantic BaseModel perché SQLModel assente. Test CAD legacy nella suite layout; nessun nuovo solido CAD.
- Demo: 3 basette, 8 pin, 4 jumper, 4 reti, geometry.valid=True e complete=True. Durante la preparazione, la rotazione della stripboard causava sovrapposizione con la millefori: il controllo ha rifiutato l'assetto; spostata l'origine X da 80 a 100 mm, esempio valido. PNG derivato dal report.
- TypeScript mirato modelli/client API: superato; Svelte non compilato, vite mancante (exit 127). Nessun E2E HTTP/browser o database reale.
- Nuove regole DRC pad/via e distanza tra fori testate, incluso blocco dell'export con corona anulare insufficiente.
- Residui: geometria nominale, margine uniforme, rotazione solo Z ortogonale, nessuna piegatura terminali, ingombri non modellati da placements manuali, adattatori dichiarati manualmente, nessuna saldatura reale, ricetta ancora separata da Project e PCB, no autorouting nuovo. Nessun STL/STEP nuovo. Nessuna garanzia di stampabilità, sicurezza o funzionamento elettrico.
- Gate storici: regressione integrale, SQLModel reale, migrazioni, sicurezza console Python, backup, prestazioni, installazione, build, prove fisiche.

Consegna: 2391 file; tutti i 2375 percorsi precedenti conservati; 16 nuovi percorsi.
