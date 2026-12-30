# Roadmap — v2.23-dev.15

| Versione | Obiettivo |
|---|---|
| v2.20-dev.4.2 | RLC, deck semiconduttori, ngspice adapter, fondazione MCP; residui SPICE live e non lineare |
| v2.21-dev.1 | CLI MCP, OAuth, grant, archivio GLB e job; consegnata con residui live/GUI |
| v2.21-dev.2 | Segmentazione geometrica locale/remota, texture e parti GLB — consegnata con residui |
| v2.21-dev.2.1 | Taglio planare, cap/repair planari, topologia per spigoli, UV e sorgente preservati — consegnata; misure/spessori, riparazione volumetrica e autointersezioni residui |
| v2.21-dev.3 | Skeleton & Rigging: cinematica rigida locale, proposta MST, overlay, ricetta e pose GLB consegnati; skinning locale e Tripo live residui |
| v2.21-dev.4 | Cerniera e guida CAD, studio e overlay a pivot, STEP/STL; consegnata con residui: ancoraggi reali, altri giunti e collisioni mesh/CAD |
| v2.21-dev.5 | Guscio organico e rinforzi locali, taglio accesso, griglia CAD piana parametrica — consegnati con residui |
| v2.21-dev.5.1 | Surface Grid avanzato: sei pattern CAD, densità a due zone, keepout; perforazione organica proiettata voxel, API e GUI sorgenti. Non conformale geodetica, non UV sul derivato |
| v2.21-dev.6 | Internal Cavity Designer: vani chiusi, ingombri nominali, distanziali, pilot, API e GUI sorgenti consegnati; accessi, montabilità, import ECAD e supporti in vuoti esistenti residui |
| v2.21-dev.7 | Fluidic: tubi e distributori CAD a rete, porte aperte, canali organici sigillati e margini conservativi — consegnato primo incremento |
| v2.21-dev.7.1 | Consegnata: tubo con curve tangenti, riduttore coassiale, condotti organici passanti a due bocche e protezione cavità/keepout voxel, API e GUI sorgenti. Residui: reti curve ramificate, diametri per ramo, raccordi di tenuta, serbatoi e simulazione |
| v2.21-dev.8 | Primo incremento consegnato: inviluppo ECAD/CAD verificato, vano organico texturizzato, split, anteprima, snapshot e kit |
| v2.21-dev.8.1 | Cartuccia meccanica, sede organica, appoggi integrali con piloti e passaggi allineati, controllo ingombri ECAD, API/GUI sorgenti — consegnato |
| v2.21-dev.8.2 | Primo incremento: sedi cieche contrapposte per perni/magneti, fermapannelli CAD, API e GUI sorgenti; ritenzione fisica non verificata |
| v2.21-dev.8.3 | Cerniera esterna +X, due piloti e adattatori, ponte a viti nominali opzionale, controllo pose campionate, kit e GUI sorgenti — consegnato |
| v2.21-dev.8.4 | Gola perimetrale, proxy guarnizione, canale sigillato separato da ECAD, inserto a guide removibile in vano aperto — primo incremento consegnato |
| v2.21-dev.8.5 | Primo incremento: porte inferiori a U, raccordi flangiati con sede anulare, conservazione UV sulle zone non lavorate — consegnato |
| v2.21-dev.8.6 | Consegnato: flange con fori passanti e piloti ciechi, sedi perno/magneti combinate con gola e porte; API e GUI sorgenti |
| v2.21-dev.8.7 | Consegnato: inserti con piloti e passanti opzionali, sportelli su aperture esistenti, operazioni successive verificate, API/GUI sorgenti |
| v2.21-dev.8.8 | Consegnato incremento combinato cerniera/ponte, guarnizione e porte avvitabili, controlli post-foratura. Aperture nuove su superfici curve e giunti orientabili restano backlog |
| v2.21-dev.9 | Primo incremento consegnato: TPMS Gyroid/Schwarz P sigillati, gradiente di soglia, zone protette, pelle e UV invariate, rapporti e kit |
| v2.21-dev.9.1 | Consegnato incremento: target uniforme sigillato, drenaggi espliciti voxel, screening di sei direzioni, 3MF Core |
| v2.21-dev.9.2 | Consegnato: drenaggio automatico assiale, screening voxel spessore e supporto, mappe di sezione e report |
| v2.21-dev.9.3 | Consegnato incremento: rinforzi graduati, target finale drenato, sonda discreta di accessibilità, kit geometrico per slicer. Residui non assiali, profili e slicing reali, ottimizzazione strutturale |
| v2.22-dev.1 | Consegnato: Unified Designer a singola azione, 12 famiglie, provider strutturato/manuale, consenso, fingerprint, review e kit |
| v2.22-dev.2 | Consegnato: DAG ordinato, dipendenze output→input tipizzate, approvazioni per nodo e export non distruttivo con manifest e input; contesto selettivo/provider reali, persistenza e import atomico residui |
| v2.22-dev.3 | Consegnato primo incremento: immagini/PDF selezionati, preview testo/PNG/destinazione, consenso e kit Tripo locale; live e GUI browser non verificati |
| v2.22-dev.4 | Consegnato: SQLite checkpoint, ripresa prefisso, CAS, manifest evidenze, export selettivo e pubblicazione singola mesh diretta; residui: cache, backup, import atomico e invalidazione per ramo |
| v2.23-dev.1 | Editor visuale DAG e modifica strutturale consegnati nei sorgenti; collaudo UI aperto |
| v2.23-dev.2 | Consegnato nei sorgenti: ispettore tipizzato su 12 famiglie, bozza JSON condivisa, selezione superficie radice per griglia; browser aperto |
| v2.23-dev.3 | Consegna sorgenti: modalità guidata predefinita, esempi locali, drag/zoom/navigazione, anteprime mesh già approvate; build/browser aperti |
| v2.23-dev.4 | Consegna sorgenti: Inizia qui, CAD rapido, ERC, import GLB e handoff al workflow; collaudo UI aperto |
| v2.23-dev.5 | Consegnato nei sorgenti: contenitori guidati con quattro chiusure, export separato, collegamento elettrico con bozza/ERC/CAS |
| v2.23-dev.6 | Consegnato nei sorgenti: inserimento componenti, ricerca libreria, posizione nominale, ERC/CAS, estensione reti |
| v2.23-dev.7 | Consegnato nei sorgenti: griglia su derivato con binding SHA-256/scala, esempio guidato, contenitore da elettronica con preflight/anteprima/export; browser aperto |
| v2.23-dev.8 | Consegnato nei sorgenti: aperture proiettate su gusci e porte cliccabili, alternativa a pulsanti; browser aperto |
| v2.23-dev.9 | Consegnato: accessi CAD esatti aggiuntivi, riepilogo porte, accesso diretto Organic; browser aperto |
| v2.23-dev.10 | Consegnato nei sorgenti: salvataggi guidati locali, ripresa dalla home, avvisi perdita dati, ricalcolo obbligatorio; browser aperto |
| v2.23-dev.11 | Consegnato nei sorgenti: backup configurazione, copia progetto, import singole misure, preflight; build/browser aperti |
| v2.23-dev.12 | Consegnato incremento ZIP progetto/misure/GLB/checkpoint compatibili, manifest e copia isolata; browser e riferimenti esterni aperti |
| v2.23-dev.13 | Consegnati avvio configurabile e backup STEP/PDF collegati |
| v2.23-dev.14 | Consegnato registro ripristino, recupero esplicito offline e test interruzioni reali; gate completi aperti |
| v2.23-dev.15 | Consegnato backup v3 dei piani spaziali aggiornati e snapshot checkpoint; collaudo completo e ibridi aperti |
| v2.23-dev.16 | Gate installazione/build/API/DB/browser, migrazione ricette ibride compatibili, usabilità |
| v2.23 | Interfaccia completa, browser e UI provider |
| v2.24 | Stabilizzazione, sicurezza, backup, SQLModel, migrazioni e regressione integrale |
| v3.0 | Beta solo a gate superati |

