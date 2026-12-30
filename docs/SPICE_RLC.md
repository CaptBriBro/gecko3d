# RLC e SPICE — dev.4.2

Il modello `SpiceRecipe` è indipendente dalla ricetta fisica e non altera `Project.nets`. Dichiarare tutte le istanze, pin esatti, reti distinte, riferimento 0. `value` è in Ω, V, A, F, H, oppure IS (A) per diodo/BJT. Per NPN/PNP `positive_pin` = collettore, `negative_pin` = emettitore, `base_pin` = base; richiede tre reti distinte. `emission` è N per diodi, `beta` è BF per BJT. Parametri ideali espliciti, non modelli commerciali. Non dedurre dai nomi delle parti.

- DC: R, L come corto ideale, C aperto, V/I ideali. Singolarità e malcondizionamento rifiutati.
- AC: sweep lineare `f_start`, `f_stop` in Hz, `steps` 2–512, sorgenti con `ac_magnitude` picco e `ac_phase_deg`; tensioni/correnti restituite come `real`/`imag`. Le componenti DC non influenzano il solver lineare.
- Transitorio: `dt` (secondi) e `steps`, Euler implicito a passo fisso, energia iniziale zero; sorgenti costanti applicate da t=0. Primo campione a dt. Nessun generatore arbitrario, nessun controllo adattivo dell'errore. Ridurre dt per controllare la convergenza.
- Diodi e BJT NPN/PNP: solo esportazione di modelli SPICE espliciti, rifiutati dal solver lineare. Nessuna simulazione non lineare verificata.
- Tutti i deck hanno nomi generati, nessuna direttiva o modello grezzo dell'utente. Il deck AC usa `.ac lin`; transitorio `.tran … uic`, un simulatore esterno può scegliere passi e algoritmi differenti. Limiti: 100 elementi, 200 nodi non di riferimento, 512 campioni e budget AC. Controllo residui e condizionamento non certifica accuratezza fisica.

```python
from forma.domain.models import Project
from forma.domain.spice import SpiceRecipe
from forma.services.spice_simulation import simulate_spice, export_spice
from pathlib import Path
p = Project.model_validate_json(Path('project.json').read_text())
r = SpiceRecipe.model_validate_json(Path('rc-ac-recipe.json').read_text())
report = simulate_spice(p, r)
Path('circuit.cir').write_text(export_spice(p, r))
```
HTTP POST `/api/manufacturing/spice/simulate` o `/api/manufacturing/spice/export` con `{project, recipe}`. API DC legacy invariata. Pannello sorgente Manufacturing: ricetta JSON, grafico tensione (modulo AC, valori con segno DC/transitorio), download report/deck. Build e HTTP non verificati.

## Ngspice opzionale
Comando locale, non endpoint HTTP:
```
PYTHONPATH=backend python -m forma.services.ngspice_adapter project.json rc-ac-recipe.json output-nuovo
```
Richiede ngspice installato sul PATH fidato. Genera internamente il deck, esegue argomenti fissi senza shell, directory temporanea, timeout 30 s, limiti lettura output, salva raw/log/deck in una nuova directory. Non è un sandbox OS e non deve essere esposto a utenti non fidati; prima del rilascio servono isolamento e limiti risorse del processo, parsing/validazione risultato e confronto con simulatore reale. In questo ambiente ngspice assente: percorso mancante testato, nessuna esecuzione reale.

## Esempio verificato
`examples/spice-rlc-demo`: riusa il progetto canonico del partitore; R=1 kΩ, C=1 µF oppure L=1 H, sorgente 10 V DC / 1 V AC. τ=1 ms; 200 punti per quattro analisi, sweep 10–2000 Hz, dt=10 µs. Grafico da report reali con confronto analitico. Nessun nuovo solido CAD.
