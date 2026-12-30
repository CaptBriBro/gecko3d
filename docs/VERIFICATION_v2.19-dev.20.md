# Verifica mirata del codice — dev.20 Modular Outworld

## Risultati realmente eseguiti
- `PYTHONPATH=/tmp/forma218shim:backend pytest -q backend/tests/test_outworld.py`: 19 passed.
- `PYTHONPATH=/tmp/forma218shim:backend pytest -q backend/tests/test_xyz_ports.py backend/tests/test_tower_nest.py`: 27 passed in sessione separata. Totale delle due suite disgiunte: 46 test.
- CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito esclusivamente nei processi di test da un alias Pydantic BaseModel (non incluso nel progetto). Non è una verifica DB o HTTP.
- `generate.py`: 19 STL e 19 STEP dei due assemblaggi; tutti gli STEP reimportati, validi e con un solido e differenza relativa volume <1e-5. Compenetrazione massima in posa finale 0 mm³ in entrambi gli esempi. Misure per parte in `examples/modular-outworld-demo/results.json`.
- `render.py`: tre PNG ottenuti direttamente dagli STL con rappresentazione opaca delle lastre, non simulazione ottica.
- TypeScript dei modelli: superato. `npm run check` e `npm run build`: non eseguiti fino a completamento (eseguibili mancanti). Log separati allegati.

## Revisione del nuovo codice
- I parametri sono validati prima della costruzione; il kernel rifiuta spessori, giochi e sedi incompatibili, fori laterali che invadono pavimento/guide, sovrapposizioni di attacchi, fori Z che incontrano il telaio o la presa.
- `cad/outworld.py` mantiene sette parti con ruoli stabili. Le lastre sono solidi separati (geometria nominale); le dimensioni derivano dall'apertura e dal gioco. Montanti angolari solidali al basamento. Il raggio è limitato a metà del bordo per mantenere supporto e materiali.
- Il controllo della posa finale verifica tutte le coppie B-rep; l'inserimento delle lastre, della cornice e l'estrazione sportello sono campionati in cinque quote. Il piano laterale verifica profili, ruoli e pose con campioni aggiuntivi vicino alla posizione finale. Non è verifica continua del movimento.
- Conservate le ricette precedenti; nuovo discriminatore del servizio meccanico, registrazione nel generatore OOP e bridge Python. Test di aggiornamento larghezza con ID invariati.
- `xyz_ports` riutilizzato per raccordi passanti Z. Il raccordo è solo di comunicazione: il demo verticale non contiene un sostegno portante. Non spostare carichi reali sul raccordo.
- Le guide condividono i profili esistenti, con cava femmina aperta dal fondo nel basamento. Nessun fermo superiore/chiave removibile con arresto in questa ricetta. Il demo laterale è solo meccanico, non garantisce comunicazione fra camere.
- Aperture laterali nel basamento, non ancora nelle lastre; sportello appoggiato, senza blocco. Quattro viti in posizioni angolari derivate (diametri e profondità configurabili); numero e posizioni arbitrarie non implementati per questa ricetta. Le estremità lastre conservano il gioco nominale, non sono sigillate. Il layout print separa le parti ma non ottimizza orientamento o supporti.
- Restano da eseguire regressione integrale, build GUI e browser, SQLModel reale, sicurezza/isolamento, tenuta, serraggio, ventilazione, stabilità e prove anti-fuga. Non ospitare animali vivi nel prototipo non validato. Nessun aggiornamento arbitrario della percentuale di maturità.
