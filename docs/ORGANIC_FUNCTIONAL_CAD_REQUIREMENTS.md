# Specifica di sviluppo — AI Organic & Articulated Designer / Organic Functional CAD

Richieste dell'utente dopo la dev.3.2: integrazione delle API ufficiali Tripo3D (https://studio.tripo3d.ai/); immagini → modello 3D, segmentazione, scheletro, separazione parti e aggiunta di giunti fisici; usare i modelli organici come contenitori complessi, svuotarli, ricavare camere e passaggi interni per componenti elettronici e tubi d'acqua. Questo documento registra i requisiti, non certifica funzionalità implementate. Nessuna chiamata a pagamento o API effettuata in dev.3.3.

## Architettura
- Provider mesh esterno sostituibile, backend con chiave in configurazione privata (mai nel frontend o nel progetto esportato), approvazione esplicita di operazioni a pagamento, limiti, stato job, errori, download locale controllato; verificare endpoint/schema/costi/versione nelle API ufficiali al momento dell'implementazione. Tripo Studio e crediti API non necessariamente equivalenti. Conservare file originali, provenienza, unità e trasformazioni; limiti risorse, validazione file, protezioni SSRF e isolamento asset/utenti.
- Separare mesh organica originale, rappresentazione volumetrica (SDF/voxel o alternativa misurata), solidi CAD B-rep esatti. Non convertire indiscriminatamente triangoli in facce STEP. Ricette/versioni riproducibili, undo/rollback e riferimenti stabili; scelta esplicita di risoluzione e tolleranze; segnalare eventuali alterazioni della superficie.
- Rig virtuale/skinning e scheletro meccanico sono livelli distinti. Consentire selezione manuale, associazione delle parti, rinomina e separazione, assi e pivot, vincoli e limiti di movimento. Costruire giunti reali con libreria CAD riutilizzabile, non assumere che un osso sia un giunto stampabile. Verifiche di compenetrazione e assemblaggio, sedi per servomotori e perni.
- Organic Shell Designer: guscio a spessore uniforme o variabile, rinforzi locali, cavità singole o camere, apertura/separazione con linea planare e, in fase successiva, curva; coperchi, guarnizioni, incastri e viti. Conservare la forma esterna entro tolleranza dichiarata. Verificare mesh chiusa/manifold, orientamento, autointersezioni, risoluzione, spessore minimo, cavità chiuse e accessibilità di stampa/assemblaggio. Rifiutare condizioni non verificabili; nessuna correzione silenziosa.
- Internal Cavity Designer: sottrazione di volumi di ingombro con tolleranze parametriche, camere comunicanti o separate, nervature, supporti, finestre per display e sensori, sedi per singoli componenti, più PCB/breadboard/millefori anche sovrapposti, batteria, pompa, connettori, accesso montaggio/manutenzione. Riutilizzare HybridRecipe, studio cablaggio e generatori meccanici; verificare percorso di inserimento, non soltanto posa finale.
- Fluidic & Channel Designer: tubi separati o canali nel materiale, reti idrauliche indipendenti, diametri interni/esterni, spessori, raccordi, curve, ramificazioni, pendenze, serbatoi, pompe, valvole, ventilazione e scarico. Controllare continuità del lume, raggi, distanze da superficie e altre cavità, pareti residue, intersezione dei volumi e separazione fisica delle zone bagnate e asciutte. Progettare possibilità di drenaggio/manutenzione. Non confondere continuità geometrica con tenuta, portata o resistenza alla pressione; richiedere prove fisiche compatibili con impiego e materiali. Nessuna garanzia anti-fuga per animali o sicurezza elettrica.
- Organic Enclosure: coordinare shell, cavità, fluidi, assemblaggi CAD e ECAD, cablaggi, giunti e parti removibili; controlli nominali e passaggi di montaggio; export STL/3MF mesh e STEP solo per solidi compatibili, preservando la geometria originale e le ricette.

## Criteri di accettazione per incrementi
1. Provider Tripo3D: test mock senza crediti, gestione job e asset, errori, approvazione e sicurezza; integrazione live soltanto con configurazione e autorizzazione esplicite.
2. Mesh/segmentazione: esempio con più parti, taglio manuale riproducibile, repair non distruttivo, unità e roundtrip.
3. Skeleton/rig: esempio con gerarchia e pose, pivot e limiti, roundtrip; no falsa equivalenza fra rig e giunti.
4. Joint designer: giunti separati, tolleranze e interfaccia mesh/CAD, esempi reali esportati e test nominali.
5. Shell: forme sintetiche e mesh importate, misura pareti e deviazione, gestione fallimenti.
6. Cavità: alloggiamenti multipli con controlli accesso/interferenze, sezioni e montaggio.
7. Canali: tubi e canali passanti curvi, rami, test di lume continuo e separazione zone acqua/elettronica; no certificazione idraulica.
8. Integrazione: esempio organico con elettronica e circuito idraulico, accessi e export; prove fisiche prima di uso reale.
9. Print & Manufacturing: orientamento, supporti, materiali, tolleranze e provini, gestione di cavità e canali stampati.

Riferimento roadmap NEXT_PHASES_v2.20-dev.3.3.md. Le implementazioni concrete devono essere verificate in incrementi separati, preservando i residui meccanici/elettronici e gate di sicurezza già aperti.

## Aggiornamento dev.4.2 — MCP
Preferire Tripo Studio MCP ufficiale tramite OAuth, saldo Studio, approvazione monouso, niente retry a pagamento, import locale verificato. REST developer solo alternativa esplicita. Vedere TRIPO_STUDIO_MCP.md; fondazione testata con mock, autenticazione nativa e pipeline asset non implementate.

## Aggiornamento v2.21-dev.1
Archivio GLB, scala esplicita e lineage, CLI MCP e transfer implementati; SDK/live e GUI da validare. Nessuna mesh editata da Tripo, nessun guscio o giunto ancora. Prossima fase decoder ed editor non distruttivo. Vedi TRIPO_ORGANIC_INTEGRATION.md.

## Aggiornamento v2.21-dev.2
Requisito utente: segmentazione sia locale che Tripo MCP, scelta esplicita, texture visibile su originali e segmenti. Conservare UV/PBR, originale, unità e relazioni di derivazione. Tre algoritmi locali geometrici verificati; remoto tramite CLI autorizzata. Taglio planare, cap/repair e semantica locale avanzata restano aperti. Vedere MESH_SEGMENTATION_TEXTURES.md.

## Griglie e alleggerimento parametrico (richiesta dev.5)
Selezionare superfici CAD o regioni mesh; trasformarle in griglia reale con cornice, pattern, passo/densità, spessore nervature e parete, orientamento, zone di esclusione e report volume. Prima implementazione CAD piana a celle intere in dev.5; estendere a superfici curve, Voronoi, pattern variabili e lattice interni. Conservare UV esterne dove possibile. Non forare comparti idraulici impermeabili; verificare separatamente struttura, tenuta e stampabilità.
