# Verifiche — v2.22-dev.2

## Test effettivi

- Suite cumulativa mirata: 654/654 in 285,15 s (637 precedenti + 17 nuovi). Eseguita sulla prima variante del nuovo coordinatore, prima di aggiungere all'export gli input originali, il contesto, i campi root del manifest e i quattro test aggiuntivi.
- Variante finale: 21/21 test dedicati in 15,11 s. Quattro casi aggiuntivi: cambio asset/scala e altro progetto, errore elettrico bloccante, report del kit divergente, concatenamento guscio→griglia. Verifiche del contenuto ZIP estese agli input originali. Totale 658 casi distinti in due esecuzioni; non una suite unica 658/658 sulla variante finale. I motori preesistenti non sono stati modificati.
- Comandi: `PYTHONPATH=/tmp/f93shim bash docs/VERIFICATION_v2.22-dev.2-suite.sh` e `PYTHONPATH=/tmp/f93shim:backend python -m pytest -q backend/tests/test_unified_workflow.py`. SQLModel assente: shim di test esterno `from pydantic import BaseModel; SQLModel=BaseModel`, non incluso. Nessun test DB reale o suite integrale del repository.
- Copertura: catena mesh→analisi→3MF, catena progetto→progetto, due rami da radice comune, rifiuto cicli/forward reference, ID non validi, riferimento a output di tipo errato, patch incompleta, approvazioni obsolete, stato progetto misto, consenso provider simulato, HTTP schema/review/preview/export, assenza di scritture persistenti e preservazione del sorgente. Controllo hash identico tra anteprima ed export. I token non sono credenziali di autenticazione.

## Dimostrazione

Cinque nodi manuali approvati: modifica posa U2 a X22 Y5 e 90°, parete case 2,2 mm e rigenerazione dei due solidi; reticolo Gyroid drenato; analisi; preparazione 3MF; ramo indipendente tubo curvo. Le geometrie CAD e organica restano distinte: non è una dimostrazione di assemblaggio fisico congiunto. SHA-256 dell'output reticolo `69061d72eb39b69abc1dbf2dcb2ac478bac3516b9c906b72397d1d7fb5ad3bee` coincide con l'input di analisi e print. 13 geometrie reimportate: 4 STEP, 5 STL, 3 GLB (input, derivato, sezione), 1 3MF. 13,014% volume rimosso (4.872,615 mm³), due drenaggi Ø6, tutti i nuovi vuoti comunicanti sulla griglia, 5,814% voxel materiali segnalati per spessore di 3 mm, 3MF 64×44×42 mm, tubo 55,707963 mm. L'originale e il progetto sono rimasti invariati, nessun asset pubblicato. Il kit ha 16 file, inclusi due kit terminali ZIP, input e manifest; CRC verificato. Il rendering è CPU su geometrie reali con colori neutri, non screenshot del browser.

## Residui

TypeScript modelli e client API: exit 0. `npm run build`: exit 127, Vite assente. Componenti Svelte non collaudati; nessun provider reale, Tripo live, SQLModel reale, ngspice o slicer eseguito. Nessun credito remoto consumato. I risultati geometrici non certificano la stampabilità, resistenza, tenuta o montaggio. Nessun import transazionale, cache persistente, variabili di report nei parametri successivi o replay protetto da autenticazione. Vedi manuale e roadmap.
