# SAL — v2.21-dev.8.4

- Implementato: gola perimetrale rettangolare continua a due profondità, riferimento guarnizione libera e proxy installato a volume costante, controllo inviluppi e margini, bilancio volume e sonde sulle due metà, texture conservata nelle superfici non lavorate.
- Implementato: rete idraulica sigillata opzionale sotto la cartuccia, con margini dal vano e dalla gola; non ancora porte effettive o tenuta. Cartuccia, appoggi e studio ECAD ricalcolati.
- Implementato: inserto CAD separato a due guide in guscio già aperto, verifica geometrica di accesso verticale e fondo planare; non ancorato.
- Implementato: API studio/preview/export con snapshot e conferma, modelli TS, pannello Svelte nei sorgenti, esportazioni verificate e demo.
- Test dedicati 15/15 e cumulativi mirati 493/493; 6 STEP, 8 STL, 6 GLB reimportati. Residui: combinare guarnizioni, cerniere, magneti e clip; fissare i supporti, aperture e raccordi idraulici, verifica fisica e materiali. Prossimo incremento dev.8.5 per interfacce idrauliche e combinazione delle chiusure, prima di dev.9.
