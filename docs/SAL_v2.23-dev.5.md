# SAL — Forma Maker Studio v2.23-dev.5

## Consegna corrente
- Contenitore con coperchio guidato da Inizia qui: scelta appoggiato, scorrevole, scatto, cerniera; misure esterne corpo, spessori, gioco e raggio angoli regolabili. Vano teorico esplicitamente distinto da spazio utile. Vista montata/separata; STEP/STL di kit o singoli pezzi indipendenti. Motore meccanico esistente, non una nuova implementazione geometrica. Originali/progetto non modificati.
- Elettronica: proposta tra due contatti liberi di componenti già inseriti, ERC sul candidato, avvertenze/specifiche non confermate, consenso e confronto CAS prima di applicare al progetto in memoria. Rifiuto di errori ERC, pin già usati e progetti spaziali. Nessuna simulazione o garanzia di sicurezza.
- 72/72 test frontend (10 nuovi + 62 regressioni) e 29/29 backend mirati (5 nuovi + 24 regressioni; 12 deselezionati), per 101 test. Quattro kit effettivi, 9 pezzi, 18 geometrie STEP/STL reimportate. Non regressione globale. SQLModel assente (shim esterno); Vite assente, build exit 127. Nessun test browser, usabilità reale, provider o deployment.
- Prima esecuzione backend: 28 passati e 1 fallito per soglia STL troppo stretta (0,000383 mm su cerniera). Test finale distingue B-rep con soglia 0,00001 mm da STL con soglia 0,001 mm; 29/29 passati. Nessun cambio del motore.

## Stato generale
Motori CAD/ECAD/Organic, griglie, giunti, TPMS, fluidica, manufacturing, workflow AI e checkpoint preservati. Interfaccia guidata estesa ma ancora sperimentale, non beta. Restano aperti inserimento componenti guidato, estensione reti, selezione derivati, porte grafiche, build e test utenti reali, import atomico, cache/revisioni, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Nessuna percentuale globale arbitraria.

## Next step — v2.23-dev.6
1. Inserimento guidato dei componenti con scelta dalla libreria e posa confermata; estensione delle reti esistenti senza duplicare i pin.
2. Selezione delle superfici dei derivati con verifica di provenienza, coordinate e scala; porte grafiche se compatibile con il controllo dipendenze.
3. Build Svelte, verifica browser e test con principianti non appena l'ambiente consente l'installazione delle dipendenze. Poi unificazione UI, v2.24 stabilizzazione e v3.0 beta subordinata ai collaudi. Tutti i residui precedenti restano aperti.
