# Verifica mirata — v2.19.0-dev.19

Base dev.18, 2064 file. Nuovo kernel `organic_tower.py`, DTO tower, integrazione nella ricetta `tower_nest`, esclusioni delle liste in entrambi i percorsi OOP, tipi TypeScript e wizard. Nessuna modifica di schema DB. Default storico `shelves` conservato.

## Risultati
- 22 test conclusi: 14 nuovi e 8 regressioni torre. Ulteriori 6 regressioni XYZ concluse separatamente (13 deselezionate). Totale 28 test conclusi non sovrapposti. Una precedente esecuzione più ampia non è terminata; non conteggiata.
- CadQuery/OpenCascade reali; SQLModel sostituito esclusivamente nei test isolati con shim Pydantic BaseModel. Nessuna verifica della persistenza reale.
- Due esempi, 9 STL e 9 STEP. Tutti gli STEP reimportati validi, singolo solido; differenza relativa volume <1e-5. Nel tubo con due aperture la differenza assoluta è 0,0942604 mm³ su 58609,2244 mm³ (circa 0,000161%). La prima soglia assoluta di 0,0001 mm³ non è stata soddisfatta da questo tubo; adottato e dichiarato controllo relativo 1e-5, non equivalenza geometrica integrale. Gli altri solidi concordano entro 0,0001 mm³. Intersezione massima dei componenti nominali 0 mm³ in entrambi gli esempi.
- TypeScript dei modelli superato; check e build SvelteKit non eseguibili per assenza di svelte-kit e vite. Nessun test browser. Le immagini sono visualizzazioni dei mesh STL reali, non certificazione mesh o prova fisica.

## Revisione
Riutilizzo del motore di profili misti e rivoluzioni. Gli archi di raccordo generano superfici analitiche; i settori sono limitati e non rappresentano spline libere. La verifica di ogni cilindro di passaggio comprende il ripiano e un breve tratto (0,1 mm) nelle camere adiacenti; non garantisce raggiungibilità biologica. Le sonde laterali sono conservative e verificano l'accesso al volume vicino al bordo del nucleo; i fori sono nudi e non comprendono raccordi né tappi. La classe conserva gli ID quando la topologia delle parti rimane stabile. Il wizard contiene i nuovi campi, ma compilazione e comportamento non certificati. Liste escluse dagli override scalari; nessuna regressione integrale. Nessuna prova fisica o anti-fuga. Residui: eliche e rampe continue, forme libere, guarnizioni, supporti e raccordi laterali, SQLModel reale, sicurezza Python, build GUI e test end-to-end.
