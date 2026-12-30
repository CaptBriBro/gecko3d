# SAL — v2.21-dev.7

- Implementato: ricetta rete idraulica ad albero, nodi, rami rettilinei, diametro e parete, distanze minime, giunzioni CAD locali, tubo indipendente, blocco distributore con porte esplicite; verifica del volume e sonde CAD alle bocche. Esportazione ZIP con reimportazione STEP/STL obbligatoria.
- Implementato: canali organici sigillati, controllo conservativo di separazione dalla superficie e dai vani preesistenti, preservazione UV/texture, ricetta e parent_id, sezioni di anteprima; API e pannello sorgente GUI.
- Demo: 3 bocche, 60 mm centrolinea, lume CAD 732.649 mm³; corpo T 2112.613 mm³; distributore 63267.351 mm³; canale organico 37.677 mm³ rimossi, 12 mm lunghezza. 3 STEP, 6 STL, 3 GLB derivati reimportati. Nessun credito remoto.
- Residui: porte su mesh, curve tangenti e raggi di piega, reti cicliche/diametri variabili, pompe, valvole, raccordi e serbatoi, simulazione idraulica, guarnizioni, integrazione CAD/ECAD e prove fisiche. Conservati tutti i residui storici.
