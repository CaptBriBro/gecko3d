# Prossime fasi — dopo dev.23

Numerazione indicativa, subordinata alle verifiche. La libreria delle giunzioni è generale; formicai sono un caso d'uso.

| Fase | Risultato atteso | Criteri di accettazione |
|---|---|---|
| dev.17.2 (parziale, consegnata) | Telaio autonomo, inserti aperto/cieco intercambiabili, perno manuale anti-traslazione | 12 nuovi test, 40 regressioni, 6 STEP verificati; nessun test fisico |
| dev.17.3 (parziale, consegnata) | Montaggio associativo su facce piane autonome e box, scasso e piloti | 10 test finali, 9 STEP verificati; nessuna prova fisica |
| dev.17.4 (revisione di completamento) | Baionetta protetta, ponte imperdibile, fermi strutturali a baionetta, cartucce nelle ricette box/formicai | Verifiche geometriche campionate e rigenerazione OOP; prove fisiche, molla/detent e ECAD automatico non certificati |
| dev.18 (consegnata, geometria) | Attacchi passanti Z e raccordi a doppio innesto, torre sopra/sotto box | 27 test finali e 11 regressioni mirate; 14 STEP verificati. Residui: supporto e chiusure circolari, raccordi laterali/angolati, rete persistente, verifiche fisiche |
| dev.19 (consegnata, geometria) | Camere raccordate anulari e a settore, altezze indipendenti, passaggi ruotati e fori laterali | 28 test mirati, 9 STEP; residui: forme libere, eliche/rampe continue e raccordi laterali |
| dev.20 (consegnata, geometria) | Arena a sette parti, guide, cornice, sportello e attacchi | 19 test dedicati; connessione laterale strutturale e verticale passante con un formicaio; residui: fermo sportello, sostegni, porte laterali e prove fisiche |
| dev.21 (consegnata, parziale) | Griglia, portaprovetta, cornice display, ventilazione arena | 21 test dedicati e 19 regressioni; 10 STEP. Residui: fermo rete/provetta, dosaggio, tenuta, passaggi cavi, montaggio associativo e sensori reali |
| dev.22 (consegnata, parziale) | Rete persistente XYZ a traslazione, guide/chiavi/raccordi, liste per istanza | Riallineamento, rollback, ID e verifica geometrica mirata. Residui: rotazioni arbitrarie, rete chiusa, accessori, sequenze complete di montaggio |
| dev.23 (parziale, consegnata) | Flangia/guarnizione, tappo, cornice e svasatura | 16 test dedicati + 6 regressioni; residui meccanici sotto |
| v2.20 | Advanced Electronics & PCB | DRC, netlist, routing, PCB, export produzione, SPICE |
| v2.21 | Print & Manufacturing Studio | Materiali, orientamento, tolleranze, sezionamento, montaggio e provini |
| v2.22 | Unified AI Designer | Operazioni strutturate, approvazione, provider e isolamento script |
| v2.23 | GUI completa | Editor CAD/ECAD e manipolazione verificati in browser |
| v2.24 | Stabilizzazione e qualità | Regressione integrale, API HTTP, persistenza reale, sicurezza, backup e prestazioni |
| v3.0 | Beta installabile | Solo dopo gate di accettazione, nessun difetto bloccante, test end-to-end |

Gate paralleli critici: installazione riproducibile, build SvelteKit, SQLModel reale, migrazioni DB, sicurezza console Python, autenticazione e isolamento utenti, backup, performance e prove fisiche/anti-fuga. Non esporre pubblicamente il prototipo non protetto; non utilizzare con animali senza validazione fisica.

**Decisione di roadmap:** prossimo incremento proposto v2.20 Advanced Electronics & PCB. Prima incrementare controlli netlist, schema e DRC, poi routing, produzione PCB e SPICE. Il completamento meccanico resta nel backlog: integrazione automatica guarnizioni e fissaggi nei box/ECAD, fermi sportello/provetta, reti protettive, raccordi angolati, clip/molle, prove fisiche. Non dichiarare la v2.19 completamente verificata. Se richiesto, completare i residui meccanici prima di avanzare.
