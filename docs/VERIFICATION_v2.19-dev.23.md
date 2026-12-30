# Revisione mirata dev.23 — 6 dicembre 2026

Base dev.22. Suite dedicata finale 16/16 (9,22 s); regressione mirata sedi preesistenti 6/6 (3,23 s, 5 deselezionati). Una regressione aggregata estesa è stata interrotta per limite di esecuzione (32 esiti positivi stampati, nessun riepilogo conclusivo); non conteggiata. Inizialmente due fallimenti: flangia del tappo anticipata di 0,02 mm (corretto in geometria), sonda faccia alla quota globale errata (corretto nel test). Suite finale rieseguita. CadQuery/OpenCascade reali; SQLModel non disponibile, sostituito esclusivamente nei test isolati con alias locale a Pydantic BaseModel; shim non incluso. Controllo tsc mirato dei modelli face, parametric, mechanical e client API con esito zero; SvelteKit/Vite e browser non verificati, dipendenze frontend assenti. Nessuna regressione integrale o test fisico.

Cinque solidi, 5 STEP reimportati validi con differenza di volume relativa <1e-5, 5 STL. Compenetrazione massima nell'esempio kit 0 mm³. I modelli dimostrativi sono in posa, non preparati per la stampa. Render dalle mesh STL, guarnizione sollevata in vista esplosa. Test dedicati: API discriminata, classi OOP con ID invariati, salvataggio/validazione JSON, tre raggi di raccordo della gola, fondo residuo, tappo, compatibilità cornice/griglia, rifiuto di sei ricette incompatibili, volume analitico della svasatura sia locale sia associativa su faccia piana superiore. Nessun test su tutte le possibili facce inclinate.

## Residui e scelte
- Gola rettangolare a contorno arrotondato; guarnizione nominale, senza compressione o tenuta simulata. Flangia autonoma, non ancora nelle ricette box/ECAD. Non è un O-ring circolare.
- Tappo con flangia e presa; non autobloccante, non impermeabile.
- Cornice a quattro viti, compatibilità geometrica con la griglia di default; rete reale e serraggio non testati. Non integra automaticamente sportello, provetta o display.
- Svasatura con loft rigato e angolo derivato da diametri/profondità; dadi, inserti e lamature precedenti conservati. Filetti, clip elastiche, molle, raccordi angolati, automazione di fissaggi e montaggio restano residui.
- Dev.23 è un incremento parziale della macrofase, non chiusura completa di tutti i requisiti. Roadmap può passare a v2.20 lasciando un backlog meccanico esplicito; prima della beta servono tutti i gate pertinenti.
