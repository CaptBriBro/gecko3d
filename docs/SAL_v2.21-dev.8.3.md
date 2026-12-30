# SAL — v2.21-dev.8.3

- Implementato: fianco piano +X controllato, cartuccia e split ricalcolati, cerniera CAD con adattatori esterni e piloti ciechi realmente ricavati nella mesh, UV sulle facce non lavorate. Interferenze CAD e semispazi hardware/guscio campionati a 0–90°. Opzionale ponte removibile con due fori e due piloti aggiuntivi, da smontare prima dell'apertura.
- API studio/preview/export, ricetta SHA-256 e approvazione, pannello Svelte nei sorgenti. Kit separato GLB/STEP/STL, cartuccia inclusa; nessuna modifica dell'asset originale. Demo: 3 GLB, 9 STEP, 11 STL reimportati. 11 riferimenti CAD/ECAD, 7 pose, 4 piloti.
- Verificati 478 test cumulativi mirati (11 nuovi + 467 regressioni); 11/11 test dedicati finali.
- Non ancora collaudati: viti effettive, ritenzione perno e ponte, portata/carichi/tenuta, browser e DB reale. Il fianco è fisso +X, il taglio può essere esteso; nessun posizionamento automatico e nessun ripristino UV sul fianco lavorato.
- Prossimo dev.8.4: guarnizioni, supporti in gusci già cavi, integrazione idraulica ed elettronica, combinazione clip/chiusure, altri giunti; poi Manufacturing. Tutti i residui precedenti conservati.