Criteri in ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md. Conservare tutti i residui storici. Validare OAuth e SDK reali, upload/download effettivi con account autorizzato, nessun job a pagamento senza consenso; UI sessione e revoca, quote e backup asset. REST developer alternativa non ancora implementata. Nessuna falsa equivalenza fra rig e giunti meccanici o geometria e tenuta idraulica.

Requisito aggiunto: scelta locale/Tripo MCP e texture visibile su originali e derivati. Valutare CGAL SDF e segmentazione semantica locale, decoder compressioni; nessun costo remoto senza consenso.

Requisito aggiunto: cornice, spessore nervature, passo/densità, pattern, spessore parete, orientamento, volume risparmiato. Reticoli interni e pelle impermeabile separati dalle griglie passanti.

Residui specifici: mappatura conformale vera e misura geodetica delle nervature, trasferimento UV su derivati volumetrici, reticoli gyroid/TPMS con pelle continua, gradiente densità continuo e analisi strutturale; mantenerli in backlog della dev.8/dev.9 senza bloccare camere e fluidica.

Dev.7: iniziare da canali parametrici in materiale pieno, tubi separati e raccordi; controllo separazione fra rete acqua e vano elettronico, porte esplicite; tenuta e pressione richiedono collaudo fisico.

Residui fluidici: nessuna portata o tenuta certificata; rete ad albero a diametro uniforme, giunzioni locali, canali organici sigillati. Prima di dichiarare assemblaggio idraulico funzionale occorrono porte, guarnizioni, verifiche di montaggio e collaudo fisico.

