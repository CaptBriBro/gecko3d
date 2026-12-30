# SAL v2.21-dev.4

- Implementato: kernel CAD cerniera a tre pezzi, perno, giochi, fori, guida a coda di rondine a due pezzi (Python).
- Implementato: associazione di un kit cerniera a un pivot non radice con scala mm e frame destro deterministico; verifica SHA256 e rig. Studio, anteprima GLB texturizzata non distruttiva, ZIP STEP/STL e ricetta; API e pannello sorgente GUI.
- Verificato: due kit, cinque pezzi STEP + STL reimportati e STEP composto, 13 pose cerniera (-90..90°), 7 pose guida (-15..15 mm). Collisione della cerniera a 180° rilevata nei test. GLB originale 5 parti/5640 triangoli; overlay 8 nodi mesh, buffer originale e texture conservati.
- Residui: attacco effettivo alla mesh, collisione mesh/CAD e verifica continua, ritenzione perno e arresti guida, giunti sferici/cardanici/motorizzati, rig prismatico, cronologia persistente e applicazione al progetto CAD. UI/browser, OAuth live, SQLModel reale, regressione integrale e prove fisiche ancora aperti.
- Requisiti preservati: Tripo MCP, segmentazione locale/remota, texture, forme organiche svuotabili, camere e sedi per elettronica e tubazioni idrauliche.
