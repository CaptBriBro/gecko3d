# Verifica mirata — v2.19.0-dev.18

Base: dev.17.4 completion, 2013 file. Cambiamenti: `xyz_ports.py` (DTO e kernel), aperture nelle ricette `box_closure` e `modular_nest`, `tube_adapter`, coordinate Y superiore e foro inferiore opzionale della torre, tappo superiore opzionale; registro AssemblyClassService, MechanicalCommand, MechanicalService, Python bridge, tipi e wizard. Nessuna modifica di schema DB. Le impostazioni di default conservano la geometria legacy (nessun foro Z nei box, torre con tappo e senza foro inferiore).

## Eseguito
- 27 test finali superati (19 nuovi dedicati e 8 regressioni torre), CadQuery/OpenCascade reali e shim SQLModel=Pydantic BaseModel. Log incluso.
- 11 regressioni mirate su quote invalide, posa stampa, ricetta senza rialzi: superate in sessione separata. Non sovrapposte ai 27 test precedenti.
- Regressione estesa su chiusure, formicai e livelli interrotta dal limite di esecuzione. Non certificata, non sommata. L'esecuzione parziale non dimostra l'assenza di errori nei test non conclusi.
- Due progetti dimostrativi OOP, 14 STL e 14 STEP; tutti gli STEP reimportati, validi e volume concordante entro 0,0001 mm³. Intersezione massima fra solidi nella posa nominale 0 mm³ in entrambi i progetti. I file STL sono esportati, non reimportati per una verifica di validità mesh.
- TypeScript mirato ai modelli: superato. `npm run check` e `npm run build` non eseguibili: mancano svelte-kit e vite. Nessun test browser.

## Revisione del codice
Il taglio usa lavorazioni canoniche e riutilizza le verifiche di materiale e interferenza B-rep. Le quote sono limitate nei DTO; il codice rifiuta una sede senza bordo minimo, fori sovrapposti, profondità di innesto maggiore della sede, raccordo troppo sottile, o passaggio localmente ostruito. Le liste `vertical_ports` sono escluse dagli override scalari OOP in entrambi i percorsi di normalizzazione. `vertical_connection_plan` non muta il progetto: restituisce pose da applicare esplicitamente e indica l'eventuale tappo escluso. Gli esempi non includono sostegno strutturale, il raccordo è destinato solo a comunicazione/centraggio nominale. La verifica di accesso per le aperture è una sonda locale di 2 mm, non un grafo di raggiungibilità biologica. Campionamento di 5 pose per ogni fase, non verifica continua o montaggio completo. Sedi sul coperchio pieno/lastra e fondo; niente chiusure mobili, né automatici raccordi laterali nuovi. La lista è ancora nella definizione classe.

Restano non verificati: regressione integrale, build GUI, SQLModel reale/persistenza e migrazioni, sicurezza Python, API HTTP end-to-end, prestazioni, prove fisiche e sicurezza anti-fuga. Il progetto non è una beta pronta per animali o per deployment pubblico.
