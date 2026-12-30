# Demo editor grafico misto

Profilo a capsula con un foro circolare: 4 entità esterne e una interna. Il JSON è generato con le funzioni TypeScript di click utilizzate dall'editor, non da una sessione browser. `verify.py` risolve i vincoli, estrude 2 mm, esporta STL/STEP e reimporta STEP verificando volume e validità. Risultati in `results.json`.

Riproduzione: da frontend `npm run test:sketch`, poi dalla root `node examples/graphical-sketch-demo/create.cjs` e `PYTHONPATH=backend python examples/graphical-sketch-demo/verify.py` (dipendenze installate).
