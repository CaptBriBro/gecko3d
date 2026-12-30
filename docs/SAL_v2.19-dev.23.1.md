# SAL — Forma Maker Studio v2.19.0-dev.23.1

6 dicembre 2026. Ultimo incremento di integrazione delle chiusure della v2.19. Nessuna nuova percentuale arbitraria di maturità.

| Area | Stato aggiornato |
|---|---|
| Guarnizioni in box/formicai | Gola e parte separata integrate, testate nominalmente |
| Svasature | Nei fori vite esistenti delle ricette compatibili; ECAD piano con viti |
| Tappi Z | Integrati nelle aperture dei box/formicai/arena, connessione rifiutata quando chiusa |
| Rete ventilazione | Cornice di ritenzione integrata nella ricetta griglia |
| ECAD | Guarnizione nei case piani e spaziali; rigenerazione dipendente con ID stabili |
| OOP | Quote e liste per istanza, validazione, rollback; limiti del solver invariati |
| Test | 18 dedicati + 42 regressioni = 60; 15 STEP reimportati, 15 STL |
| UI | Sorgenti aggiornati, TypeScript mirato OK; build Vite non disponibile |
| Qualità e sicurezza | SQLModel reale, migrazioni, sicurezza Python, E2E e prove fisiche ancora aperti |

Residui meccanici: chiusura positiva degli sportelli, serraggio provetta, clip/molle, raccordi angolati, automatizzazione sedi dadi/inserti, tenuta e collaudo; non cancellare i residui di rete, torre e CAD indicati nei SAL storici.

**Prossimo passo diretto: v2.20 Advanced Electronics & PCB**, iniziando da schema, netlist e ERC/DRC; vedere `NEXT_PHASES_v2.19-dev.23.1.md`. Il traguardo v2.19 non equivale a una beta verificata. I gate critici proseguono in parallelo.

---

## Registro storico conservato (non sovrascrive lo stato aggiornato sopra)

# SAL — Forma Maker Studio v2.19.0-dev.23
6 dicembre 2026 | Registro tecnico di avanzamento, non certificazione di prodotto.

## Sintesi
Il SAL v2.15 riportava stime soggettive di copertura funzionale 86% e maturità 55%. Non esiste una matrice dei requisiti completa e pesata né una suite end-to-end certificata: non estrapolare tali percentuali. La copertura è aumentata soprattutto in CAD, OOP e contenitori; la maturità beta resta non dimostrata. I conteggi dei test delle varie release non sono cumulabili. La presente revisione è mirata, non audit esaustivo.

## Cosa è stato sviluppato e cosa rimane
| Area | Stato dei sorgenti e delle verifiche mirate | Residui |
|---|---|---|
| CAD e Sketch | Estrusioni orientate, rivoluzioni, loft, sweep, shell limitata, misure, pattern di delta, profili misti e fori, vincoli e riferimenti planari | Solver generale, isole e contorni interni in tutte le operazioni, riferimenti spigoli/vertici, editor verificato |
| OOP | Classi composite, annidamento, formule multi-sorgente, revisioni assembly, migrazione conservativa, transazioni in memoria, rete persistente XYZ a traslazione, liste per istanza | Rotazioni figli, ereditarietà, migrazioni avanzate, identità semantica nelle liste, persistenza atomica |
| Meccanica | Librerie di giunti, ingranaggi, trasmissioni, iride, agganci e cinematica storici | Cinematica generale, sequenze di montaggio, carichi e prove fisiche |
| ECAD e cablaggi | Dimensioni confermate, bridge nominale verso CAD, routing 3D, raggio minimo, guide, rigenerazione case | Fasci multipolari, fermacavi, ritenzione batterie, ingombri orientati, ottimizzazione termica, integrazione PCB avanzata |
| PCB e simulazione | Schema, millefori, PCB Studio e datasheet intelligence già presenti secondo SAL storico | Completare regole PCB/DRC, netlist, routing, esportazioni produzione e SPICE; non certificati |
| Box e formicai | Flange, coperchi, colonnine, raggi XY per box, attacchi quattro lati, griglia, pareti rette/arco/Bézier, ingressi multipli, coperchi incassati, doppia battuta e cornice, zone rettangolari rialzate e rampe | Svasature, inserti/dadi, guarnizioni, raccordi 3D, reti con cicli/rotazioni, più porte per lato e in Z, zone organiche a profondità variabile e passaggi rialzati, idratazione/ventilazione, sensori, prova anti-fuga |
| Produzione | STL/STEP e strumenti di sezionamento esistenti | Orientamento e supporti di stampa, controllo tolleranze/materiali, incastri e prove fisiche |
| AI e Python | Servizi strutturati condivisi, Python OOP, LLM agnostico | Isolamento Python (critico), test dei provider, approvazioni e flusso AI unificato |
| UI | Editor sperimentali e wizard Svelte, controlli TS mirati | Dipendenze installabili, build completa, browser e UX |
| Qualità/persistenza | Test mirati reali del kernel e log storici | SQLModel reale, migrazioni DB, regressione completa, API HTTP ed E2E, performance, backup |
| Sicurezza/deploy | Prototipo locale | Autenticazione, isolamento utenti, sandbox, installazione riproducibile, deployment beta |

