# Verifiche v2.21-dev.7

- Suite mirata cumulativa: 385/385, 16 nuovi test e 369 regressioni. Esecuzione finale 87,55 s; `PYTHONPATH=/tmp/f214shim bash docs/VERIFICATION_v2.21-dev.7-suite.sh`. SQLModel assente: shim di test esterno `from pydantic import BaseModel; SQLModel=BaseModel`, non incluso. Non è una suite integrale né una verifica DB.
- 16 test dedicati: volumi analitici, porte CAD libere, distributore, grafi invalidi, porta non perpendicolare, conservazione primitive/BIN/texture, winding, taglio in sezioni, separazione da vani elettronici, input e margini invalidi, esportazione ZIP, route e archivio. Log dedicato e cumulativo in questa cartella.
- Primo tentativo STEP del tubo T non valido dopo reimportazione, benché valido in memoria. Risolto fondendo i rami collineari prima della costruzione e omettendo sfere ridondanti. Export ora rifiuta STEP/STL non validi dopo reimportazione. Esecuzione finale dei test e demo riuscita.
- Demo: 3 STEP validi; 6 STL chiusi, orientati, volume positivo; 3 GLB derivati reimportati. Il distributore in sezione è una geometria reale tagliata, non uno screenshot. Preview CPU in examples/fluidic-demo. Volumi e ricetta nel report.json. Il lume separato non è un pezzo da stampare.
- Controllo TypeScript mirato al client API e modelli: exit 0. `npm run build`: exit 127, Vite non installato. Componenti Svelte non collaudati nel browser.
- Nessuna verifica fisica, idraulica o strutturale, nessuna certificazione di tenuta/pressione/portata. Canale organico sigillato. Nessuna chiamata a Tripo, nessun credito consumato.
