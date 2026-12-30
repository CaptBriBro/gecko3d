# Verifiche v2.6 — Profili albero e posa pignone-cremagliera

- 12 test nuovi distinti superati, in tre esecuzioni concluse: 7 test (aree analitiche dei profili, giochi, rigenerazione, equivalenza script/LLM e cremagliera); 4 test (elicoidale, conico, pulegge e pignone); 1 test planetario. Tutti usano CadQuery/OpenCascade reale e uno shim esterno di SQLModel basato su Pydantic; non verificano il DB reale.
- Esecuzione combinata `test_shaft_motion.py test_drives.py` interrotta per timeout dopo 18 indicatori di esito positivo, senza riepilogo. Non è considerata una regressione completata.
- 52 componenti Svelte compilati individualmente, zero warning/errori del compilatore; non è una build SvelteKit o un typecheck TypeScript.
- 8 progetti dimostrativi, 10 solidi validi, 10 STL e 10 STEP. Render delle tessellazioni B-rep, non immagini concettuali. La cremagliera è stata verificata a -30°, 0°, +30° senza compenetrazione rilevata.
- Verificati volume del taglio semicircolare esatto, faccia cilindrica, gioco nominale e rifiuto di profili troppo grandi per la radice.

## Limiti
Il foro D usa cilindro intersecato con semispazio piano; il gioco è nominale e non rappresenta un offset uniforme negli spigoli. Per quadrato/esagono la quota è tra facce. Planetario: profilo personalizzato solo sul solare. Le coppie di ruote condividono il profilo; un foro indipendente per ruota richiede generatori separati. La posa pignone-cremagliera non è un vincolo cinematico permanente né un controllo continuo; nessuna verifica di resistenza, fatica, accuratezza dimensionale di stampa, o ingranamento industriale. Iride, vite senza fine e vite di avanzamento non sono state completate in questo incremento. Persistenza SQLModel reale, build completa, browser e provider LLM effettivo non verificati.