## Evoluzione dopo v2.15
- v2.16–17: cablaggi avanzati, rigenerazione spaziale, grafo e controllo stato obsoleto.
- v2.18 dev.1–11: CAD e sketch avanzato, vincoli, profili misti, pattern, contorni interni, riferimenti planari, editor grafico e riparazione riferimenti.
- v2.19 dev.1–6: link parametrici, classi composite, versioni, formule, CAD/ECAD, transazioni e flange.
- v2.19 dev.7–12: formicai modulari, labirinti, griglia XY, quattro attacchi, fissaggi e raggi, pareti indipendenti, archi, ingressi multipli e Bézier campionate.

## Prossimi passi, in ordine consigliato
1. Consolidare la rete persistente già introdotta (alberi di traslazione X/Y, verifica campionata, rollback in memoria); rotazioni figli e liste geometriche per istanza restano aperte. Conservare compatibilità.
2. Formicai: camere a profondità variabile, accessibilità, editor grafico, porte indipendenti, idratazione, ventilazione, sensori. Prove fisiche e anti-fuga prima dell'utilizzo con animali.
3. v2.20 Advanced Electronics & PCB: completare elettronica e PCB, senza riscrivere il kernel CAD.
4. v2.21 Print & Manufacturing Studio: tolleranze, fissaggi, materiali, stampa e montaggio.
5. v2.22 Unified AI Designer; v2.23 integrazione interfaccia; v2.24 stabilizzazione e test end-to-end; v3.0 beta solo se verificata.

## Gate critici per la beta (da avviare in parallelo, non rimandare alla fine)
- Installazione backend/frontend riproducibile, dipendenze reali, build SvelteKit, type checking completo.
- Persistenza SQLModel reale, migrazioni, backup e ripristino; atomicità database.
- Isolamento esecuzione Python, autenticazione e isolamento utenti. Non esporre il prototipo direttamente in rete.
- Regressione completa, API HTTP, browser end-to-end, prestazioni e prove fisiche.
- Checklist di accettazione per release: copertura dei requisiti, niente bug bloccanti, test e report riproducibili.

## Dati storici dev.12
1638 file complessivi (precedente 1614); 59 test mirati conclusi, 9 nuovi; 5 STL + 5 STEP verificati con reimportazione; tre immagini di geometrie reali. Report e log inclusi.

## Incremento dev.13
Coperchio incassato e doppia battuta con lastra e cornice aperta per scatole generiche e formicai; quote per istanza, fori e piloti coordinati. Rete persistente iniziale per formicai, riallineamento parent-first, rifiuto incompatibilità; non solver di vincoli generale. Vedere rapporto dev.13 per verifiche effettive. Priorità prossima: profondità individuale delle camere, idratazione/ventilazione e ritorno alla roadmap elettronica.

## Incremento dev.14
Pavimenti rialzati con rampe integrali: 15 test finali, 6 STEP verificati. Regressione estesa interrotta. Il prossimo incremento è idratazione e ventilazione; poi fissaggi avanzati e ripresa v2.20. Nessun aggiornamento arbitrario delle percentuali storiche.


## v2.19-dev.15 — connettori, idratazione e torre
Guide meccaniche laterali rettangolari/a coda di rondine e quattro supporti per impilamento Z con calcolo esplicito della posa e cinque campioni; tunnel sullo stesso lato non combinabile per ora. Cartuccia idratazione removibile. Nuova ricetta `tower_nest` (timeline, API meccanica, classi OOP, Python e wizard sperimentale): ripiani circolari alternati, tubo nominale, coperchio con bocchettone superiore e tappo cieco opzionale. Vedere `docs/MODULAR_CONNECTORS_AND_TOWER.md`. Non confondere impilamento strutturale con comunicazione biologica; nessuna prova anti-fuga. Rete persistente Z, cartucce-porta universali, adattatori torre-box, ventilazione e prove fisiche ancora aperte.

