# Forma Maker Studio v2.4 — verifiche

- Regressione backend escluso test_api.py: 171 passed in 110.45 s, exit 0 (log `/tmp/forma24/regression.log`). Shim esterno SQLModel=Pydantic BaseModel per test isolati, non incluso nel pacchetto.
- Sei nuovi test: coppie multiple, aggiornamento/rimozione, incompatibilità atomica, cerniera + snap, partner multipli, riallineamento catena dopo ridimensionamento, istanze indipendenti e perni derivati. Confronto API Python Bridge/servizio nel caso aggiornamento.
- Compilazione individuale 52 componenti Svelte: zero errori e warning del compilatore; Node segnala warning del package esterno. Non è un typecheck né una build SvelteKit completa.
- Demo: 9 solidi B-rep validi, 9 STL e 9 STEP, massimo volume di intersezione 0 mm³. Quattro giunzioni per gruppo, originale e due istanze; larghezze 60 e 70 mm. Vista separata solo illustrativa, non traiettoria di montaggio.
- Limiti: gruppi con più coppie soltanto in posa chiusa; per aprire o separare occorre rimuovere i vincoli aggiuntivi. Riallineamento esplicito per corpi autonomi. Classi snapshot solo coppie interne alla stessa istanza, non fra istanze. Non verificate elasticità, stampa, resistenza, browser, provider LLM effettivo, persistenza SQLModel e build completa. Nessun solver continuo delle collisioni.
