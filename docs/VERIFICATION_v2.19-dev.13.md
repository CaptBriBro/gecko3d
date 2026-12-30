# Verifiche e revisione mirata — v2.19.0-dev.13

## Risultati realmente eseguiti
- Sessione intermedia: 99 test superati in 177,71 s su lid stack, formicai, scatole, raccordi e classi assembly (prima del completamento della rete e delle ultime due estensioni della chiusura).
- Sessione rete persistente: 4 test superati in 106,60 s (catena X, collegamento Y, serializzazione, rilascio, rollback per interfaccia incompatibile, porta occupata, ciclo e posizione incoerente al load).
- Sessione finale: 34 test superati in 58,69 s su lid stack, classi assembly e formicaio base, incluse le ultime estensioni `frame_holes` e gioco lastra indipendente. Quattordici test dedicati alla nuova chiusura; quattro dedicati alla rete, per 18 nuovi casi in totale. Le sessioni si sovrappongono: non sommare i risultati come suite integrale.
- TypeScript mirato modelli meccanici, assembly, client API e spline: superato (`tsc`, exit 0). Il tentativo `npm run check` termina con `svelte-kit: not found`; non costituisce un controllo completo dei componenti Svelte.
- 14 solidi STL e 14 STEP esportati in tre progetti; 14 STEP reimportati validi con volume concordante entro 1e-4 mm³. I tre JSON demo si caricano nel modello finale. Immagini ricavate dagli STL esportati.

## Revisione del codice
- Nuovo kernel condiviso `LidStack`: valida contorni, quote, margini di sovrapposizione e scassi, mantiene le modalità precedenti. I piloti non partono più dalla sommità originale del corpo quando il coperchio è incassato; verifica esplicita del materiale residuo. Evitata duplicazione della geometria nei wizard.
- La nuova guida e la finestra non devono invadere i fori per le viti. Le porticine sono controllate in cinque pose anche contro la lastra. I nuovi parametri e le posizioni personalizzate entrano nello schema tipizzato; le liste restano nelle ricette. Gestione delle liste XY non valide nel wizard; nessun impiego silenzioso di dati non validi nella nuova ricetta.
- Rete: separazione della compatibilità nominale (domain) dalla verifica B-rep campionata (kernel). Riconciliazione dopo la propagazione parametrica, su copia; controlli parent-first, cicli e porta già occupata. Geometria finale dei moduli partecipanti verificata quando la rete cambia. Le interferenze con oggetti estranei e le traiettorie degli altri rami non sono verificate.

## Limiti / gate beta
CadQuery 2.8.0 e OpenCascade reali; SQLModel sostituito soltanto nell'ambiente isolato dei test con shim Pydantic. Non verificati SQLModel reale, API HTTP end-to-end, installazione frontend, compilazione SvelteKit, browser, regressione integrale o deployment. Console Python non isolata: uso locale fidato, non esporre pubblicamente. Revisioni mirate, non audit esaustivo. Niente prova fisica di resistenza, tenuta, anti-fuga, ventilazione, idratazione, trasparenza o compatibilità con animali. Cornice e lastra concentriche, montaggio dall'alto; supporto di un solo genitore per modulo, rete di traslazioni X/Y, max 12 moduli collegati. Non ancora generalizzata ai case automatici ECAD. Le transazioni sono atomiche in memoria, non nel database.
