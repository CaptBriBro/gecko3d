# Demo sintetica di routing ibrido

Dalla directory `backend` del progetto completo, in ambiente con dipendenze installate:

```sh
PYTHONPATH=. python ../examples/approved-routing-demo/example.py
PYTHONPATH=. python ../examples/approved-routing-demo/render.py
```

Il secondo script richiede matplotlib. Gli input di partenza sono `input-project.json` e `input-recipe.json`. I risultati includono `project.json`, `before.json`, `after.json`, `options.json`, `routing-report.json`, `routing.png`. Se si usa il kit separato, eseguire impostando PYTHONPATH sulla directory backend della medesima release. Il progetto è sintetico e serve solo a verificare il software, non è un circuito da realizzare o alimentare. Il diagramma mostra segmenti XY e tagli nominali, non un percorso reale.

Modalità grafo opt-in: conserva un taglio e due fili preesistenti (uno su stripboard), aggiunge un taglio e cinque fili; approvazione ricalcolata.
