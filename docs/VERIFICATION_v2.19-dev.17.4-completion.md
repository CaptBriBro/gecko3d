# Revisione e verifiche — dev.17.4 completamento

Revisione 2.19.0-dev.17.4+completion.1. Revisione mirata delle modifiche, non audit completo.

## Esito finale
- 71 test mirati superati in 120,69 s; 17 nuovi (11 cartuccia/ricetta, 6 strutturali) e 54 regressioni. Un'unica sessione finale sul codice definitivo. Log allegato.
- CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito esclusivamente nei test da uno shim Pydantic BaseModel esterno al progetto. Non sono test di persistenza DB.
- 18 solidi STL e 18 STEP esportati; 18 STEP reimportati, validi e volume concordante entro 0,0001 mm³. Entrambi gli assemblaggi hanno intersezione massima per coppia 0 mm³. Vedere examples/quick-lock-completion-demo/results.json.
- TypeScript mirato ai modelli mechanical.ts e face.ts: exit 0. Check SvelteKit e build Vite bloccati (eseguibili mancanti, exit 127); nessun test browser.

## Modifiche e revisione
- Profilo baionetta condiviso; variante protetta con tasca a quota bloccata. Verifiche campionate di pressione, rotazione e sollevamento. Nessuna molla/detent: la quota bloccata va mantenuta manualmente e la protezione non è garantita da vibrazioni o gravità.
- Perno trattenuto da due metà di ponte, verificato geometricamente dopo montaggio; due viti lunghe necessarie, non modellate. Il ponte si può smontare. Il perno strutturale non è imperdibile.
- Quattro perni strutturali a baionetta per chiave, prove su X/Y e su box generici. Compatibilità dei vecchi fermi a vite mantenuta. Coperchio a filo necessario per questo sistema di inserimento dall'alto.
- Cartucce nelle ricette box e formicai: scasso e piloti, riferimenti ricostruiti, ID per lato/ruolo stabili, controlli di collisione e rollback. Una per lato; posa assembly; direzione di estrazione up/down. Liste nella ricetta, non per istanza.
- Cache LRU di 32 ricette validate, copie dei dati, non solidi mutabili. Conservazione dei ruoli storici e controlli degli ID nell'aggiornamento.

## Limiti e gate aperti
Integrazione automatica ECAD, liste per istanza, più porte per lato, detent/molla, prove fisiche di tenuta, resistenza, fatica, stampa e anti-fuga non completati. Nessun test integrale, sicurezza o persistenza reale verificati. Non usare con animali vivi prima di validazione fisica. Prossimo incremento dev.18; i residui restano espliciti in roadmap.