Priorità residue: modulo porta removibile universale, bocchettoni e adattatori su tutte le facce dei box, rete Z persistente, torre a camere organiche, outworld, ventilazione e sensori; mantenere roadmap v2.20–v3.0 e gate critici DB/sicurezza/build.

Consegna: 1763 file; tutti i 1708 percorsi della dev.14 conservati. 23 test finali superati, 64 regressioni concluse prima della torre; 15 STL e 15 STEP dimostrativi verificati.

## Incremento corrente dev.16
Chiavi doppie removibili, guide femmina su entrambi i moduli, piano esplicito X/Y con 9 campioni di inserimento dal basso; combinazione con tunnel e porticine disassate. 15 nuovi test superati e 37 regressioni concluse. 10 STL/10 STEP reimportati, esempio con cornici/pannelli, due chiavi e intersezione massima 0 mm³. Il piano non è persistente; fermo assiale e accesso dall’alto rimangono aperti. Il profilo rettangolare serve a centrare, non trattiene lateralmente.

## Prossime fasi aggiornate (prevalgono sul piano storico)
Vedere [NEXT_PHASES_v2.19-dev.16.md](NEXT_PHASES_v2.19-dev.16.md) per deliverable e criteri di accettazione: accesso dall’alto e cartucce, attacchi Z, torre organica, outworld, ventilazione/idratazione/sensori, rete persistente con chiavi, chiusure/fissaggi avanzati; poi roadmap v2.20–v3.0. Gate critici in parallelo.

Consegna dev.16: 1798 file complessivi, tutti i 1763 percorsi della dev.15 conservati; esclusi cache e bytecode generati.

## v2.19-dev.17 — Quick Connect & General Joint Library
Profili di guida condivisi (rettangolare/coda di rondine), comando generico `joint_key` e alias legacy, chiavi estraibili dall’alto con presa e cava cieca per coperchi pieni, maschio/femmina integrati anche nell’ordine inverso. Nuove opzioni wizard e Python. Piano esplicito X/Y, non rete persistente. 47 test aggregati conclusi (10 nuovi), 11 finali dedicati incluso progetto storico; non sommare sessioni. 8 STEP/8 STL dimostrativi, intersezione massima 0 mm³. Limiti: nessun fermo anti-estrazione, cartuccia-porta universale, applicazione automatica delle sedi su facce generiche o accesso superiore con cornice. SQLModel reale e build SvelteKit non verificati. Vedere `GENERAL_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.md` e `NEXT_PHASES_v2.19-dev.17.md`.

Il piano dev.17 è parzialmente completato. Vedere [prossime fasi e gate](NEXT_PHASES_v2.19-dev.17.md), che prevalgono sul piano precedente. Nessuna percentuale arbitraria di maturità.

Consegna dev.17: 1828 file complessivi; tutti i 1798 percorsi della dev.16 conservati. Cache e bytecode esclusi.


## v2.19-dev.17.1 — Retained Universal Joints
Chiavi estraibili dall’alto anche con coperchi incassati a filo e cornici, senza tagliare il pannello intermedio. Fermo opzionale a vite: quattro fori passanti nella presa, due fori coperchio e due piloti per host; ferramenta non modellata. `box_closure` supporta `side_rails` per `panel_frame` e `recess_adjustable` tramite lo stesso generatore usato dai formicai. Profili integrati conservati; piano esplicito solo per formicai, non nuova rete persistente. Wizard sperimentale; liste nella ricetta. Vedere `RETAINED_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.1.md` e `NEXT_PHASES_v2.19-dev.17.1.md`. Cartucce-porta e tappi universali, blocco senza attrezzi, sedi su facce arbitrarie e case ECAD ancora aperti.

Il piano aggiornato è [NEXT_PHASES_v2.19-dev.17.1.md](NEXT_PHASES_v2.19-dev.17.1.md); prevale sui piani storici. Nessuna percentuale arbitraria di maturità.

Consegna dev.17.1: 1861 file complessivi, tutti i 1828 percorsi della dev.17 conservati. Cache e bytecode esclusi.

## Incremento corrente dev.17.2
Cartuccia-porta autonoma con guide, inserto passante/cieco e perno manuale removibile. Tre solidi, timeline condivisa, comando Python e OOP, wizard sperimentale. 12 nuovi test e 40 regressioni; 6 STEP e 6 STL verificati. Il montaggio automatico sulle facce dei box, il fermo strutturale senza viti e il perno imperdibile sono ancora aperti. Il piano corrente è [NEXT_PHASES_v2.19-dev.17.2.md](NEXT_PHASES_v2.19-dev.17.2.md), prevale sullo storico. Gate di qualità invariati; nessuna percentuale arbitraria.

