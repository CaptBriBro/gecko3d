# Verifica mirata — dev.17.3

Base: archivio completo dev.17.2. Incremento: montaggio associativo della cartuccia su facce planari autonome, scasso opzionale, luce passante e piloti; UI e documentazione.

- Prima sessione `test_face_cartridge.py test_door_cartridge.py test_face_attachment.py`: 29 superati, 1 fallito. Fallimento nella sonda di prova dell'inserto cieco: estrusione 10 mm anziché 15 mm; il pannello occupava Z 8–10,5 mm e la sonda troncava 0,5 mm. Corretto il test, non modificata la geometria per soddisfarlo. I 21 test precedenti delle cartucce e delle facce risultano positivi in quella sessione.
- Sessione finale `test_face_cartridge.py`: 10 superati in 41,99 s. Include due varianti, rigenerazione, rimozione, ID invariati, orfani rifiutati, quattro configurazioni incompatibili e rollback, rotazione del corpo e montaggio su scatola generica. Le sessioni non sono sommabili; regressioni precedenti non rilanciate integralmente dopo la piccola estensione del controllo fra figli dello stesso host.
- Modelli reali: 9 STL e 9 STEP, 9 reimportazioni valide con confronto del volume entro 0,0001 mm³; intersezione massima nominale di coppia registrata in `examples/mounted-cartridge-demo/results.json`.
- TypeScript mirato sui modelli face/parametric/mechanical e API: `tsc` completato senza errori. `npm run check` non concluso: `svelte-kit: not found`. Componenti Svelte non verificati nel browser.
- Ambiente CAD reale CadQuery/OpenCascade; SQLModel non disponibile, sostituito con BaseModel di Pydantic tramite shim esterno per i soli test isolati. Nessun test DB/HTTP E2E, sicurezza o prova fisica. La revisione riguarda i percorsi modificati e non costituisce audit completo.

## Revisione

Schemi condivisi: le quote della cartuccia sono in `CartridgeParameters`; il nuovo `MountedCartridgeParameters` aggiunge i soli campi host. Il kernel `cartridge_mount.py` usa i medesimi solidi della ricetta autonoma. Materiale e fondo dei piloti, impronta dello scasso, passaggio e collisioni sono validati prima della pubblicazione; copie locali nel servizio mantengono il progetto originario in caso di errore. `FacePartRecipe` e validazione del progetto proteggono ruoli dipendenti, orfani, tagli esterni e scala; il wizard estende le protezioni timeline. La revisione ha individuato anche una lacuna nella quota della sonda del test, corretta come sopra.

Limiti: applicazione esplicita su corpo autonomo, non ricetta OOP dei box e non ECAD; nessun fermo imperdibile, nessun aggancio rapido senza viti per chiavi strutturali; non superfici curve. Il perno libero non garantisce ritenzione laterale/capovolta. Collisioni del comando non equivalgono a verifica integrale della rete; nessuna prova di tenuta/anti-fuga, forza, ferramenta o stampa.
