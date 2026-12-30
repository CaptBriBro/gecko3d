# Verifiche v2.21-dev.5

Suite finale 329 passed in 73.99 s: 17 nuovi test guscio + 8 nuovi test griglia + 295 test suite precedente + 9 regressioni aggiuntive di `test_face_attachment`. Log completo allegato. Test Python con CadQuery/OCP, Shapely, scipy, trimesh, scikit-image effettivi. SQLModel non disponibile: shim esterno di Pydantic BaseModel per DTO, non incluso nel progetto. Nessun test DB reale. Il file suite elenca i moduli eseguiti. Non è regressione integrale.

Guscio: verifica originale, materiali/UV, orientamento, volume, limiti griglia, scala, rinforzi, rifiuto mesh aperta/già cava, passaggio anulare e API preview/salvataggio. Demo due GLB/STL chiusi e reimportati; bilancio volume delle metà 26589.94 mm³; stima distanza condizionale 3.789 mm rispetto a 3 mm richiesti. Non verifica autointersezioni globali, spessore esatto o tenuta. Interno approssimato: il guscio risparmia meno materiale di un offset esatto. Esterno preservato.

Griglia: verifica 3 pattern B-rep, volume, cornice e densità, profondità errata, fori preesistenti, contorno circolare, riferimento laterale e aggiornamento/rimozione con rollback, parete opposta intatta. 3 STEP validi reimportati e 3 STL chiusi e orientati; approssimazione STL circolare dichiarata. Test di anteprima e ricetta tramite Bridge/MechanicalService; sorgenti GUI non eseguiti. Nessun calcolo strutturale.

TypeScript mirato client API/modelli exit 0. Build Vite non riuscita (vite non installato). Browser e WebGL non collaudati; OAuth/Tripo e ngspice live non verificati. Nessun credito remoto consumato. Prove fisiche e integrazione completa DB ancora aperte.