Consegna dev.17.2: 1887 file complessivi, tutti i 1861 percorsi della dev.17.1 conservati. Cache e bytecode esclusi.

## Incremento dev.17.3 — Mounted Universal Door
Montaggio associativo su facce planari autonome, anche sulla parete di una scatola generata non vincolata a classe: passaggio, scasso, piloti e tre componenti dipendenti. 10 test finali superati, 21 test storici positivi nella prima sessione con un errore della sonda poi corretto; 9 STL e 9 STEP verificati. Build, SQLModel reale, sicurezza e prove fisiche ancora aperte. Fermo imperdibile, blocco rapido delle chiavi, montaggio nella ricetta OOP/ECAD e integrazione rete rimangono in backlog. Il prossimo incremento proposto è dev.17.4 (vedere `NEXT_PHASES_v2.19-dev.17.3.md`), seguito dagli attacchi passanti XYZ, torre organica, outworld, ventilazione/sensori, rete XYZ e chiusure, poi roadmap generale v2.20–v3.0.


## Incremento dev.17.4
Perno a baionetta rigida per cartucce autonome e montate su facce piane. Parametri condivisi, rotazione 90°, arresto geometrico assiale. Perno libero conservato. Non ancora imperdibile, nessun fermo rapido per chiavi strutturali, nessuna integrazione in ricette OOP box/ECAD. Prossimo incremento: dev.18 (attacchi passanti Z). Residui rinviati alle fasi dev.22/23, non cancellati. Vedere `NEXT_PHASES_v2.19-dev.17.4.md`.

Verifiche dev.17.4: 29 test, 9 STEP, 9 STL, intersezione nominale 0 mm³; vedere rapporto dedicato.


## Revisione finale di completamento dev.17.4
Completati geometricamente: baionetta protetta a due movimenti, perno imperdibile con ponte montato, chiave strutturale con quattro perni manuali, cartucce nelle ricette box/formicai (una per lato, estrazione alto/basso, aggiornamento OOP). 71 test mirati finali, 17 nuovi e 54 regressioni; 18 STL e 18 STEP verificati. TypeScript mirato OK; build SvelteKit/Vite e SQLModel reale non verificati. I test delle diverse release non si sommano.

Residui: molla/detent per mantenere quota bloccata, ritenzione dei perni strutturali, più porte per lato, liste per istanza, ECAD automatico e prove fisiche. Nessuna percentuale arbitraria di maturità.

Il piano corrente è [NEXT_PHASES_v2.19-dev.17.4-completion.md](NEXT_PHASES_v2.19-dev.17.4-completion.md), che prevale sui piani storici. Prossima macrofase dev.18, nessun'altra dev.17.x obbligatoria.

Consegna di completamento: 2013 file, tutti i 1956 percorsi della precedente dev.17.4 conservati. Cache/bytecode esclusi. 71 test mirati, 18 STL + 18 STEP; verifiche e limiti in `VERIFICATION_v2.19-dev.17.4-completion.md`.

## v2.19-dev.18 — incremento corrente
Aperture circolari parametriche in Z nelle ricette box e formicai; raccordo universale a doppio innesto; torre con bocchettone superiore XY, tappo opzionale e foro base allineato al primo ripiano. Piano esplicito di posa e verifica campionata; non una rete persistente o un supporto strutturale. 19 nuovi test + 8 regressioni torre = 27 nella sessione finale; altre 11 regressioni mirate in sessione separata; regressione estesa interrotta. 14 STL e 14 STEP (STEP reimportati). GUI non compilata, SQLModel reale non verificato, nessuna prova fisica. Rimangono raccordi laterali/angolati, tappi circolari, supporti, guarnizioni, rete XYZ, accessibilità globale e test anti-fuga. Prossimo: dev.19 torre organica 3D; vedere NEXT_PHASES_v2.19-dev.18.md.

Consegna dev.18: 2064 file complessivi, tutti i 2013 percorsi della precedente release conservati; esclusi cache e bytecode.