Dev.7.1: mantenere distinti il canale organico sigillato con UV (dev.7) e la sottrazione passante voxel con derivato neutro. Rimangono da sviluppare aperture associative su vecchi canali, trasferimento UV, booleane mesh esatte, raccordi con guarnizioni e ritenzione, componenti idraulici e verifica fisica. Dev.8: collegare componenti ECAD e CAD agli asset organici mediante riferimenti e trasformazioni persistenti, protezione delle camere, supporti, accessi e ancoraggio reale dei giunti.

Dev.8: il vano è comune e rettangolare, non ottimizzato; le due metà sono separate ma non trattenute. I CAD sono indipendenti, non fissati. La prossima fase deve introdurre appoggi e attacchi verificati, preservare canali e camere, integrare componenti idraulici, verificare accessibilità e collegamenti.

Dev.8.1: la cartuccia è removibile, può poggiare su appoggi integrali organici con passaggi per viti. Ritenzione e resistenza fisica non verificate; coperchio organico non fissato; pannello senza clip. ECAD controllato per inviluppi nominali, non per contatti PCB reali. Completare dev.8.2 prima di dichiarare assemblaggio organico funzionale.

Dev.8.2: sedi geometricamente verificate ma hardware non fissato/certificato; le clip sono kit CAD separato. Non dichiarare chiusura funzionale o resistenza senza prove. Dev.8.3 continua i residui dell’assemblaggio prima di manufacturing.

Dev.8.3: cerniera esterna ancorabile con ferramenta nominale, ponte da smontare prima dell’apertura. Nessuna verifica fisica; taglio +X può rimuovere molto materiale. Dev.8.4 mantiene guarnizioni, altri giunti, accessi, integrazione idraulica e supporti nei vuoti.

Dev.8.4: la gola è rettangolare a due profondità, non una guarnizione qualificata; il canale resta chiuso, il supporto è removibile e non ancorato. Le verifiche fisiche, gli accessi e la combinazione con la cerniera rimangono aperti.

Dev.8.5: il fondo piano apre due porte dal nuovo lume a U; il raccordo è indipendente e non trattenuto. Il vecchio canale sigillato non viene aperto direttamente. Non dichiarare tenuta o idoneità a uso idraulico. Prossimo incremento dev.8.6: chiusure combinate e fissaggi, poi Print & Manufacturing con griglie e reticoli.

Dev.8.6: predisposizione geometrica al serraggio, non ritenzione fisica. Sedi perno/magneti combinate con guarnizione e porte; cerniera, ponte e clip non ancora combinate. Dev.8.7 completa residui meccanici prima della fase dev.9 manufacturing e reticoli.

Dev.8.7: sportello non crea una nuova apertura e non garantisce tenuta; fissaggio inserto nominale con gioco 0,05 mm e senza hardware. Demo sequenziale su un corpo aperto, non sul circuito idraulico. Prossimo: dev.8.8 per consolidare le chiusure combinate e accessi; poi dev.9 Print & Manufacturing, gyroid/TPMS, densità e griglie.

