# Verifica mirata — dev.17.4
Base: dev.17.3. Modifica: perno a baionetta per cartuccia, autonoma o associativa su faccia piana.

- 29 test passati in 70 s: 7 nuovi (due varianti, tre rifiuti, OOP e faccia montata) + 22 precedenti. CadQuery/OpenCascade reali; SQLModel assente, shim esterno Pydantic per test isolati. Non certifica la regressione integrale. Dopo il test è stata precisata esclusivamente la stringa informativa sulle pose campionate; nessuna modifica alle geometrie.
- 9 STL e 9 STEP; tutti gli STEP reimportati validi e volume concordante entro 0,0001 mm³; intersezione nominale massima 0 mm³. Esempi su box e piastra. Render ricavati dagli STL, non prova fisica.
- TypeScript mirato modelli e client API superato; build/check SvelteKit non verificati (`svelte-kit: not found`). Nessuna verifica browser o HTTP/DB end-to-end.

## Revisione
Default `free` mantiene la ricetta storica. `pin_motion` condiviso fra generatore e montaggio; rifiuto di sede troppo sottile, traversino insufficiente, ingombro eccessivo. Ritenzione positiva verificata mediante traslazione del perno bloccato; rotazione e sfilamento campionati. Il montaggio riusa la geometria autonoma, senza duplicare profili. I limiti dei riferimenti planari e della ricetta OOP host non cambiano. La revisione è mirata, non audit completo.

## Residui e decisione
Baionetta senza detent, non imperdibile, non blocca la rotazione accidentale; testa circolare non marcata. La camera in sottosquadro può essere difficile da stampare. Non garantiti resistenza, tenuta, anti-fuga, montaggio capovolto. Il fermo delle chiavi strutturali senza attrezzi e il montaggio nelle ricette OOP dei box/ECAD sono rinviati, non completati. Nessun uso con animali senza prove fisiche. Prossimo incremento dev.18; i residui restano pianificati dev.22/23 e v2.20. Gate critici build, SQLModel, sicurezza, E2E e prestazioni invariati.
