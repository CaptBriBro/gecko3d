# SAL — v2.21-dev.7.1

- Implementato: sweep CAD con archi circolari tangenti, raggio parametrico, diametro uniforme, controllo tangenza/ingombro/volume, due bocche, kit STEP/STL reimportato.
- Implementato: riduttore coassiale con diametri indipendenti, transizione conica e collari; spessore radiale e spessore normale nominale, sonde alle bocche, export verificato.
- Implementato: condotto passante organico rettilineo o curvo su sorgente chiusa, con due bocche, connettività raster e protezione dei vuoti chiusi e delle scatole dichiarate, sezioni e parent_id. Derivato neutro; originale texturizzato conservato. Non riapre direttamente un vecchio canale sigillato.
- Integrati: due API multipart e pannello Svelte separato, modelli TS, documentazione e demo.
- Verificato: 410 test mirati (25 nuovi + 385 regressioni), 4 STEP, 8 STL e 3 GLB derivati reimportati. Nessun credito remoto.
- Residui fluidici: booleane mesh esatte/UV, porti e diametri variabili per ramo, reti curve ramificate, guarnizioni/ritenzione, serbatoi/pompe/valvole, simulazione idraulica, prove fisiche. Residui storici e requisiti utente conservati. Prossimo: v2.21-dev.8 integrazione CAD/ECAD/mesh e giunti.
