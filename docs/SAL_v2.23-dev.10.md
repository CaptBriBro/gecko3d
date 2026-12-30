# SAL — Forma Maker Studio v2.23-dev.10

## Consegna corrente
- Salvataggio esplicito e ripresa locale delle quote per tre attività guidate (pezzo CAD, scatola con coperchio e contenitore elettronico con aperture). Una bozza per attività e per progetto. Salvataggio anche incompleto; non conserva risultati, approvazioni, asset o circuito. Ripresa diretta da Inizia qui, percorso corrente e ritorno ai componenti, avviso di modifiche non salvate. Conferma sostituzione/eliminazione, rilevamento dati corrotti e conflitti già visibili fra schede. Nessuna transazione multi-tab o backup server.
- Ricalcolo obbligatorio alla ripresa; modifiche successive invalidano anteprima e consenso del case. Revisione del progetto mostrata come metadato di avviso, non garanzia di identità del contenuto. Nessuna modifica automatica del progetto.
- 116/116 test Node (12 nuovi + 104 regressioni); 42 backend passati (3 nuovi + 39 regressioni) e 1 saltato per SQLModel mancante. 158 passati complessivi, non regressione globale. TypeScript mirato riuscito. Vite assente; Svelte, browser e usabilità non collaudati. Demo: contenitore a tre componenti, 67,3 × 31,32 × 23 mm, due accessi; ricetta identica alla dev.9, due solidi coincidenti, 2 STEP e 2 STL reimportati. Storage simulato nella demo.

## Stato generale
Motori CAD/ECAD/Organic, contenitori, giunti, griglie, fluidica, reticoli TPMS, manufacturing, workflow AI persistenti, evidenze, percorsi guidati e accessi CAD: incrementi storici conservati. La nuova persistenza guidata è limitata al browser, non al database progetto. Non è beta. Restano aperti build reale e browser, usabilità, backup portabile, import atomico, cache/revisioni, invalidazione per rami, SQLModel reale, provider/Tripo live, ngspice, slicer e prove fisiche. Nessuna percentuale globale arbitraria.

## NEXT STEP — v2.23-dev.11 (gate verso v2.23)
Priorità al collaudo di avvio e installazione riproducibili, build Svelte reale, flussi end-to-end con utenti non esperti e recupero errori. Consolidare la navigazione fra lavoro guidato e workbench, backup portabile delle bozze e del progetto con verifica della provenienza. Non dichiarare v2.23 definitiva finché i gate non sono superati. Poi v2.24 stabilizzazione e sicurezza e v3.0 beta subordinata ai collaudi. Semplicità requisito permanente; tutti i residui precedenti restano in backlog.
