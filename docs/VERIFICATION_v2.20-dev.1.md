# Verifiche e revisione mirata — v2.20.0-dev.1

Base: archivio v2.19-dev.23.1. Audit mirato di Project, SchematicService, CircuitService, LayoutService e PackageLayoutService. Il modello già validava pin e ID, impediva l'appartenenza a più reti, supportava carrier PCB e millefori multipli; mancava la topologia conduttiva breadboard. Scelta: mantenere Project.method e API legacy, ricetta fisica separata e verificatore indipendente. Non sono stati verificati tutti i sorgenti.

- 39 test passati in 5,50 s: 16 nuovi (test_prototyping_erc.py) e 23 regressioni schema, layout, PCB, placement e design. Esecuzione con shim SQLModel=Pydantic BaseModel (SQLModel non installato); nessuna verifica database.
- Demo generata dal servizio: 3 basette, 6 pin, 3 reti connesse, 3 jumper e 1 ponte; rimozione jumper rileva rete aperta. File JSON con risultati riproducibili.
- TypeScript mirato modelli e client API: superato. Build Vite: eseguibile mancante (exit 127). Componenti Svelte, HTTP completo e browser non verificati.
- Nessun nuovo STL/STEP: incremento di topologia elettrica. Nessuna prova fisica o simulazione.
- Limiti: ricetta separata, non persistita in Project; posizioni dei pin manuali, non vincolate ai footprint; lunghezze minime teoriche; nessun autorouting, vista saldature o BOM specifica; nessuna integrazione del nuovo modello con CAD automatico o carrier PCB. ERC nominale conservativo.
- Restano aperti regressione integrale, SQLModel reale, migrazioni, build, sicurezza Python, isolamento utenti, backup, prestazioni e prove fisiche.