Dev.8.8: cerniera +X e ponte combinati con gola e porte inferiori; proxy guarnizione solo chiuso, nessuna verifica cinematica elastomero/tenuta. Nuove aperture arbitrarie e giunti orientabili, magneti combinati con cerniera, sportelli e ferramenta reale restano in backlog. Passare alla dev.9 per reticoli volumetrici, mantenendo i residui meccanici e fluidici espliciti.

Dev.9: nuovo reticolo volumetrico sigillato, distinto dalla griglia superficiale. La soglia non è una percentuale esatta di densità; i risultati dipendono dalla forma. Drenaggio, pareti/nervature esatte, mappatura conformale, FEA e prove fisiche ancora aperti.

Dev.9.1: target uniforme sigillato, drenaggi espliciti sul sorgente con derivato neutro, connettività discreta e screening angolare. Non dichiarare stampabilità, resistenza, pulizia o tenuta. 3MF Core mesh verificata con Trimesh, non slicer. Prossimo dev.9.2 per consolidare verifiche manufacturing; poi v2.22 Unified AI Designer.

Dev.9.2: il routing automatico è una ricerca assiale limitata; analisi spessore e supporto sono indicatori voxel, non misure continue o traiettorie di stampa. Restano ottimizzazione locale, target drenato, trasferimento UV, slicer e prove fisiche; poi v2.22 Unified AI Designer.

Dev.9.3: calibrazione drenata con 12 tentativi e volume finale; rinforzi scelti dall’utente; sonda EDT di accessibilità e kit neutro orientato. Non rappresentano simulazione, drenaggio fisico, misura continua o G-code. Prossimo v2.22-dev.1: Unified AI Designer, ricette validate, routing provider agnostico, proposte e approvazioni esplicite; mantenere i residui storici e introdurre collaudi reali prima della beta.

Dev.1: i provider sono opzionali, la modalità manuale è verificata; il coordinatore non pianifica catene autonome, non invia GLB/immagini/PDF, non usa Tripo e non certifica la producibilità. Dev.2: introdurre piano tipizzato con dipendenze, preview e approvazione per ogni nodo, nessuna esecuzione su input obsoleti; valutare riduzione dello schema, gestione dello stato e test provider live esplicitamente autorizzati. Dev.3: ingressi multimodali con selezione delle evidenze e bridge Tripo separato. Tutti i residui storici rimangono aperti.

Dev.2: workflow limitato a otto nodi con ricalcolo deterministico e approvazione di ogni prefisso; riferimenti progetto/mesh espliciti, nessuna scrittura DB o archivio, nessuna esecuzione remota. Gli hash sono impronte di coerenza, non autenticazione. Tutti i residui precedenti restano aperti. Dev.3: input multimodale con evidenze esplicite, Tripo MCP autorizzato separatamente, verifica trasferimenti e spesa; editor DAG, cache, ripresa e import transazionale in backlog.

Dev.3: selezione delle evidenze e invio approvato mediante adattatori esistenti; Tripo resta client locale con grant/upload/job distinti. Non ancora OCR, evidenze persistenti, integrazione OAuth GUI o esecuzione reale provider. Prossimo: dev.4, poi v2.23.

Dev.4: checkpoint SQLite locale, ripresa e ricalcolo del prefisso, manifest evidenze senza allegati, export selettivo e pubblicazione esplicita di un derivato diretto. Revisioni CAS senza cronologia completa, niente cache persistente, import di catene/progetti non atomico, invalidazione globale. Prossimo v2.23-dev.1: editor visuale DAG, navigazione checkpoint, revisione visuale, build e test browser. Tutti i residui precedenti restano aperti.

Dev.1 UI: grafo SVG e ispettore integrati, 16 test pure TS, 9 backend schema. Nessun build/browser o deployment reale. Mantenere invalidazione globale, backend autorevole e checkpoint espliciti. Tutti i residui precedenti restano aperti.

Dev.2 UI: parità schema Pydantic, campi tipizzati e pick simulato per griglia da mesh radice. Niente collaudo click/browser, nuova faccia B-rep o selezione sui derivati. Conservare tutti i residui e mantenere backend e approvazioni autorevoli.


