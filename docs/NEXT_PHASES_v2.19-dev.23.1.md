# Roadmap dopo dev.23.1

La fase principale v2.19 è conclusa come traguardo di sviluppo, non certificata per il rilascio. Prossimo incremento diretto: **v2.20 — Advanced Electronics & PCB**, senza ulteriori sotto-versioni meccaniche obbligatorie. I residui rimangono nel backlog e verranno ripresi in particolare nella v2.21.

| Fase | Obiettivo | Criteri di accettazione |
|---|---|---|
| v2.20.1 | Schema e netlist: audit del codice esistente, integrità riferimenti, ERC, pin e alimentazioni, connettori e libreria | Test circuiti validi/non validi, netlist coerente, errori comprensibili, nessuna perdita nei JSON |
| v2.20.2 | Footprint, piazzamento e PCB multistrato, regole DRC | Distanze rame/pad/via/bordo, tracce, conflitti, unità e layers validati |
| v2.20.3 | Routing e scambio CAD/ECAD | Routing verificato contro ostacoli e vincoli, rollback e connettori fisici coerenti |
| v2.20.4 | Produzione PCB e simulazione SPICE | Esportazioni di produzione reimportabili ove possibile, netlist SPICE e circuiti di riferimento; distinzione simulatore reale da preview |
| v2.21 | Print & Manufacturing Studio | Materiali, tolleranze, orientamento, provini, residui fissaggi meccanici e prove di assemblaggio |
| v2.22 | Unified AI Designer | Operazioni strutturate, provider agnostici, validazione e approvazioni |
| v2.23 | Interfaccia CAD/ECAD | Build e test browser, editor, manipolazione grafica e UX |
| v2.24 | Stabilizzazione e sicurezza | SQLModel reale, migrazioni, backup, regressione completa, isolamento Python, autenticazione, prestazioni |
| v3.0 | Prima beta installabile | Tutti i gate critici superati, nessun bug bloccante; nessuna scadenza garantita |

Numerazione delle sottofasi v2.20 indicativa. In parallelo: dipendenze riproducibili, sicurezza, persistenza, E2E e verifiche fisiche. Conservare tutti i residui meccanici indicati nei SAL precedenti, tra cui clip/molle, ritenzione sportello/provetta, raccordi angolati, tenuta, rotazioni arbitrarie e reti multi-vincolo, camere 3D libere/spirali, automatizzazione di sedi dadi e inserti. Non dichiarare completate funzionalità non testate.
