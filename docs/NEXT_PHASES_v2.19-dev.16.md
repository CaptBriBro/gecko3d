# Prossime fasi — piano proposto dopo v2.19-dev.16

Le numerazioni intermedie sono indicative e non dichiarano sviluppi completati. Ogni fase richiede codice, test, esempi riproducibili, documentazione e ZIP completo.

| Fase | Risultato atteso | Criteri di accettazione |
|---|---|---|
| dev.17 | Chiavi ad accesso dall'alto con fermo e presa; cartucce-porta indipendenti, tappi ciechi, compatibilità tunnel | Inserimento/estrazione campionati con coperchio, accesso alla presa, rifiuto interferenze e disallineamenti; prove fisiche da svolgere |
| dev.18 | Attacchi passanti in Z, adattatori circolari tubo/torre/box | Posizione X/Y e diametri parametrici, sedi e aperture coordinate nei pannelli; compatibilità e passaggio geometrici verificati |
| dev.19 | Torre a nucleo organico, camere 3D e accessi laterali | Altezza dei livelli indipendente, passaggi e camere configurabili; validità B-rep e percorso geometricamente connesso |
| dev.20 | Arena esterna, base modulare, pareti trasparenti nominali, accesso removibile | Pannelli/sedi/fissaggi e connessione ad almeno un box, verifica interferenze |
| dev.21 | Ventilazione, idratazione evoluta e sensori | Griglie, sedi per rete, serbatoi/stoppini, alloggiamenti display e cablaggi; prove fisiche di tenuta e anti-fuga non sostituibili dal CAD |
| dev.22 | Rete persistente multidimensionale, chiavi e istanze | Riallineamento X/Y/Z, guardrail di ciclo, rifiuto configurazioni incompatibili e rollback; liste geometriche per istanza, rotazioni figli |
| dev.23 | Fissaggi universali e chiusure | Guarnizioni, sedi dadi, inserti filettati, svasature, aperture multiple; integrazione coperchi avanzati nei case ECAD |
| v2.20 | Advanced Electronics & PCB | DRC, netlist, routing, PCB, export produzione, avanzamento SPICE |
| v2.21 | Print & Manufacturing Studio | Tolleranze, orientamento, materiali, sezionamento, montaggio, provini e validazione fisica |
| v2.22 | Unified AI Designer | Operazioni strutturate, approvazioni, compatibilità provider, isolamento script |
| v2.23 | GUI completa | Editor grafici e CAD/ECAD verificati nel browser, interazione e recupero errori |
| v2.24 | Stabilizzazione e qualità | Regressione integrale, installazione, API HTTP, persistenza reale, sicurezza, backup e prestazioni |
| v3.0 | Beta installabile | Solo dopo gate di accettazione, nessun difetto bloccante, test end-to-end, installazione riproducibile e verifica dei requisiti |

## Priorità parallele critiche
Non rinviare la build SvelteKit, SQLModel reale, migrazioni DB, isolamento della console Python e autenticazione/isolamento utenti. Evitare l'esposizione pubblica del prototipo non protetto. Per il formicaio: nessuna prova geometrica equivale a sicurezza biologica; prima dell'utilizzo con animali occorrono validazione fisica, anti-fuga, aerazione, materiali e idratazione appropriati.
