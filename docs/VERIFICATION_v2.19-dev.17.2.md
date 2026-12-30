# Verifiche e revisione mirata — dev.17.2

- 12 test dedicati superati in 10,55 s: assemblaggi aperto/cieco, intercambiabilità geometrica, differenza di volume esatta 300 mm³, sonda di apertura, arresto della corsa, rifiuto quote incompatibili, layout stampa/esploso, fori opzionali, comando condiviso e rigenerazione OOP con ID invariati.
- 40 test di regressione superati in 23,39 s: `test_quick_joint.py`, `test_retained_joint.py`, `test_nest_connector.py`. Suite disgiunta dai 12 nuovi test: 52 test complessivi in due sessioni. Non è una regressione integrale.
- 6 STL e 6 STEP esportati mediante il servizio CAD; 6 STEP reimportati con volume concordante entro 0,0001 mm³. Intersezione massima fra le sei parti assemblate 0 mm³. Telaio 4118,637546 mm³, inserto passante 708 mm³, cieco 1008 mm³, perno 122,357180 mm³. I render sono derivati dagli STL effettivi.
- Revisione del nuovo kernel: labbri sovrapposti, sede cieca perno con fondo residuo, testa non interferente, presa lontana dalla luce, blocco geometrico della traslazione, sonda passante o coperta. Non è una verifica continua né meccanica/anti-fuga. Il perno può sollevarsi liberamente. Montaggio su host non automatico; ferramenta dei fori di montaggio non inclusa. Non è un audit generale.
- TypeScript mirato modelli e client API: exit 0. `npm run check`: exit 127, svelte-kit non disponibile. Il wizard è nei sorgenti ma non compilato né testato nel browser.
- CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito con alias Pydantic BaseModel per le suite isolate. Nessuna verifica DB reale, API HTTP end-to-end, installazione completa o sicurezza della console Python. Nessuna prova fisica.

Comandi (dalla root del repo; shim esterno utilizzato solo nel presente ambiente):
```
PYTHONPATH=/tmp/forma218shim:backend pytest -q backend/tests/test_door_cartridge.py
PYTHONPATH=/tmp/forma218shim:backend pytest -q backend/tests/test_quick_joint.py backend/tests/test_retained_joint.py backend/tests/test_nest_connector.py
PYTHONPATH=/tmp/forma218shim:backend python examples/door-cartridge-demo/generate.py
```
Per una riproduzione con dipendenze reali, installare quelle del progetto e utilizzare `PYTHONPATH=backend` senza shim. Il risultato non è ancora una release beta.

Consegna dev.17.2: 1887 file complessivi, tutti i 1861 percorsi della dev.17.1 conservati. Cache e bytecode esclusi.
