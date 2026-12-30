# Verifica v2.19.0-dev.7 — Modular Nest Engine

## Risultati realmente disponibili
- 14 test dedicati: 14 passed in 19.95s (`test_modular_nest.py`).
- Sessione mirata di regressione: 61 passed in 26.16s. Non sommare i due conteggi: non è documentato qui il perimetro esatto e l'eventuale sovrapposizione.
- Una sessione più ampia interrotta non è considerata superata.
- TypeScript mirato (assemblyClasses.ts, mechanical.ts, api.ts): log senza errori.
- `npm run check`: fallito per `svelte-kit: not found`. GUI non verificata nel browser.
- Esempio Python: 8 STEP esportati, reimportati, verificati validi e volume concordante entro 1e-5 mm³; 8 STL esportati.
- Backend isolato: CadQuery/OpenCascade reali; SQLModel sostituito da Pydantic tramite shim esterno. Non certifica API HTTP o database.

## Revisione
Riutilizzati TimelineKernel, AccessKernel e MechanismKernel; nuova ricetta tipizzata condivisa dal servizio meccanico, dal bridge Python e dalla libreria assembly. Il modello non introduce un secondo motore CAD. Verificati allineamento piloti/fori, camere diseguali, passaggi personalizzati, compatibilità fra interfacce, porte aperte/chiuse, collisioni campionate durante movimento, disposizione di stampa, conservazione ID OOP e rollback su parametri incompatibili. Le liste geometriche sono mantenute nella definizione e non trattate come quote scalari.

## Rischi e limiti
Controllo campionato, non continuo. Il collegamento è una traslazione calcolata per coppia, non un vincolo persistente; una modifica può richiedere riallineamento. Un solo maschio +X e femmina -X, sezione comune, camere rettilinee e coperchio avvitato. Nessuna prova fisica, anti-fuga, ventilazione o tenuta. Non sono inclusi viti reali, display e sistemi di idratazione. Rimangono aperti isolamento Python, persistenza reale, build, HTTP, browser e regressione integrale. Revisione mirata, non audit completo.