Dev.3 UI: requisito permanente di semplicità per non esperti. Prossimo dev.4: installazione/build reale, verifiche task-based (creare un tubo, importare un modello, svuotarlo, modificare una parete, recuperare un errore, salvare e scaricare); misurare completamento senza assistenza e correggere ostacoli. Applicare progressive disclosure a tutti i workbench. Nessuna percentuale di usabilità presunta. Layout session-only, collegamenti da selettori, selezione diretta dei derivati ancora aperta. Tutti i residui precedenti restano in backlog.

Dev.4: pagina iniziale orientata alle attività, strumenti avanzati accessibili. Build bloccata da dipendenze npm assenti e DNS. Tutti i residui precedenti rimangono aperti; priorità test reali di usabilità prima della beta.

Dev.5: contenitori e collegamenti semplici; nessun nuovo motore, i precedenti restano disponibili. Il circuito spaziale richiede l’editor completo. Dev.6: completare i percorsi rimasti, prioritario installare/compilare realmente e provare con principianti. Nessuna prova fisica o online.

Dev.6: inserimento guidato e reti estese senza sostituire definizioni o duplicare pin; controllo nominale, non routing o simulazione. 118 test mirati, build/browser aperti. Dev.7: collegare la selezione del derivato alla sua impronta di sorgente persistente, invalidare se cambia il predecessore; nessuna scorciatoia che applichi coordinate obsolete. Semplicità per principianti e verifica esplicita restano requisiti permanenti.

Dev.7: riuso dei motori reali, persistenza binding superficie, invalidazione globale dei token; 137 test mirati. Case planare semplice e kit indipendente, non certificazione fisica. Aperture generiche, porte grafiche e collaudo browser restano aperti. Prossimo dev.8, mantenendo semplicità prioritaria.

Dev.8: aperture rettangolari/ellittiche su gusci, nuova azione Unified, provenance, porte click-to-connect. Prossimo dev.9: accessi CAD per connettori, collegamento ingombri elettronici, navigazione e UX, build e test reali. Nessuna tenuta fisica certificata. Tutti i residui storici rimangono in backlog.

Dev.9: accessi manuali B-rep su case semplice, porte nominali, margini verificati; non certificazione passaggio completo cavi. Next step dev.10: ripresa bozze, navigazione, test reali. Conservare tutti i residui precedenti.

Dev.10: bozze locali separate per progetto e attività, nessun autosalvataggio o backup completo. 158 test mirati passati, 1 saltato; browser aperto. Dev.11: priorità avvio/build reale, backup verificato e collaudo con principianti prima della release v2.23.

Dev.11: portabilità configurazione senza binari, copie nuove bloccate se riferimenti esterni noti; nessun ripristino automatico delle dipendenze. 178 test mirati, 1 saltato. Preflight esplicito, cache npm assente. Prossimo dev.12: gate reale e backup completo senza compromettere la semplicità. Tutti i residui storici rimangono aperti.

Dev.12: backup GLB/checkpoint compatibili, non integrale. 166 test mirati, prova di replay identico. Next dev.13: priorità reale ai gate di collaudo, recupero crash e migrazione dipendenze STEP/PDF/spatial. Conservare tutti i residui precedenti.


Dev.13: avvio porta personalizzabile, backup STEP/PDF collegati e test di retrocompatibilità. 196 test mirati. Next dev.14: gate installazione/build/DB/browser effettivo su porta personalizzata, UX principianti, journal recovery crash, spatial e dipendenze ibride. Tutti i residui precedenti conservati. Non promuovere a beta finché i gate non sono superati.


Dev.14: recupero esplicito offline SQLite, lock, controllo proprietà e verifica DB. 207 test mirati, 11 nuovi. Non transazione distribuita, non protezione garantita da perdita di alimentazione; preservare marker/registro quando incerti. Dev.15: gate installazione reale prioritario, miglioramento diagnostica e collaudo browser su porte personalizzate, poi dipendenze spaziali/ibride e prova principianti. Non rimuovere residui storici. Non promuovere a stabile/beta senza collaudi.
