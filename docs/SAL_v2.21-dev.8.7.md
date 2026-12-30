# SAL — v2.21-dev.8.7

- Implementato: ancoraggi opzionali dell'inserto a guide; 2–12 posizioni XY, fori passanti CAD, piloti ciechi +Z nel fondo interno, quote della testa, controllo spazi e margini conservativi. Resta `anchored=false`: predisposizione geometrica, non ritenzione fisica.
- Implementato: sportello rettangolare removibile su apertura esistente e bordo planare superiore +Z; contorno effettivo, sovrapposizione, pilot/passanti, rimozione verticale con viti rimosse; non crea una nuova finestra.
- Integrati: estensione retrocompatibile API seal-insert, modelli TypeScript, pannello sorgente GUI e approvazione export; ricalcolare vecchi token. Originale non sovrascritto.
- Demo: due operazioni successive sul corpo organico già aperto, sei piloti ancora ciechi; 2 STEP, 4 STL e 6 GLB reimportati; area apertura 2010,7792 mm²; asportazione aggiuntiva totale 108,3991 mm³. Nessuna intersezione CAD tra inserto e sportello.
- Verificati: 15 test dedicati + 519 regressioni, 534/534 nella suite mirata cumulativa.
- Residui: nuova apertura su parete curva, cerniera/ponte con guarnizione e porte, giunti orientabili, ferramenta, montabilità e prove fisiche; preservare backlog dev.9 (gyroid/TPMS, densità, materiali, stampa), UI completa e provider live.