## Incremento dev.19 — Organic 3D Nest
Camere anulari e settori con raccordi esatti, altezza/profondità/raggio/angoli per camera, rotazione dei passaggi e aperture laterali. Default torre precedente conservato, integrazione Python/OOP/wizard. 14 nuovi test + 14 regressioni mirate; 9 STL e 9 STEP reimportati. Nessun aggiornamento arbitrario delle percentuali. Residui: rampe ed eliche continue, camere libere, raccordi e chiusure laterali, sostegni strutturali, prove fisiche. Prossimo incremento dev.20 arena; quattro macrofasi prima di v2.20. Vedere `NEXT_PHASES_v2.19-dev.19.md` e `VERIFICATION_v2.19-dev.19.md`.

Consegna dev.19: 2101 file complessivi, tutti i 2064 percorsi precedenti conservati.


## Incremento dev.20 — Modular Outworld
Arena parametrica in sette parti; quattro pannelli, doppia guida, quattro piloti, cornice, sportello removibile, raggio XY, fori laterali nel basamento e fori passanti Z. Guide meccaniche maschio/femmina integrate, piano esplicito di accoppiamento laterale e compatibilità con il raccordo verticale. Python OOP e wizard sperimentale. 19 test nuovi + 27 regressioni mirate; 19 STL e 19 STEP verificati. Non certificati: chiusura anti-fuga, sportello bloccabile, supporto portante, comunicazione laterale accoppiata, lavorazione delle lastre, ventilazione, build completa, SQLModel reale e regressione integrale. Prossimo dev.21; tre macrofasi prima di v2.20. Vedi `NEXT_PHASES_v2.19-dev.20.md`.

Consegna dev.20: 2161 file complessivi, tutti i 2101 percorsi precedenti conservati. Cache/bytecode esclusi.

## Incremento dev.21 — Ventilation, Hydration & Sensors
Tre generatori universali (griglia, portaprovetta, cornice display) e feritoie parametriche nello sportello arena. 21 test dedicati e 19 regressioni; 10 STL/STEP verificati. Residui: fermo rete e provetta, dosaggio e tenuta, montaggio automatico, passaggi cavi e integrazione sensori reali. Prossimo: dev.22 rete XYZ; due macrofasi prima della v2.20. Nessuna nuova percentuale arbitraria.

Consegna dev.21: 2201 file, tutti i 2161 percorsi precedenti conservati. Cache/bytecode esclusi.

## Incremento precedente dev.22
- Rete persistente XYZ per box, formicai, arene e torri: modalità rail, key (formicai) e vertical. Generazione/rigenerazione coordinata delle chiavi e raccordi, rilascio con rimozione dei componenti gestiti. Limite 12 istanze, un genitore per figlio.
- Liste geometriche di generatori modificabili nel costruttore, update, copia e transazione della singola istanza; classe invariata. Formule e link restano numerici.
- Esempio misto: aumento box 100→110 mm, altezza 30→38, attacco X 12→16; arena X 110,25→115,25; torre X −12→−8, Z 35→43. 14 parti con ID invariati, 28 STEP reimportati e 28 STL (prima e dopo), zero intersezioni volumetriche misurate.
- Residui: rotazioni arbitrarie, vincoli multipli, reti chiuse, componenti accessori montati come relazioni persistenti, aggiornamento specifica raccordo in situ, identità semantica stabile per riordinamenti, sostegni strutturali e verifica fisica. Gate DB, build, sicurezza e E2E sempre aperti.

Priorità correnti: dev.23 fissaggi/chiusure universali, quindi v2.20 elettronica/PCB. Vedere `NEXT_PHASES_v2.19-dev.22.md`; il piano corrente prevale sui passi storici sopra.

Consegna dev.22: 2278 file complessivi; tutti i 2201 percorsi della dev.21 conservati, 77 nuovi percorsi. Cache e bytecode esclusi.

## Incremento dev.23 — Universal Fasteners & Closures (parziale)
Flangia con gola raccordata e guarnizione separata, tappo circolare a battuta e cornice avvitabile; svasatura conica su corpi autonomi e facce piane. API, OOP, wizard sperimentale. 16 test dedicati + 6 regressioni mirate concluse, 5 STEP e 5 STL. Regressione estesa interrotta. Residui: integrazione nei box e case ECAD, ritenzione sportello/provetta, clip/molle, raccordi angolati, tenuta e prove fisiche. Nessuna stima percentuale nuova. Vedere `UNIVERSAL_FASTENERS_CLOSURES.md`, `VERIFICATION_v2.19-dev.23.md` e `NEXT_PHASES_v2.19-dev.23.md`.

Consegna dev.23: 2306 file, 2278 percorsi precedenti conservati, 28 nuovi.

Consegna dev.23.1: 2358 file; tutti i 2306 percorsi precedenti conservati; 52 nuovi percorsi. Cache e bytecode esclusi.
