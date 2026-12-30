# SAL — v2.21-dev.8.5 (Organic Ports, primo incremento)

- Implementato: ricetta a U in mm locali, due porte inferiori aperte, curve tangenti, margini conservativi rispetto al vano e alla gola, taglio planare con tre contorni e limite di volume asportato, UV sulle zone esterne non lavorate.
- Implementato: raccordi indipendenti con innesto, lume passante, flangia e gola anulare per proxy guarnizione. Compressione/riempimento nominali; sonde di luce e controllo impronta della flangia.
- Integrato: API studio/preview/export, snapshot e conferma, modelli TS e pannello sorgente GUI, kit con STEP/STL reimportati e GLB. La sorgente resta invariata.
- Demo: 2 bocche Ø4 mm, lume raccordi Ø2 mm, interasse 36 mm, lunghezza utile CAD 90,8496 mm; volume lume nominale 1141,6492 mm³; compressione 20%, riempimento 87,5%; 271709,7002 mm³ asportati dal corpo, taglio incluso. 24 geometrie reimportate.
- Residui: serraggio e ritenzione raccordi, guarnizioni commerciali, integrazione cerniera/guarnizione/clip, supporti fissati e sportelli. Tenuta e pressione non certificate. Conservare tutti i residui precedenti e la fase Manufacturing successiva.
- Suite definitiva: 508/508, 15 nuovi + 493 regressioni; TypeScript mirato riuscito. SQLModel shim, Vite/browser assenti, non test integrale né prova fisica.
