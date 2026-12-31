# Forma Maker Studio — stato v2.23.0-dev.16, aggiornamento scenari, robot e piste (27/12/2026)

**Che cosa c’è di nuovo**
- **Menù** riordinati per argomento, con «Cerca»; **Tripo 3D** ha il suo menù; «Da foto…» apre Tripo e non più l’importazione.
- **Binari e terreno**: quando una pista incontra una collina o una roccia, il terreno si adatta (gallerie, trincee, terrapieni, sedi per i sostegni, portali di pietra) o i binari seguono il terreno, a scelta. [Scenari](SCENERY_KIT.md#binari-e-terreno)
- **Pezzi più grandi della stampante** divisi da soli con spine o chiavi a farfalla: scenari, robot, terrari.
- **Scenari**: 55 pezzi in 9 temi, 8 scenari pronti, posa con il mouse, alberi disegnati con i numeri. Le rocce a blocchi sono unite in un solo solido.
- **Terrari**: vaschetta su guide, distinta con disegno quotato dei pezzi e dei giunti, anche dalla scena. [Terrari](TERRARIUM_KIT.md)
- **Robot**: comandi da terminale o Wi-Fi collegati al programma dell’ESP32. [Robot](ROBOT_KIT.md)
- **Schema elettrico con simboli (31/12/2026)**: simboli IEC per resistenze, LED, diodi, batterie, pulsanti, potenziometri, motori, lampade e MOSFET; schede con i pin nell'ordine reale; simboli trascinabili e girevoli (posizioni in `Project.schematic`, comando `place`); fili tirati col mouse da pin a pin, tracciati ad angolo retto attorno ai componenti; masse e alimentazioni come simboli ed etichette; tensioni, LED e valori della simulazione dal vivo. La vista a blocchi resta come «Elenco pin». [Schema elettrico](SCHEMATIC_EDITOR.md)
- **Elettronica realistica nella scena 3D (31/12/2026)**: ESP32-C3 SuperMini, DevKit V1, nuove **DevKit 38 pin** ed **ESP32-CAM**; moduli MT3608, MP1584EN, TP4056 e PCA9685; batterie LiPo e 18650; servo, passo-passo e motori con le quote vere del catalogo robot. Serigrafia del pinout, connettori, chip con le scritte, LED che seguono la simulazione. Solo aspetto: non entra in solidi, stampe o export. [Firmware](FIRMWARE_ESP32.md#aspetto-3d)
- **Alimentazione e batterie (31/12/2026)**: LiPo 1S con misure configurabili, 18650, step-up MT3608, step-down MP1584EN, caricabatterie TP4056 con protezione, simulati nel circuito. [Firmware](FIRMWARE_ESP32.md#alimentazione-e-batterie)
- **Porte USB nel contenitore (31/12/2026)**: le schede della libreria dichiarano la porta USB e il «Contenitore per circuito» apre il foro da solo. L’ingombro dei servo ora comprende alette e squadretta; il PCA9685 non viene più scambiato per una scheda.

**Verifiche eseguite**
- Interfaccia: 347 test superati; `svelte-check` 5 errori e 5 avvisi, tutti precedenti.
- Schema elettrico (31/12): 355 test interfaccia superati (7 nuovi in `schematicSheet.test.cjs`); backend 469 test su schema, impronte, API, firmware e alimentazione: 461 superati, 8 falliti che falliscono identici anche sul codice di prima (consenso provider, workflow, export); 1 test nuovo per il comando `place` e l'impronta. `svelte-check` invariato (5 errori precedenti); build Vite riuscita; foglio Svelte vero compilato in una pagina di prova con 11 componenti della libreria e controllato a vista in Chrome headless (disposizione, fili, masse, simulazione dal vivo). Non provato nello studio dal browser con il backend avviato, né trascinamento e fili con mouse vero.
- Elettronica 3D e alimentazione (31/12): 348 test interfaccia superati; backend firmware, alimentazione, robot, contenitore guidato, bozze e progetti portabili 142 superati (7 nuovi in `test_power.py`); `svelte-check` invariato (5 errori precedenti); build Vite riuscita; render headless di schede, moduli, batterie e motori controllati a vista. Non provato nello studio dal browser né su componenti veri.
- Geometria: binari e terreno 18; divisione 30; terreno e alberi 70; terrari 299; piste 127 + 126, stampa divisa 13, esempi e core 67, acquatico 67; robot 42; scenari 131 + 15; temi 85 + 97 + 118; villaggio 88; castelli 95.
- Circa 70 combinazioni casuali di collina e pista, 34 delle quali con i solidi veri: un errore trovato (tessera coperta tutta dalla pista) e corretto.
- Nel browser: menù Tripo, posa di una collina sui binari, cambio di scelta, annulla.

**Limiti aperti**
- Nessun pezzo è stato stampato e nessun programma è stato provato su una scheda vera.
- Tripo non è stato provato con un account reale.
- L’adattamento richiede da 5 a 20 secondi. Passando da «Si adattano i binari» a «Si adatta il terreno» le quote della pista non tornano quelle di prima: si usa «Annulla».
- Colline a terrazze molto alte e ripide hanno gradoni irregolari.
- Pezzi divisi: al massimo 24 parti; pali cavi e listelli sottili si uniscono solo con la colla; un telaio di robot diviso è più debole.

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.15

Backup ZIP v3 piani spaziali aggiornati e snapshot checkpoint, impronte ribindate e originali preservati. 209 test mirati (134 frontend, 75 Python inclusi launcher). Demo quattro STEP/quattro STL reimportati. SQLModel/Vite e ibridi aperti. [Manuale](SPATIAL_BUNDLE.md) · [SAL](SAL_v2.23-dev.15.md) · [Verifiche](VERIFICATION_v2.23-dev.15.md) · [Roadmap](NEXT_PHASES_v2.23-dev.15.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.14

Registro persistente SQLite del restore, lock OS, proprietà namespace GLB, recupero esplicito offline con DB principale SQLite in sola lettura e controllo identità file. Due interruzioni reali prima/dopo commit; demo tre GLB preservati byte per byte se pubblicati. 207 test mirati (133 frontend, 55 backend, 19 launcher), 11 nuovi. Porta personalizzabile mantenuta. Non transazione globale, non recovery automatico da blackout. SQLModel/Vite, build, browser, Windows, UX e dipendenze spaziali aperti. [Manuale](RESTORE_RECOVERY.md) · [SAL](SAL_v2.23-dev.14.md) · [Verifiche](VERIFICATION_v2.23-dev.14.md) · [Roadmap](NEXT_PHASES_v2.23-dev.14.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.13

Avvio locale configurabile (8765 default, --port, FORMA_PORT, --ask, --check, --no-install) su Windows/Unix. Backup v2 STEP/PDF collegati, v1 conservato, deduplica e verifica geometrica/documentale. 196 test mirati, 30 nuovi; app ASGI di prova avviata realmente su porta alternativa, non app completa. Svelte, DB principale reale, Windows, browser, usabilità e recovery crash aperti. [Manuale](LAUNCH_AND_DEPENDENCIES.md) · [SAL](SAL_v2.23-dev.13.md) · [Verifiche](VERIFICATION_v2.23-dev.13.md) · [Roadmap](NEXT_PHASES_v2.23-dev.13.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.12

Backup ZIP progetto, misure, GLB e checkpoint geometrici compatibili. Restore con nuovo progetto, ID asset locali preservati, approvazioni/evidenze azzerate, import misure separato. 132 Node +34 backend superati, demo tre GLB e due ricalcoli identici. Non backup integrale: riferimenti STEP/PDF e spaziali e azioni non migrabili bloccati. Build, DB reale/browser/usabilità aperti. Prossimo dev.13: gate stabilità e migrazione dipendenze. [Manuale](PROJECT_BUNDLE.md) · [SAL](SAL_v2.23-dev.12.md) · [Verifiche](VERIFICATION_v2.23-dev.12.md) · [Roadmap](NEXT_PHASES_v2.23-dev.12.md)

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.11

Gestione progetti, copia di snapshot senza sovrascrittura, backup portabile di configurazione con SHA-256 e recupero singole bozze. 129 Node e 49 backend passati, 1 saltato. Demo nuova identità e geometria CAD coincidente, quattro file reimportati. Backup binari, Vite/browser e DB reale aperti. [Manuale](PORTABLE_BACKUP.md), [SAL](SAL_v2.23-dev.11.md), [verifiche](VERIFICATION_v2.23-dev.11.md), [roadmap](NEXT_PHASES_v2.23-dev.11.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.10

Ripresa delle misure guidate per CAD, scatola e contenitore elettronico con aperture; salvataggio client locale, riapertura dalla home e ricalcolo. 116 Node e 42 backend passati, 1 saltato. Demo CAD coincidente con dev.9, 4 file geometrici reimportati. Browser e DB reale aperti. [Manuale](GUIDED_DRAFTS.md), [SAL](SAL_v2.23-dev.10.md), [verifiche](VERIFICATION_v2.23-dev.10.md), [roadmap](NEXT_PHASES_v2.23-dev.10.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.9

Accessi CAD guidati esatti su contenitori elettronici semplici, riepilogo porte, margini, foro circolare e finestra, due accessi nel kit demo. 104 Node e 39 backend passati, 1 saltato; smoke HTTP isolato; Vite/browser e DB reale aperti. [Manuale](GUIDED_CASE_ACCESS.md), [SAL](SAL_v2.23-dev.9.md), [verifiche](VERIFICATION_v2.23-dev.9.md), [roadmap](NEXT_PHASES_v2.23-dev.9.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.8

Aperture rettangolari/ellittiche proiettate su gusci statici, selezione associata a hash/scala, checkpoint, editor avanzato con porte click-to-connect e modalità semplice predefinita. 98 test Node + 76 backend mirati superati; due workflow ZIP e quattro GLB reimportati. Vite/browser, SQLModel progetto e deployment aperti. [Manuale](GUIDED_OPENINGS.md), [SAL](SAL_v2.23-dev.8.md), [verifiche](VERIFICATION_v2.23-dev.8.md), [roadmap](NEXT_PHASES_v2.23-dev.8.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.7

Integrazione guidata: contenitore dimensionato sul layout elettronico con preflight, anteprima e export; griglia su derivato approvato con binding SHA-256 e scala persistito. 91 test Node e 46 backend mirati superati; demo 8 STEP/STL, 4 GLB (3 solidi, 1 riferimento). Vite/browser, SQLModel progetto e deployment aperti. [Manuale](GUIDED_INTEGRATION.md), [SAL](SAL_v2.23-dev.7.md), [verifiche](VERIFICATION_v2.23-dev.7.md), [roadmap](NEXT_PHASES_v2.23-dev.7.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.6

Elettronica guidata: ricerca libreria, inserimento con posa nominale, ERC e CAS, estensione reti già presenti senza duplicare pin. 82 test Node + 36 backend mirati, GLB di riferimento con 21 mesh reimportate. Selezione derivati/porte grafiche, Vite/browser, SQLModel e deployment ancora aperti. [Manuale](GUIDED_ELECTRONICS.md), [SAL](SAL_v2.23-dev.6.md), [verifiche](VERIFICATION_v2.23-dev.6.md), [roadmap](NEXT_PHASES_v2.23-dev.6.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.5

Contenitori guidati: quattro chiusure, misure esplicite, angoli per scatola, vista montata e pezzi separati, export CAD indipendente. Collegamenti: bozza tra due contatti liberi, ERC, consenso e CAS sul progetto in memoria. 72 test Node e 29 backend mirati superati; quattro kit, 18 geometrie reimportate. Browser, Vite, test di usabilità, SQLModel reale e pubblicazione aperti. Prossimo: dev.6. [Manuale](GUIDED_BOX_AND_WIRING.md), [SAL](SAL_v2.23-dev.5.md), [verifiche](VERIFICATION_v2.23-dev.5.md), [roadmap](NEXT_PHASES_v2.23-dev.5.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.4

Inizia qui: schermata attività, CAD rapido, controllo ERC, import GLB e passaggio al workflow, strumenti completi disponibili. 62 test Node e 24 backend mirati superati; cinque geometrie demo verificate. Build/browser bloccati, nessuna prova con utenti reali o pubblicazione. [Guida](QUICK_START.md), [SAL](SAL_v2.23-dev.4.md), [verifiche](VERIFICATION_v2.23-dev.4.md), [roadmap](NEXT_PHASES_v2.23-dev.4.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.3

Modalità guidata predefinita per workflow: tre esempi locali, quattro tappe, parametri essenziali, suggerimenti, avanzamento, anteprime delle mesh già approvate. Modalità avanzata con grafo trascinabile, zoom e navigazione, layout solo visivo. 53 test Node (15 nuovi) e 20 backend mirati (6 nuovi) superati; demo tre piani esportati e quattro mesh reimportate. Vite/browser, test di usabilità con principianti e deployment non eseguiti. Priorità permanente: semplicità e accessibilità senza ridurre verifiche e consensi. [Manuale](GUIDED_WORKFLOW.md), [SAL](SAL_v2.23-dev.3.md), [verifiche](VERIFICATION_v2.23-dev.3.md), [roadmap](NEXT_PHASES_v2.23-dev.3.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.2

Ispettore parametrico per 12 famiglie Unified, schema Pydantic vendorizzato, bozza JSON condivisa, selezione superficie radice per griglia. 38 test Node e 14 backend mirati superati; demo CAD e griglia da pick simulato. Vite/browser e deployment aperti. Prossimo: dev.3. [Manuale](WORKFLOW_PARAMETER_INSPECTOR.md), [SAL](SAL_v2.23-dev.2.md), [verifiche](VERIFICATION_v2.23-dev.2.md), [roadmap](NEXT_PHASES_v2.23-dev.2.md).

## Registro precedente

# Forma Maker Studio — stato v2.23.0-dev.1

Editor visuale DAG con proprietà, collegamenti tipizzati, modifica immutabile e integrazione nel workflow persistente. 16 test Node nuovi + 9 backend di schema superati; regressione mirata interrotta, Vite e browser aperti. Nessun deployment live. [Manuale](WORKFLOW_GRAPH_EDITOR.md), [SAL](SAL_v2.23-dev.1.md), [verifiche](VERIFICATION_v2.23-dev.1.md), [roadmap](NEXT_PHASES_v2.23-dev.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.22.0-dev.4

Persistent Workflow: checkpoint SQLite, revisioni CAS, ricarica/ripresa e ricalcolo prefisso, manifest evidenze senza allegati, export selettivo e pubblicazione singola mesh diretta con parent. 105/105 test mirati (12 nuovi), 3 geometrie reimportate. Suite globale non ripetuta, provider simulato, SQLModel progetto e browser ancora aperti. [Manuale](UNIFIED_PERSISTENT_WORKFLOW.md), [SAL](SAL_v2.22-dev.4.md), [verifiche](VERIFICATION_v2.22-dev.4.md), [roadmap](NEXT_PHASES_v2.22-dev.4.md).

## Registro precedente

# Forma Maker Studio — stato v2.22.0-dev.3

Multimodal Evidence: immagini e PDF selezionati, anteprima esatta testo/PNG/destinazione, consenso, piano DAG e kit Tripo locale con verifica hash. 93 test mirati, 14 nuovi rieseguiti; suite globale non ripetuta. Nessun provider/Tripo live o nuova geometria AI. [Manuale](UNIFIED_MULTIMODAL_EVIDENCE.md), [SAL](SAL_v2.22-dev.3.md), [verifiche](VERIFICATION_v2.22-dev.3.md), [roadmap](NEXT_PHASES_v2.22-dev.3.md).

## Registro precedente

# Forma Maker Studio — stato v2.22.0-dev.2

Unified AI Workflow: DAG di 1–8 nodi, output/input progetto e mesh, rami indipendenti, ricalcolo prefisso e approvazioni, anteprime GLB ed export di input/artefatti/manifest. 654 test cumulativi della prima variante e 21 dedicati finali (658 distinti in due esecuzioni). Nessuna pubblicazione automatica o modifica DB. [Manuale](UNIFIED_AI_WORKFLOW.md), [SAL](SAL_v2.22-dev.2.md), [verifiche](VERIFICATION_v2.22-dev.2.md), [roadmap](NEXT_PHASES_v2.22-dev.2.md).

## Registro precedente

# Forma Maker Studio — stato v2.22.0-dev.1

Unified AI Designer a singola azione, 12 famiglie di lavorazioni, provider facoltativo e consenso vincolato al testo, revisione deterministica e approvazione, archivio e kit verificati. 637 casi distinti coperti in due esecuzioni (636 regressione cumulativa prima ultimo controllo ZIP; 26 dedicati variante finale, 25 ripetuti). 6 proposte manuali, 13 geometrie reimportate. Provider live, build GUI, DB reale, pianificazione multi-step e prove fisiche aperti. Prossimo v2.22-dev.2. [Manuale](UNIFIED_AI_DESIGNER.md), [SAL](SAL_v2.22-dev.1.md), [verifiche](VERIFICATION_v2.22-dev.1.md), [roadmap](NEXT_PHASES_v2.22-dev.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.9.3

Manufacturing Optimization: rinforzi graduati, target sul volume drenato, sonda discreta di accessibilità, kit neutro orientato sul piatto. 603/603 test mirati, 19 nuovi, 14 geometrie reimportate. Non verifica resistenza, drenaggio reale, slicing o G-code. Prossimo v2.22-dev.1 Unified AI Designer; residui precedenti mantenuti. [Manuale](MANUFACTURING_OPTIMIZATION.md), [SAL](SAL_v2.21-dev.9.3.md), [verifiche](VERIFICATION_v2.21-dev.9.3.md), [roadmap](NEXT_PHASES_v2.21-dev.9.3.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.9.2

Drenaggi automatici assiali e analisi di producibilità voxel non distruttiva. 584 test mirati superati (14 nuovi), 10 geometrie reimportate, demo con due porte e nessun nuovo vuoto intrappolato sulla griglia. Restano spessori continui, strozzature, target drenato, rinforzi automatici, UV derivati voxel, slicer e verifiche fisiche. Prossimo dev.9.3. [Manuale](MANUFACTURING_ANALYSIS.md), [SAL](SAL_v2.21-dev.9.2.md), [verifiche](VERIFICATION_v2.21-dev.9.2.md), [roadmap](NEXT_PHASES_v2.21-dev.9.2.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.9.1

Lattice Manufacturing: target uniforme sigillato, drenaggi espliciti con derivato voxel neutro, screening sei direzioni, 3MF Core reimportato. 570/570 test mirati, 15 geometrie reimportate. Non certifica pulizia, spessori, stampa o resistenza. Prossimo dev.9.2, poi v2.22. [Manuale](LATTICE_MANUFACTURING.md), [SAL](SAL_v2.21-dev.9.1.md), [verifiche](VERIFICATION_v2.21-dev.9.1.md), [roadmap](NEXT_PHASES_v2.21-dev.9.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.9

Primo incremento Print & Manufacturing: Gyroid e Schwarz P con pelle e UV originarie, gradiente di soglia, keepout, report e kit GLB/STL. 556 test mirati (16 nuovi), 12 geometrie reimportate incluse due versioni di cassetta CAD. Vuoti sigillati, non certificati per la stampa. Prossimo dev.9.1. [Manuale](TPMS_LATTICE_DESIGNER.md), [SAL](SAL_v2.21-dev.9.md), [verifiche](VERIFICATION_v2.21-dev.9.md), [roadmap](NEXT_PHASES_v2.21-dev.9.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.8

Organic Combined Assembly: cerniera +X e ponte, cartuccia, guarnizione perimetrale e porte inferiori avvitabili nello stesso derivato. Sonde post-foratura, controllo CAD campionato e kit separati. 540/540 test mirati, 35 geometrie reimportate, 8 piloti sondati. Nessuna tenuta o ritenzione fisica certificata. Restano aperture curve arbitrarie e giunti orientabili, ferramenta, magneti e sportelli combinati. Prossimo: dev.9 manufacturing/gyroid/TPMS. [Manuale](ORGANIC_COMBINED_ASSEMBLY.md), [SAL](SAL_v2.21-dev.8.8.md), [verifiche](VERIFICATION_v2.21-dev.8.8.md), [roadmap](NEXT_PHASES_v2.21-dev.8.8.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.7

Organic Insert & Access: predisposizioni per viti negli inserti e fondi di gusci cavi; sportelli su aperture esistenti, operazioni successive con sei piloti preservati. 534/534 test mirati, 12 geometrie reimportate. Nessuna ritenzione o tenuta fisica certificata. Residui: dev.8.8 cerniera/ponte con guarnizione e porte, aperture nuove e giunti orientabili; poi dev.9 manufacturing/TPMS. [Manuale](ORGANIC_INSERT_ACCESS_DESIGNER.md), [SAL](SAL_v2.21-dev.8.7.md), [verifiche](VERIFICATION_v2.21-dev.8.7.md), [roadmap](NEXT_PHASES_v2.21-dev.8.7.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.6

Organic Fastening: flange forate e piloti ciechi nel fondo, sedi di chiusura combinate con gola e porte. 519/519 test mirati (11 nuovi + 508 regressioni), 28 geometrie reimportate. Nessuna verifica di ritenzione, serraggio o tenuta. Prossimo: dev.8.7, cerniera/ponte combinati, supporti ancorati e accessi. [Manuale](ORGANIC_FASTENING_DESIGNER.md), [SAL](SAL_v2.21-dev.8.6.md), [verifiche](VERIFICATION_v2.21-dev.8.6.md), [roadmap](NEXT_PHASES_v2.21-dev.8.6.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.5

Primo incremento Organic Ports: nuovo condotto U a due aperture inferiori, raccordi flangiati con sede anulare e guarnizioni proxy, cartuccia e gola perimetrale conservate, margini conservativi e approvazione export. 508 test mirati, 9 STEP, 11 STL e 4 GLB reimportati. Raccordi non trattenuti, nessuna certificazione di tenuta o pressione. Prossimo: dev.8.6 chiusure combinate e fissaggi. [Manuale](ORGANIC_PORTS_DESIGNER.md), [SAL](SAL_v2.21-dev.8.5.md), [verifiche](VERIFICATION_v2.21-dev.8.5.md), [roadmap](NEXT_PHASES_v2.21-dev.8.5.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.4

Gola perimetrale rettangolare a due profondità, compressione nominale, canale sigillato sotto la cartuccia e inserto removibile a guide in vano aperto. 493 test mirati superati e 20 geometrie reimportate. Originali conservati; non certificati tenuta, fissaggio, portata o montabilità fisica. Prossimo: dev.8.5, combinazione chiusure/guarnizioni, interfacce idrauliche, fissaggi e accessi. [Manuale](ORGANIC_SEAL_INSERT_DESIGNER.md), [SAL](SAL_v2.21-dev.8.4.md), [verifiche](VERIFICATION_v2.21-dev.8.4.md), [roadmap](NEXT_PHASES_v2.21-dev.8.4.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.3

Cerniera esterna su fianco piano +X, adattatori e piloti ciechi, ponte di chiusura a vite removibile, pose campionate 0–90°, cartuccia e riferimenti ECAD/CAD. 478 test cumulativi mirati (11 nuovi), 3 GLB, 9 STEP e 11 STL reimportati. Originale intatto e UV sulle facce non lavorate. Prossimo dev.8.4: guarnizioni, integrazione fluidica, supporti in gusci cavi. [Manuale](ORGANIC_HINGE_ATTACHMENT.md), [SAL](SAL_v2.21-dev.8.3.md), [Verifiche](VERIFICATION_v2.21-dev.8.3.md), [Roadmap](NEXT_PHASES_v2.21-dev.8.3.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.2

Primo incremento chiusure: sedi cieche contrapposte, fermapannelli CAD, texture, snapshot e API. 467 test mirati superati (14 nuovi + 453 regressioni); 4 GLB, 8 STEP, 8 STL reimportati. Non ancora ancoraggio dei giunti o ritenzione fisica. Prossimo dev.8.3. [Manuale](ORGANIC_CLOSURE_DESIGNER.md), [SAL](SAL_v2.21-dev.8.2.md), [verifiche](VERIFICATION_v2.21-dev.8.2.md), [roadmap](NEXT_PHASES_v2.21-dev.8.2.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8.1

Base dev.8 recuperata e modulo autonomo integrato. Cartuccia con supporti, torrette, viti nominali, coperchio e pannello; sede organica orientata con appoggi integrali e fori allineati; ECAD/CAD verificato per ingombri, kit separato e overlay. 453 test mirati. Prossimo dev.8.2: giunti, chiusura guscio, accessi e idraulica. [Manuale](MECHANICAL_MOUNTING_DESIGNER.md), [SAL](SAL_v2.21-dev.8.1.md), [verifiche](VERIFICATION_v2.21-dev.8.1.md), [roadmap](NEXT_PHASES_v2.21-dev.8.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.8

Primo incremento Organic Enclosure: ricalcolo ECAD/CAD, inviluppo comune orientabile, cavità con texture, separazione, overlay nominale, fingerprint e kit esportato. 420 test mirati, 4 GLB, 2 STL e 1 STEP reimportati. Non ancora ancoraggio, appoggi o coperchi trattenuti. Prossimo: dev.8.1. [Manuale](ORGANIC_ENCLOSURE_DESIGNER.md), [SAL](SAL_v2.21-dev.8.md), [verifiche](VERIFICATION_v2.21-dev.8.md), [roadmap](NEXT_PHASES_v2.21-dev.8.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.7.1

Tubi a curva tangente, riduttori coassiali e canali organici passanti con isolamento raster dei vani chiusi e keepout. 410 test mirati, 4 STEP, 8 STL e 3 GLB derivati reimportati. Derivato passante neutro, originale texturizzato conservato. Prossimo: integrazione mesh/CAD/ECAD. [Manuale](ADVANCED_FLUIDIC_DESIGNER.md), [SAL](SAL_v2.21-dev.7.1.md), [verifiche](VERIFICATION_v2.21-dev.7.1.md), [roadmap](NEXT_PHASES_v2.21-dev.7.1.md).

## Registro precedente

# SAL — v2.21-dev.7

- Implementato: ricetta rete idraulica ad albero, nodi, rami rettilinei, diametro e parete, distanze minime, giunzioni CAD locali, tubo indipendente, blocco distributore con porte esplicite; verifica del volume e sonde CAD alle bocche. Esportazione ZIP con reimportazione STEP/STL obbligatoria.
- Implementato: canali organici sigillati, controllo conservativo di separazione dalla superficie e dai vani preesistenti, preservazione UV/texture, ricetta e parent_id, sezioni di anteprima; API e pannello sorgente GUI.
- Demo: 3 bocche, 60 mm centrolinea, lume CAD 732.649 mm³; corpo T 2112.613 mm³; distributore 63267.351 mm³; canale organico 37.677 mm³ rimossi, 12 mm lunghezza. 3 STEP, 6 STL, 3 GLB derivati reimportati. Nessun credito remoto.
- Residui: porte su mesh, curve tangenti e raggi di piega, reti cicliche/diametri variabili, pompe, valvole, raccordi e serbatoi, simulazione idraulica, guarnizioni, integrazione CAD/ECAD e prove fisiche. Conservati tutti i residui storici.

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.6

Camere CAD interne chiuse su GLB statico, due tipi, ingombri, giochi, distanziali e pilot ciechi; conservazione della texture esterna. 2 STEP volumi di sottrazione e 2 STL sezioni verificati. Prossimo: Fluidic & Channel Designer. Residui: componenti reali, montaggio, accessi, supporti in vuoti preesistenti, UI/browser e provider live. [Manuale](INTERNAL_CAVITY_DESIGNER.md), [SAL](SAL_v2.21-dev.6.md), [verifiche](VERIFICATION_v2.21-dev.6.md), [roadmap](NEXT_PHASES_v2.21-dev.6.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.5.1

Griglie CAD avanzate e griglie organiche proiettate su prima parete di gusci cavi; sei pattern, doppia densità e zone protette. 351 test mirati, 3 STEP e 7 STL reimportati. Derivati mesh voxel in materiale neutro, originale UV immutato; conformalità geodetica e reticolo volumetrico residui. Prossimo: camere e alloggiamenti elettronici. [Manuale](ADVANCED_SURFACE_GRID.md), [SAL](SAL_v2.21-dev.5.1.md), [verifiche](VERIFICATION_v2.21-dev.5.1.md), [roadmap](NEXT_PHASES_v2.21-dev.5.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.5

Guscio organico locale, rinforzi, sezione e texture; griglia CAD piana parametrica, cornice, densità, nervature e volume, ricetta associativa. 329 test mirati; 2 STL guscio e 3 STEP/STL griglia verificati. Prossimo: griglie conformali, camere e fluidica. Residui storici conservati. [Manuale](ORGANIC_SHELL_DESIGNER.md), [SAL](SAL_v2.21-dev.5.md), [verifiche](VERIFICATION_v2.21-dev.5.md), [roadmap](NEXT_PHASES_v2.21-dev.5.md).

## Registro precedente

# SAL v2.21-dev.4

- Implementato: kernel CAD cerniera a tre pezzi, perno, giochi, fori, guida a coda di rondine a due pezzi (Python).
- Implementato: associazione di un kit cerniera a un pivot non radice con scala mm e frame destro deterministico; verifica SHA256 e rig. Studio, anteprima GLB texturizzata non distruttiva, ZIP STEP/STL e ricetta; API e pannello sorgente GUI.
- Verificato: due kit, cinque pezzi STEP + STL reimportati e STEP composto, 13 pose cerniera (-90..90°), 7 pose guida (-15..15 mm). Collisione della cerniera a 180° rilevata nei test. GLB originale 5 parti/5640 triangoli; overlay 8 nodi mesh, buffer originale e texture conservati.
- Residui: attacco effettivo alla mesh, collisione mesh/CAD e verifica continua, ritenzione perno e arresti guida, giunti sferici/cardanici/motorizzati, rig prismatico, cronologia persistente e applicazione al progetto CAD. UI/browser, OAuth live, SQLModel reale, regressione integrale e prove fisiche ancora aperti.
- Requisiti preservati: Tripo MCP, segmentazione locale/remota, texture, forme organiche svuotabili, camere e sedi per elettronica e tubazioni idrauliche.


# Forma Maker Studio — stato v2.21.0-dev.3

Cinematica rigida locale su nodi mesh, proposta MST, pivot/assi/limiti, pose GLB e ricetta riapribile, overlay nei sorgenti GUI, Tripo MCP remoto conservato. 238 test mirati; due GLB texturizzati reimportati. Prossimo: giunti fisici; skinning locale, collisioni, browser, MCP live e database reale residui. [Manuale](MESH_RIGGING.md), [SAL](SAL_v2.21-dev.3.md), [verifiche](VERIFICATION_v2.21-dev.3.md), [roadmap](NEXT_PHASES_v2.21-dev.3.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.2.1

Taglio planare orientabile, cap con contorni annidati, riparazione planare, diagnostica spigoli, UV interpolati e materiali originali, archive/API/GUI sorgenti. 217 test mirati; GLB e 3 STL reimportati. Prossimo: Skeleton & Rigging; residui misura spessori e riparazione generale, MCP live, Vite/browser, DB reale. [Manuale](MESH_PLANAR_EDITING.md), [SAL](SAL_v2.21-dev.2.1.md), [verifiche](VERIFICATION_v2.21-dev.2.1.md), [roadmap](NEXT_PHASES_v2.21-dev.2.1.md).

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.2

Segmentazione geometrica locale (connected, crease, geodesic), percorso remoto MCP CLI, UV/PBR conservati, anteprima nei sorgenti e parti isolate GLB; 195 test mirati. Demo con 5640 triangoli e 5 regioni. Prossimo: cap/repair e taglio manuale. [Manuale](MESH_SEGMENTATION_TEXTURES.md), [SAL](SAL_v2.21-dev.2.md), [verifiche](VERIFICATION_v2.21-dev.2.md), [roadmap](NEXT_PHASES_v2.21-dev.2.md). Nessun test live MCP, build Vite o DB reale.

## Registro precedente

# Forma Maker Studio — stato v2.21.0-dev.1

CLI Tripo MCP con OAuth/PKCE opzionale, approvazione e journal, grant/transfer locali, archivio GLB associato al progetto e pannello sorgente. 177 test mirati, GLB sintetici reimportati; live MCP e GUI non verificati. Prossimo: mesh editor. [Manuale](TRIPO_ORGANIC_INTEGRATION.md), [SAL](SAL_v2.21-dev.1.md), [verifiche](VERIFICATION_v2.21-dev.1.md), [roadmap](NEXT_PHASES_v2.21-dev.1.md).

## Registro precedente

# Forma Maker Studio — stato dev.4.2

RLC lineare DC/AC/transitorio, deck semiconduttori, adapter ngspice opzionale, fondazione Tripo MCP. 149 test mirati; 132 regressioni. Prossimo: v2.21-dev.1 OAuth MCP e pipeline asset; residui SPICE e gate storici conservati. [SAL](SAL_v2.20-dev.4.2.md), [verifiche](VERIFICATION_v2.20-dev.4.2.md), [roadmap](NEXT_PHASES_v2.20-dev.4.2.md).

## Registro precedente

# Stato del progetto — v2.20.0-dev.4.1

Manufacturing per varianti prototype/ibride, mappe e CSV, Gerber selettivi, MNA DC R/V/I, export .op; 132 test mirati, ngspice non eseguito. Prossimo incremento dev.4.2 prima di Tripo3D. Vedi MANUFACTURING_DC.md, SAL_v2.20-dev.4.1.md, VERIFICATION_v2.20-dev.4.1.md e NEXT_PHASES_v2.20-dev.4.1.md.

## Registro precedente

# Stato aggiornato v2.20.0-dev.3.3

Studio spaziale e case rettangolare ibrido. 118 test mirati, demo con PCB e breadboard sovrapposti, 3 cablaggi, 2 STL/STEP verificati. Nuove specifiche Tripo/mesh/rig/gusci/cavità/fluidica in [ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md](ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md). [SAL](SAL_v2.20-dev.3.3.md), [manuale](HYBRID_SPATIAL_WIRING.md), [verifiche](VERIFICATION_v2.20-dev.3.3.md), [roadmap](NEXT_PHASES_v2.20-dev.3.3.md). Build e SQLModel reale non verificati; nessun collaudo fisico.

## Registro precedente

# Forma Maker Studio — v2.20.0-dev.3.2

PCB, moduli e basette nella stessa ricetta di continuità; PCB ricalcolato con DRC, pin interni/esterni, fili nominali, approvazione e identità terminali. 101 test mirati, demo con 4 supporti. Vedere [SAL](SAL_v2.20-dev.3.2.md), [manuale](HYBRID_ELECTRONICS.md), [verifiche](VERIFICATION_v2.20-dev.3.2.md), [roadmap](NEXT_PHASES_v2.20-dev.3.2.md). Ricetta separata; build/DB/browser non verificati. Prossimo dev.3.3.

## Registro precedente

# Forma Maker Studio — v2.20.0-dev.3.1

Base completa dev.3 recuperata dall’archivio utente. Integra il pianificatore tagli già cablati e approvazione backend. 83 test mirati superati. Vedi [manuale](ROUTING_APPROVAL.md), [SAL](SAL_v2.20-dev.3.1.md), [verifiche](VERIFICATION_v2.20-dev.3.1.md), [roadmap](NEXT_PHASES_v2.20-dev.3.1.md).

## Registro precedente

# Forma Maker Studio — stato del progetto v2.20.0-dev.2

Posizionamento fisico nominale multi-basetta: footprint THT, assi reali, rotazioni ortogonali, vista inferiore, ingombri AABB, regole PCB parametrizzabili. 56 test mirati, demo con 3 basette e 4 reti. Vedere [SAL](SAL_v2.20-dev.2.md), [manuale](PHYSICAL_ELECTRONICS_DESIGNER.md), [verifiche](VERIFICATION_v2.20-dev.2.md), [roadmap](NEXT_PHASES_v2.20-dev.2.md). Nessuna build o DB reale verificati.

## Registro precedente

# Forma Maker Studio — stato del progetto v2.20.0-dev.1

7 dicembre 2026. Incremento ERC e prototipazione multi-basetta. Vedere [SAL](SAL_v2.20-dev.1.md), [manuale](PROTOTYPING_ERC.md), [verifiche](VERIFICATION_v2.20-dev.1.md) e [roadmap aggiornata](NEXT_PHASES_v2.20-dev.1.md). La v2.19 ha raggiunto il traguardo di sviluppo, con residui; ora v2.20 in corso.

## Registro precedente (storico)

# Forma Maker Studio — stato del progetto

Aggiornamento: 6 dicembre 2026. Base codice: v2.19.0-dev.23, Universal Fasteners & Closures (GUI sperimentale).

## Stato corrente
CAD avanzato: estrusioni orientate, rivoluzioni, loft, sweep su polilinee, pattern di utensili estrusi, shell limitata, misure B-rep. Sketch: solver poligonale a nove tipi di vincoli, aggiornamento quote di corpi autonomi, riferimenti associativi a facce planari con limiti topologici. Dev.6 aggiunge profili misti a ID stabili (segmenti e archi, oppure cerchio autonomo), sette tipi di vincoli, aggiornamento atomico e editor JSON sperimentale. Dev.7 aggiunge pattern associativi lineari, circolari e specchio di delta di materiale delle feature precedenti, binding OOP, comando condiviso e editor timeline. Dev.8 aggiunge contorni interni (fino a otto) a profili misti, validazione B-rep, estrusioni con fori e conservazione dei loop risolti nei servizi e nell’editor JSON. Assemblaggi: rigenerazione esplicita, controllo stato obsoleto e protezione STL/STEP con contesto Project. Export legacy senza metadati non garantiscono la provenienza.

Dev.9 aggiunge ancoraggi locali alle facce planari con descrittore geometrico versionato, verifica conservativa dei candidati e conservazione dei riferimenti legacy. Non è un sistema di identità topologica universale.

Dev.10: editor SVG dei profili misti, con bozza locale, contorni, selezione e gestione dei sette vincoli; codice grafico non ancora compilato o verificato nel browser. Nessuna modifica alle API geometriche.

Dev.11: riparazione esplicita delle estrusioni associative autonome sul prefisso timeline, nuova selezione planare e validazione di tutti i solidi; pannello grafico sperimentale.

Dev.1 v2.19: collegamenti affini numerici persistenti fra istanze multicomponente, rigenerazione DAG con rollback in memoria, quote collegate in sola lettura, guardrail di eliminazione/scollegamento, integrazione Python/API/LLM e pannello sperimentale. Corretto il remapping delle sorgenti dei pattern associativi durante la creazione delle istanze.

Dev.2 v2.19: definizioni composite annidate con quote pubbliche, formule limitate, traslazioni locali e UUID derivati dal percorso. Riutilizzo di snapshot e generatori; parti gestite dalla radice; DAG validato anche in caricamento. Vedere `COMPOSITE_CLASSES.md`.

Dev.3 v2.19: genealogia esplicita per le definizioni assembly, revisione con ID distinto, istanze e figli vincolati all'ID preciso, migrazione conservativa di singola istanza, confronto Python e ritorno esplicito. Vedere `CLASS_VERSIONING.md`.

Dev.4 v2.19: formule aritmetiche persistenti fra parametri di più istanze assembly, grafo condiviso con link affini, valutazione source-first, guardrail e editor sperimentale. Vedere `MULTISOURCE_FORMULAS.md`.

Dev.5 v2.19: sorgenti ECAD nominali confermate (width, length, height, pcb_thickness) nelle formule assembly, snapshot di valori e componente, stato obsoleto e refresh esplicito atomico in memoria con propagazione DAG; export CAD con Project bloccato se obsoleto. Pannello sperimentale. Vedere `ELECTRONIC_PARAMETERS.md`.

Dev.6 v2.19: transazione di quote assembly multisorgente, refresh ECAD e rigenerazione spaziale esplicita, anteprima Python e fingerprint, rollback in memoria. Generatore scatola con flangia superiore forata parametrica e coperchio coordinato, conteggio per lato e posizioni XY manuali; wizard sperimentale, classe generator e comando condiviso. Vedere `PARAMETRIC_TRANSACTIONS.md` e `FLANGED_BOX.md`. Restano aperti: scrittura ECAD in transazione, UI transazioni, integrazione flangia con case automatico ECAD, svasature, sedi dado/inserto, guarnizioni, angoli raggiati, flangia inferiore, prove fisiche. Prossimo incremento proposto: rotazioni locali dei figli e integrazione parametrica multidominio più completa.

## Verifiche
Dev.6 v2.19: 138 test mirati superati (12 transazione, 11 flangia, 115 regressioni), 62,42 s; shim SQLModel, CAD reale; 10 STEP reimportati; tsc mirato superato; SvelteKit mancante. `VERIFICATION_v2.19-dev.6.md`.

Dev.5 v2.19: 113 test mirati superati (15 nuovi + 98 preesistenti), 36,45 s; shim SQLModel, CadQuery/OpenCascade reali; sei STEP reimportati; TypeScript mirato superato; SvelteKit mancante. `VERIFICATION_v2.19-dev.5.md`.

Dev.4 v2.19: 91 test mirati superati (16 nuovi + 75 regressioni) in 36,93 s; shim SQLModel, CadQuery/OpenCascade reali; sei STEP reimportati; TypeScript mirato superato; SvelteKit mancante. `VERIFICATION_v2.19-dev.4.md`.

Dev.3 v2.19: 81 test mirati superati (16 nuovi + 65 regressioni) in 41,69 s; shim SQLModel, CadQuery/OpenCascade reali; sei STEP reimportati; TypeScript mirato superato; SvelteKit mancante. `VERIFICATION_v2.19-dev.3.md`.

Dev.2 v2.19: 102 test mirati superati (18 nuovi + 84 regressioni) in 30,30 s, con CadQuery/OpenCascade reali e shim SQLModel. Sei STEP reimportati, ID invariati, controllo TypeScript mirato superato; SvelteKit non disponibile. `VERIFICATION_v2.19-dev.2.md`. I risultati non sono cumulabili con quelli delle release precedenti.
Dev.1 v2.19: 134 test mirati superati (21 nuovi + 113 regressioni) in 71,01 s, con CadQuery/OpenCascade reali e shim SQLModel. Vedere `VERIFICATION_v2.19-dev.1.md` e i log allegati. Demo con sei solidi esportati e STEP reimportati; controllo TypeScript mirato superato. SQLModel reale, build GUI e browser restano da verificare.
Dev.11: 205 test backend mirati superati (14 nuovi, 191 di regressione) in 44,75 s con CadQuery/OpenCascade reali e shim SQLModel; type checking mirato modelli/client API superato. Report: `VERIFICATION_v2.18-dev.11.md`.
Dev.10: 15 test Node sulla logica di bozza, 76 test backend mirati con shim SQLModel, controllo TypeScript isolato dello script e delle sue dipendenze; demo generato dai click ed esportato/reimportato STEP. Build SvelteKit e browser non verificati. Vedi `VERIFICATION_v2.18-dev.10.md`.

Dev.9: 220 test mirati superati in 58,05 s (15 nuovi, 205 di regressione); CadQuery/OpenCascade reali e shim SQLModel; type checking mirato superato; STEP demo reimportati validi. Report: `VERIFICATION_v2.18-dev.9.md`. API HTTP, persistenza reale, build SvelteKit, browser e suite completa non verificati.

Dev.8: 170 test mirati superati in 19,60 s (25 nuovi casi, 145 precedenti); CadQuery/OpenCascade reali e shim SQLModel; type checking mirato superato; STEP demo reimportati validi. Report: `VERIFICATION_v2.18-dev.8.md`. Non verificati API HTTP, persistenza reale, build SvelteKit o browser.

Dev.7: 145 test mirati superati in 19,79 s (31 nuovi casi, 114 preesistenti), CadQuery/OpenCascade reali e shim SQLModel; type checking mirato superato. Report: `VERIFICATION_v2.18-dev.7.md`. Demo STEP reimportati validi. Nessuna certificazione di API HTTP, persistenza reale, build SvelteKit o browser.

Dev.6: 108 test mirati superati in 16,52 s, con CadQuery/OpenCascade reali e shim SQLModel; type checking mirato dei modelli e client API superato. Report: `VERIFICATION_v2.18-dev.6.md`. API HTTP, persistenza SQLModel, build SvelteKit, browser e prove fisiche non verificati.

Il rapporto storico `VERIFICATION_v2.18-dev.5.md` registra 78 test mirati superati in 17,58 s, con CadQuery/OpenCascade reali e shim Pydantic per SQLModel. Non è un risultato della presente revisione documentale. Nessun nuovo test software eseguito per docs.1. Integrità dello ZIP e identità dei file non modificati verificati nella consegna.

## Roadmap e backlog
| Versione | Obiettivo | Stato |
|---|---|---|
| v2.18 | Advanced CAD & Sketch | In sviluppo: editor grafico misto sperimentale (verifiche GUI residue), isole/annidamento e contorni interni per loft/sweep/rivoluzione, vincoli generali, pattern di gruppi o riesecuzione feature (residui), riferimenti planari v1 implementati; identità topologica generale, riferimenti spigoli/vertici, riselezione GUI per estrusioni associative implementata ma non verificata nel browser; estensione alle altre feature e regressione integrale residue |
| v2.19 | OOP Parametric Engine | In sviluppo: link affini fra istanze implementati; definizioni composite annidate implementate con limiti; versionamento conservativo implementato; formule multi-sorgente fra istanze implementate; ponte ECAD nominale→CAD implementato; transazione coordinata in memoria implementata; scrittura ECAD atomica, posizioni/ingombri 3D e persistenza da sviluppare |
| v2.20 | Advanced Electronics & PCB | Prevista |
| v2.21 | Print & Manufacturing Studio | Prevista |
| v2.22 | Unified AI Designer | Prevista |
| v2.23 | Integrazione e completamento GUI | Prevista |
| v2.24 | Stabilizzazione e test end-to-end | Prevista |
| v3.0 | Prima beta installabile e verificata | Subordinata ai test |

Priorità trasversali: isolamento Python, autenticazione e isolamento utenti, installazione riproducibile, SQLModel reale, migrazioni database, build SvelteKit, type checking, regressione completa, test browser, backup, prestazioni e deployment. Prove fisiche non eseguite. Non pubblicare la console Python come servizio remoto. Il SAL storico v2.15 stimava 86% di copertura funzionale e 55% di maturità: non sono misure automatiche e non vengono aggiornate in docs.1.

## Consegna di ogni intervento
1. ZIP integrale con sorgenti, documentazione ed esempi, anche se lo sviluppo è intermedio.
2. Link diretto allo ZIP nella risposta di consegna; verifica di integrità prima di distribuirlo.
3. Aggiornare README, questo registro, il manuale Python e l'architettura quando interessati; allegare report delle verifiche e mantenere lo storico.
4. Descrivere decisioni, limiti, test eseguiti e non eseguiti, prossimi passi. Non confondere geometria valida con validazione fisica.

Prossimo incremento: consolidamento v2.18 e passaggio incrementale a OOP Parametric Engine (grafo delle dipendenze fra classi e rigenerazione). Verifiche frontend e DB reale restano aperte; estendere la riselezione ai consumatori dedicati senza aggirare i guardrail. Pattern di delta per singola feature implementati; rimangono gruppi, annidamento e riesecuzione su topologia differente. Il solver misto gestisce un solo contorno esterno con fori disgiunti, senza isole o annidamenti; non è un solver generale.

Prossimo incremento v2.19: integrazione controllata dei parametri CAD/ECAD (definire sorgenti confermate, unità e protezioni dei dati); rotazioni locali dei figli, ereditarietà, migrazioni strutturali, massive e versionamento classi semplici rimangono nel backlog. Non chiudere le attività residue della v2.18 o di stabilizzazione senza verifica.

Prossimo incremento v2.19: comando coordinato di aggiornamento di più parametri e sorgenti (transazione in memoria) e integrazione con rigenerazione spaziale esplicita, senza sovrascrivere ricette gestite. Rimangono rotazioni locali dei figli, ereditarietà, migrazioni avanzate e verifiche integrali.

## v2.19-dev.7
Nuovo generatore formicaio modulare: corpo, coperchio, due porticine; interfaccia maschio/femmina rettangolare, camere rettilinee e passaggi parametrizzati, accoppiamento per coppia verificato in cinque pose. 14 test dedicati superati e sessione mirata di 61 test superata (non sommati); 8 STEP reimportati. TypeScript mirato senza errori, SvelteKit mancante; shim SQLModel nei test.

Backlog formicai: camere organiche e altezze individuali, porte su lati arbitrari e sezioni indipendenti, innesti a T/L e raccordi tondi, accoppiamenti persistenti con riallineamento, coperchi trasparenti con sede, guarnizioni, sensori e idratazione, ventilazione protetta, verifica fisica e anti-fuga. Resta la roadmap v2.19–v3.0 già registrata.

## v2.19-dev.8
Labirinto a passaggi alternati e larghezze nominali individuali delle camere, mantenendo le ricette precedenti; campi individuali e protezione JSON nel wizard. 25 test formicai (11 nuovi + 14 legacy) e 27 regressioni distinte su accessori, scatole e classi assembly, tutti passati con CadQuery/OpenCascade reali e shim SQLModel. 8 STEP reimportati. TypeScript mirato passato, controllo SvelteKit bloccato. Vedere `NEST_MAZE.md` e `VERIFICATION_v2.19-dev.8.md`. Non si tratta di labirinto 2D libero: le camere sono in serie, altezza e profondità comuni. Prossimo incremento proposto: attacchi su altri lati, rete modulare e successivamente camere organiche, senza perdere le quote già introdotte; resta il backlog v2.19–v3.0.

## v2.19-dev.9
Griglia XY parametrica con file/colonne, frazioni di divisione, pareti piene, rimosse o forate e passaggi dimensionabili per tratto; porte su quattro lati, accoppiamento pairwise X o Y. Wizard sperimentale. 33 test distinti conclusi in tre sessioni (25 legacy, 7 nuovi, 1 guardrail); 11 STEP reimportati. TypeScript mirato superato; SvelteKit mancante. Vedere `NEST_GRID.md` e `VERIFICATION_v2.19-dev.9.md`. Prossimi incrementi: camere organiche, geometrie non ortogonali, idratazione, ventilazione, rete persistente di moduli e prove fisiche/anti-fuga. Manteniamo il backlog CAD/ECAD v2.19–v3.0.

## v2.19-dev.10
Raggi XY per singolo box (esterno/interno) condivisi da formicai, scatole generiche, nuove coppie con portale e case elettronici piani/spaziali. Colonnine con pilota configurabile e fori coperchio coassiali; editor numerico di centri vite e posizioni ingressi; pareti libere anche diagonali. 110 test distinti finali (97 + 13); 16 STL e 16 STEP reimportati con volume concordante; TypeScript mirato OK, SvelteKit non disponibile. Test con shim SQLModel isolato. Vedere `ROUNDED_BOXES_AND_NEST_WALLS.md` e `VERIFICATION_v2.19-dev.10.md`. Residui: pareti curve/organiche, più ingressi e camere a profondità individuale, aperture in Z, sensori/idratazione/ventilazione, rete persistente, verifiche fisiche/anti-fuga e GUI; mantenere roadmap v2.19–v3.0 e stabilizzazione.

## v2.19-dev.11
Nuova modalità paths con linee e archi esatti, fino a 8 ingressi per paratia; posizioni in mm lungo la linea mediana, spessori indipendenti. Correzione del taglio del pavimento nella nuova modalità. 62 test mirati superati (13 nuovi + 49 regressioni), 5 STEP reimportati. TypeScript mirato OK, SvelteKit mancante, shim SQLModel nei test. Vedere `CURVED_NEST_WALLS.md` e `VERIFICATION_v2.19-dev.11.md`. Residui: conteggio e accessibilità camere libere, profondità individuale, spline, più attacchi per lato e in Z, rete persistente, idratazione/ventilazione, personalizzazione liste per istanza, verifiche fisiche/anti-fuga e GUI. Roadmap generale invariata.

## v2.19-dev.12
Pareti Bézier cubiche discretizzate, quattro punti, ingressi multipli. Vedere `ORGANIC_NEST_WALLS.md`, `VERIFICATION_v2.19-dev.12.md` e `SAL_v2.19-dev.12.md` per stato e prossime attività.
59 test mirati superati (9 nuovi + 50 regressioni), 116 s, con shim SQLModel; cinque STEP reimportati. TypeScript mirato OK, SvelteKit mancante. Priorità proposta: rete persistente e riallineamento dei moduli, poi camere a profondità indipendenti e completamento OOP; riprendere la roadmap v2.20–v3.0. Gate di qualità critici da trattare in parallelo.

## v2.19-dev.13
Chiusure incassate per singolo box: `NestSettings.lid_mode` surface/recess/frame e nuove modalità `BoxClosureSettings.style` recess_adjustable/panel_frame. `LidStack` condiviso genera due battute concentriche, pannello intermedio e cornice aperta con viti, giochi laterali e verticali e quote scalari indipendenti. Porta e fori pilota vengono coordinati con la sede effettiva. Rete persistente iniziale per classi modular_nest: `assembly_nest_mate`, un genitore per modulo, X/Y, massimo 12 moduli; verifica B-rep campionata sugli innesti modificati e posa nominale della rete, rollback in memoria. Vedere `RECESSED_LIDS_AND_NEST_NETWORK.md`, `VERIFICATION_v2.19-dev.13.md` e `SAL_v2.19-dev.13.md`.
Residui: profondità individuale camere, idratazione/ventilazione/sensori, aperture in Z, rete con rotazioni o cicli, liste per istanza, integrazione nei case automatici ECAD, prove fisiche/anti-fuga, GUI e DB reale. Non è stato svolto un audit esaustivo. Prossima priorità: camere a profondità variabile, poi v2.20 Advanced Electronics & PCB e backlog generale; gate di qualità in parallelo.
Verifiche dev.13: 99 test superati in sessione intermedia, 4 rete persistente, 34 in sessione finale; non cumulabili perché sovrapposti. 14 STL + 14 STEP reimportati. TypeScript mirato OK; SvelteKit non disponibile; shim SQLModel nei test. Vedere log `VERIFICATION_v2.19-dev.13-tests.txt`.


## v2.19-dev.14
Pavimenti rettangolari rialzati e rampe esatte opzionali in quattro direzioni; controllo geometrico del materiale, degli ingressi, dei fissaggi e della chiusura. 15 test finali; regressione estesa interrotta, 6 STEP reimportati. TypeScript mirato OK, SvelteKit e DB reale non verificati. Residui: livelli a forma libera, passaggi a quote diverse, idratazione, ventilazione, sensori e guarnizioni; poi ripresa v2.20. Vedere `NEST_FLOOR_LEVELS.md`, `VERIFICATION_v2.19-dev.14.md` e `SAL_v2.19-dev.14.md`.

## v2.19-dev.15 — connettori, idratazione e torre
Guide meccaniche laterali rettangolari/a coda di rondine e quattro supporti per impilamento Z con calcolo esplicito della posa e cinque campioni; tunnel sullo stesso lato non combinabile per ora. Cartuccia idratazione removibile. Nuova ricetta `tower_nest` (timeline, API meccanica, classi OOP, Python e wizard sperimentale): ripiani circolari alternati, tubo nominale, coperchio con bocchettone superiore e tappo cieco opzionale. Vedere `docs/MODULAR_CONNECTORS_AND_TOWER.md`. Non confondere impilamento strutturale con comunicazione biologica; nessuna prova anti-fuga. Rete persistente Z, cartucce-porta universali, adattatori torre-box, ventilazione e prove fisiche ancora aperte.

Consegna: 1763 file; tutti i 1708 percorsi della dev.14 conservati. 23 test finali superati, 64 regressioni concluse prima della torre; 15 STL e 15 STEP dimostrativi verificati.

## v2.19-dev.16 — Removable Nest Connectors
Chiave separata con doppia coda di rondine o rettangolare; due sedi femmina lungo X/Y, tunnel e guide disassate sullo stesso lato, verifica esplicita di accostamento e inserimento dal basso. Comando condiviso, classe OOP, helper Python e wizard sperimentale. 15 nuovi test e 37 regressioni, 10 STL/10 STEP reimportati, intersezione massima dell’esempio 0 mm³. TypeScript mirato OK; SvelteKit mancante e SQLModel sostituito da shim nei test. Vedere `REMOVABLE_NEST_CONNECTORS.md`, `VERIFICATION_v2.19-dev.16.md` e `SAL_v2.19-dev.16.md`. Residui: fermo assiale e accesso dall’alto, cartucce-porta, top/bottom tunnel, adattatori, rete persistente con chiavi e Z, torre organica, outworld, ventilazione, sensori, prove fisiche.

Consegna dev.16: 1798 file complessivi, tutti i 1763 percorsi della dev.15 conservati; esclusi cache e bytecode generati.

## v2.19-dev.17 — Quick Connect & General Joint Library
Profili di guida condivisi (rettangolare/coda di rondine), comando generico `joint_key` e alias legacy, chiavi estraibili dall’alto con presa e cava cieca per coperchi pieni, maschio/femmina integrati anche nell’ordine inverso. Nuove opzioni wizard e Python. Piano esplicito X/Y, non rete persistente. 47 test aggregati conclusi (10 nuovi), 11 finali dedicati incluso progetto storico; non sommare sessioni. 8 STEP/8 STL dimostrativi, intersezione massima 0 mm³. Limiti: nessun fermo anti-estrazione, cartuccia-porta universale, applicazione automatica delle sedi su facce generiche o accesso superiore con cornice. SQLModel reale e build SvelteKit non verificati. Vedere `GENERAL_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.md` e `NEXT_PHASES_v2.19-dev.17.md`.

Consegna dev.17: 1828 file complessivi; tutti i 1798 percorsi della dev.16 conservati. Cache e bytecode esclusi.


## v2.19-dev.17.1 — Retained Universal Joints
Chiavi estraibili dall’alto anche con coperchi incassati a filo e cornici, senza tagliare il pannello intermedio. Fermo opzionale a vite: quattro fori passanti nella presa, due fori coperchio e due piloti per host; ferramenta non modellata. `box_closure` supporta `side_rails` per `panel_frame` e `recess_adjustable` tramite lo stesso generatore usato dai formicai. Profili integrati conservati; piano esplicito solo per formicai, non nuova rete persistente. Wizard sperimentale; liste nella ricetta. Vedere `RETAINED_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.1.md` e `NEXT_PHASES_v2.19-dev.17.1.md`. Cartucce-porta e tappi universali, blocco senza attrezzi, sedi su facce arbitrarie e case ECAD ancora aperti.

Consegna dev.17.1: 1861 file complessivi, tutti i 1828 percorsi della dev.17 conservati. Cache e bytecode esclusi.

## v2.19-dev.17.2 — Universal Door Cartridge
Telaio con guide, inserti intercambiabili aperto/cieco e perno manuale anti-traslazione. 12 nuovi test, 40 regressioni, 6 STEP verificati; wizard non compilato, SQLModel reale non verificato. Vedere `UNIVERSAL_DOOR_CARTRIDGE.md`, `VERIFICATION_v2.19-dev.17.2.md`, `SAL_v2.19-dev.17.2.md` e `NEXT_PHASES_v2.19-dev.17.2.md`. La dev.17.2 è parziale rispetto al piano originale: prossimo incremento dev.17.3 montaggio associativo sui box e sulle facce CAD e ritenzione senza attrezzi delle chiavi strutturali. Il perno della cartuccia non è imperdibile né autobloccante; nessuna prova anti-fuga.

Consegna dev.17.2: 1887 file complessivi, tutti i 1861 percorsi della dev.17.1 conservati. Cache e bytecode esclusi.

## v2.19-dev.17.3 — Mounted Universal Door
Montaggio associativo della cartuccia su facce piane autonome con scasso, piloti e foro passante coordinati; telaio/inserto/perno dipendenti, aggiornamento conservativo e rimozione dedicata. Utilizzabile sul corpo di scatole generiche non legate a classe; non ancora in ricetta OOP/ECAD. 10 test finali, 21 regressioni positive nella sessione iniziale (una sonda troppo corta poi corretta), 9 STL e 9 STEP verificati. Vedi `MOUNTED_DOOR_CARTRIDGE.md`, `VERIFICATION_v2.19-dev.17.3.md`, `SAL_v2.19-dev.17.3.md` e `NEXT_PHASES_v2.19-dev.17.3.md`. Prossimo: fermo imperdibile/rapido e integrazione ricette (dev.17.4), poi attacchi XYZ. Nessuna prova fisica; build SvelteKit e SQLModel reale non verificati.

Consegna dev.17.3: 1922 file complessivi, cache e bytecode esclusi.


Dev.17.4: baionetta rigida per perni cartucce; montaggio autonomo o associativo su facce piane. Residui e prossimo passo dev.18 in `NEXT_PHASES_v2.19-dev.17.4.md`.

## dev.17.4 — completamento, base successiva
Completati nel kernel geometrico: baionetta a due movimenti con indicatore, perno imperdibile con ponte a due metà fissate, chiave strutturale a quattro baionette e cartucce integrate in ricette box/formicai con rigenerazione OOP. Una cartuccia per lato, posa assembly, estrazione alto/basso. Liste ancora nella ricetta; molla/detent, prove fisiche e integrazione nei case ECAD automatici restano aperti, non dichiarati completati. Documenti: `QUICK_LOCK_COMPLETION.md`, `VERIFICATION_v2.19-dev.17.4-completion.md`, `SAL_v2.19-dev.17.4-completion.md`, `NEXT_PHASES_v2.19-dev.17.4-completion.md`. Prossima macrofase dev.18, nessun altro incremento dev.17.x obbligatorio.

Consegna di completamento: 2013 file, tutti i 1956 percorsi della precedente dev.17.4 conservati. Cache/bytecode esclusi. 71 test mirati, 18 STL + 18 STEP; verifiche e limiti in `VERIFICATION_v2.19-dev.17.4-completion.md`.

## dev.18 — Universal XYZ Connections
Attacchi Z nelle ricette box/formicai, raccordo doppio innesto indipendente, torre sopra/sotto moduli, piano esplicito. 27 test finali più 11 regressioni mirate separate, 14 STEP reimportati e 14 STL. Regressione estesa interrotta; SvelteKit e SQLModel reale non verificati. Vedi `UNIVERSAL_XYZ_CONNECTIONS.md`, `VERIFICATION_v2.19-dev.18.md`, `SAL_v2.19-dev.18.md` e `NEXT_PHASES_v2.19-dev.18.md`. Prossimo: dev.19 — torre organica 3D. Rete persistente XYZ, supporti, raccordi laterali/angolati, chiusure, prove fisiche e gate critici rimangono aperti.

Consegna dev.18: 2064 file complessivi, tutti i 2013 percorsi della precedente release conservati; esclusi cache e bytecode.

## dev.19 — Organic 3D Nest
Camere anulari e a settore con profili radiali raccordati, altezze indipendenti, passaggi ruotati e fori laterali. 28 test mirati conclusi, 9 STEP reimportati. Residui: eliche e rampe continue, cavità libere, raccordi laterali, supporti e prove fisiche. Vedere `ORGANIC_3D_NEST.md`, `VERIFICATION_v2.19-dev.19.md`, `SAL_v2.19-dev.19.md`, `NEXT_PHASES_v2.19-dev.19.md`. Prossimo: dev.20 arena esterna modulare.

Consegna dev.19: 2101 file complessivi, tutti i 2064 percorsi precedenti conservati.


## dev.20 — Modular Outworld
Generatore generale per contenitori a pannelli, sette parti con guide e fissaggi coordinati; sportello removibile, passaggi laterali e Z, giunzioni integrate maschio/femmina, piano esplicito per guide laterali. 19 test dedicati e 27 regressioni mirate, 19 STEP e 19 STL. Nessuna prova fisica. Vedere `MODULAR_OUTWORLD.md`, `VERIFICATION_v2.19-dev.20.md`, `SAL_v2.19-dev.20.md` e `NEXT_PHASES_v2.19-dev.20.md`. Prossimo: dev.21 ventilazione, idratazione e sensori.

Consegna dev.20: 2161 file complessivi, tutti i 2101 percorsi precedenti conservati. Cache/bytecode esclusi.

## dev.21 — Ventilation, Hydration & Sensors
Griglia con sede rete, portaprovetta, cornice sensore/display, ventilazione integrata nell’arena. 40 test mirati, 10 STEP reimportati. Montaggio e verifica fisica non completati. Documenti: `VENTILATION_HYDRATION_SENSORS.md`, `VERIFICATION_v2.19-dev.21.md`, `SAL_v2.19-dev.21.md`, `NEXT_PHASES_v2.19-dev.21.md`. Prossimo dev.22, seguito da dev.23 e v2.20.

Consegna dev.21: 2201 file, tutti i 2161 percorsi precedenti conservati. Cache/bytecode esclusi.

## dev.22 — Persistent XYZ Assembly Engine
Connessioni persistenti a traslazione XYZ con guide integrate, chiavi removibili (formicai) e raccordi passanti, propagazione parent-first, ID deterministici dei componenti gestiti, liste di ricetta modificabili per istanza, editor JSON sperimentale, controlli al caricamento e rollback in memoria. Esempio misto box-arena-torre prima/dopo. Residui: orientamenti arbitrari, reti cicliche/multi-parent, connessioni persistenti per accessori generici, riordinamento semantico delle liste, montaggio fisico, build e database. Vedere `PERSISTENT_XYZ_ASSEMBLY.md`, `VERIFICATION_v2.19-dev.22.md`, `SAL_v2.19-dev.22.md` e `NEXT_PHASES_v2.19-dev.22.md`. Prossimo incremento dev.23 — fissaggi e chiusure universali, poi v2.20 elettronica.

Consegna dev.22: 2278 file complessivi; tutti i 2201 percorsi della dev.21 conservati, 77 nuovi percorsi. Cache e bytecode esclusi.

## Incremento dev.23 — Universal Fasteners & Closures (parziale)
Flangia con gola raccordata e guarnizione separata, tappo circolare a battuta e cornice avvitabile; svasatura conica su corpi autonomi e facce piane. API, OOP, wizard sperimentale. 16 test dedicati + 6 regressioni mirate concluse, 5 STEP e 5 STL. Regressione estesa interrotta. Residui: integrazione nei box e case ECAD, ritenzione sportello/provetta, clip/molle, raccordi angolati, tenuta e prove fisiche. Nessuna stima percentuale nuova. Vedere `UNIVERSAL_FASTENERS_CLOSURES.md`, `VERIFICATION_v2.19-dev.23.md` e `NEXT_PHASES_v2.19-dev.23.md`.

## dev.23.1 — Integrated Closures
Guarnizione a filo integrata in scatole, formicai e case ECAD piani/spaziali; svasature nei fori vite esistenti, tappi Z per porta e cornice rete integrata. 18 nuovi + 42 regressioni, 15 STL/STEP verificati, UI sorgente non compilata. Prossimo v2.20 (netlist, ERC/DRC, PCB); residui meccanici conservati. Vedi `INTEGRATED_CLOSURES.md`, `VERIFICATION_v2.19-dev.23.1.md`, `SAL_v2.19-dev.23.1.md`, `NEXT_PHASES_v2.19-dev.23.1.md`.

Consegna dev.23.1: 2358 file; tutti i 2306 percorsi precedenti conservati; 52 nuovi percorsi. Cache e bytecode esclusi.

Consegna: 2391 file; tutti i 2375 percorsi precedenti conservati; 16 nuovi percorsi.

## v2.20-dev.3 — Routing & Hybrid Electronics (parziale)
Autorouting nominale non distruttivo per breadboard, perfboard e stripboard, fili ibridi, tagli espliciti e proposta opzionale di tagli standard, scelta fori compatibili con occupazione e ingombri nominali, limiti di ricerca, verifica e rollback. 21 nuovi + 56 regressioni = 77 test. Demo 3 basette, 16 pin, 8 reti connesse senza errori dopo 5 nuovi fili e 1 taglio. UI sorgente aggiornata, build non verificata. Residui: percorsi 3D, PCB ibrido, case, persistenza, produzione, SPICE e gate storici. Documenti: `HYBRID_ELECTRONICS_ROUTING.md`, `SAL_v2.20-dev.3.md`, `VERIFICATION_v2.20-dev.3.md`, `NEXT_PHASES_v2.20-dev.3.md`.

Consegna: 2411 file complessivi, tutti i 2391 percorsi della release precedente conservati; 20 nuovi percorsi. Cache e bytecode esclusi.

Consegna: 2431 file, tutti i 2411 percorsi precedenti conservati, 20 nuovi.

Consegna: 2450 file; tutti i 2431 percorsi precedenti conservati; 19 nuovi percorsi.

Consegna: 2476 file, 2450 percorsi precedenti conservati, 26 nuovi percorsi, 12 file precedenti modificati (prima del riepilogo).

Consegna: 2504 file; tutti i 2476 percorsi precedenti conservati; 28 nuovi percorsi.

Consegna: 2537 file; tutti i 2504 percorsi precedenti conservati; 33 nuovi percorsi.

Consegna: 2557 file; tutti i 2537 percorsi precedenti conservati; 20 nuovi percorsi.

Consegna: 2577 file; tutti i 2557 percorsi precedenti conservati; 20 nuovi percorsi.


## v2.21-dev.4 — Physical Joint Designer
Cerniera CAD indipendente (due foglie e perno), guida a coda di rondine (Python), frame sul pivot del rig rigido, controllo B-rep campionato, anteprima GLB con texture originale conservata e ZIP STEP/STL. Cinque solidi reimportati. Nessun ancoraggio automatico alla mesh o controllo mesh/CAD; ritenzione, giunti sferici/cardanici/motorizzati e prove fisiche residui. Vedi PHYSICAL_JOINT_DESIGNER.md, SAL_v2.21-dev.4.md, VERIFICATION_v2.21-dev.4.md, NEXT_PHASES_v2.21-dev.4.md. Prossimo: gusci organici e svuotamento.

Consegna: 2645 file; tutti i 2616 percorsi precedenti conservati; 29 nuovi. Suite mirata 295 test, incluse 37 regressioni meccaniche aggiuntive.


## v2.21-dev.7 — Fluidic & Channel Designer
Reti ad albero in millimetri, tubi CAD, distributori con porte, canali organici sigillati con UV invariate e controllo conservativo dei vani. `services/fluidic.py`, route `/organic/fluidic-kit` e `/organic/channel`, pannello OrganicFluidPanel. Vedi docs/FLUIDIC_CHANNEL_DESIGNER.md, SAL e roadmap dev.7. Non certifica pressione, tenuta, portata, raggio di piega o montabilità.

Consegna: 2770 file; tutti i 2739 percorsi precedenti conservati, 31 nuovi. Suite mirata finale 385 test.

Consegna cumulativa dev.8.1: 2891 file, tutti i 2835 percorsi dev.8 conservati.
