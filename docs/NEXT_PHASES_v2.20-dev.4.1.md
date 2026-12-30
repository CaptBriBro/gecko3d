# Roadmap aggiornata — dopo dev.4.1

| Versione | Obiettivo |
|---|---|
| v2.20-dev.3.3 | Studio spaziale e case rettangolare parametrico, consegna con residui |
| v2.20-dev.4.1 | Distinte, mappe, Gerber e calcolo DC lineare, export SPICE .op — consegnata con residui |
| v2.20-dev.4.2 | Completamento SPICE: adapter ngspice controllato, verifica con simulatore reale, modelli RLC/semiconduttori, AC/transitori e criteri di accettazione; distinguere capacità effettivamente testate |
| v2.21-dev.1 | Tripo3D API Integration (provider, job, download, approvazione crediti) |
| v2.21-dev.2 | Mesh Editor: riparazione, segmentazione, separazione, editing non distruttivo |
| v2.21-dev.3 | Skeleton & Rigging Designer |
| v2.21-dev.4 | Physical Joint Designer |
| v2.21-dev.5 | Organic Shell Designer: svuotamento, spessori, rinforzi, separazione gusci |
| v2.21-dev.6 | Internal Cavity Designer: camere e alloggiamenti componenti |
| v2.21-dev.7 | Fluidic & Channel Designer: tubi separati, canali interni, reti idrauliche |
| v2.21-dev.8 | Organic Enclosure: integrazione mesh/CAD/ECAD, accessi, giunti, zone asciutte/bagnate |
| v2.21-dev.9 | Print & Manufacturing Studio, prove dimensionali e fisiche |
| v2.22 | Unified AI Designer, provider agnostici |
| v2.23 | Interfaccia completa e browser |
| v2.24 | Stabilizzazione, sicurezza, SQLModel reale, migrazioni e regressione integrale |
| v3.0 | Beta solo a gate superati |

Nuove richieste formalizzate in ORGANIC_FUNCTIONAL_CAD_REQUIREMENTS.md. Nessuna implementazione Tripo, rig, shell organica o idraulica in dev.3.3. Priorità prossima dev.4.2, con residui spatial: posizionamento 3D arbitrario, connettori, instradamento completo/ottimizzato, collisioni con CAD preesistente, fissaggi e ritenzione, rigenerazione associativa, varianti persistenti. Conservare tutti i residui dei SAL precedenti e i gate critici, incluse prove fisiche, build, DB, sicurezza e installazione.
