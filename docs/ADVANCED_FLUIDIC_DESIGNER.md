# Fluidic Designer avanzato — v2.21.0-dev.7.1

Lavorazioni locali indipendenti da Tripo. Tutte le coordinate sono nel sistema locale del modello in millimetri, non coordinate mondiali. Il motore storico `forma.services.fluidic` rimane disponibile per reti ramificate e canali sigillati con UV originali.

## Tubo curvo CAD

`forma.services.fluidic_advanced.BendRecipe` contiene `points_mm` (2–24 punti), `inner_diameter_mm`, `wall_mm`, `bend_radius_mm`, `separation_mm`. L'asse è un percorso aperto e non ramificato. Ogni svolta è raccordata da un arco circolare tangente di raggio comune; il motore sottrae la lunghezza di tangenza R*tan(theta/2) dai segmenti. Il raggio è maggiore del raggio esterno. Vengono rifiutati inversioni, punti coincidenti, segmenti senza spazio residuo e percorsi non adiacenti troppo vicini con una verifica conservativa. Le estremità rimangono rettilinee. Lo sweep a sezione circolare è B-rep; il volume del lume è verificato contro area per lunghezza sviluppata, il corpo per differenza delle aree. Sonde CAD verificano le bocche. Non è un solver globale di routing.

```python
from forma.services.fluidic_advanced import BendRecipe, build_bent_tube, export_bent_tube
r = BendRecipe(points_mm=[(0,0,0),(30,0,0),(30,30,0)],
               inner_diameter_mm=4, wall_mm=2, bend_radius_mm=10,
               separation_mm=2)
part, lumen, report = build_bent_tube(r)
with open('bend-kit.zip','wb') as f:
    f.write(export_bent_tube(r))
```

Il pacchetto contiene `part.step`, `part.stl`, `lumen.step`, `lumen.stl`, `report.json`, `README.txt`. Il lume è un volume di controllo, non un pezzo da stampare. Ogni STEP e STL viene reimportato e controllato prima di essere consegnato.

## Riduttore coassiale CAD

`ReducerRecipe` definisce diametri interni `first_diameter_mm`, `second_diameter_mm`, `wall_mm` (radiale), `transition_mm`, `first_collar_mm`, `second_collar_mm`. La transizione conica ha due collari cilindrici; la variazione del raggio deve essere inferiore alla lunghezza di transizione. Sono ammessi diametri uguali (tubo). Asse Z locale, ingresso a Z=0, uscita a Z=lunghezza totale. Lo spessore normale al cono è minore dello spessore radiale: il report ne riporta il valore nominale. Nessuna filettatura, dentatura, sede di tenuta o certificazione del collegamento.

```python
from forma.services.fluidic_advanced import ReducerRecipe, build_reducer, export_reducer
r = ReducerRecipe(first_diameter_mm=8, second_diameter_mm=4,
                  wall_mm=2, transition_mm=12,
                  first_collar_mm=6, second_collar_mm=6)
part, lumen, report = build_reducer(r)
```

## Condotto passante nella mesh organica (sperimentale)

`OpenChannelRecipe` estende `BendRecipe` con `voxel_mm` e `protected_boxes`, al massimo 32 scatole locali `min_mm/max_mm`. Scegliere come genitore **il modello prima del canale sigillato**, anche con vani elettronici chiusi. Non si apre direttamente un canale sigillato preesistente: si ricalcola il condotto da una sorgente precedente. La nuova lavorazione non sovrascrive alcun originale. I due estremi devono essere esterni anche all'inviluppo della mesh e distanti dalla superficie; il percorso entra ed esce una sola volta. È possibile usare curve, ma non rami o cicli. La sorgente deve essere una mesh statica orientata, chiusa, con trasformazione rigida. Coordinate e scala devono essere dichiarate. Diametro interno almeno sei voxel; parete e separazione almeno tre voxel. Limiti raster ereditati: 4 milioni di voxel, 250.000 raggi, 8 milioni di prove; ulteriori budget per campioni e sottrazione, massimo 100.000 facce finali e limite vertici del motore. Ridurre il passo quando possibile per migliorare la risoluzione; aumentarlo in caso di budget, rispettando tutti i margini. Il programma può rifiutare soluzioni geometricamente possibili.

La sottrazione usa capsule lungo la polilinea campionata dell'arco, con correzione conservativa per la sagitta, e ricostruzione marching cubes. Si controllano:

- Un solo intervallo di materiale lungo il centrolinea campionato, due bocche distinte e corrispondenti agli attraversamenti terminali; nessun ulteriore passaggio intenzionale verso l'esterno.
- Connessione del materiale e del vuoto asportato, continuità del condotto verso l'esterno sulla griglia.
- Distanza dalle cavità chiuse preesistenti e dai volumi protetti espliciti, con margine di discretizzazione; nessun collegamento tra quei vuoti e l'esterno.
- Controllo conservativo della parete esterna lontano dal collare locale di ogni bocca; non misura continua dello spessore.
- Topologia finale chiusa per spigoli e volume positivo; scostamento raster iniziale massimo 10% rispetto al volume della sorgente.

Le cavità già aperte verso l'esterno non sono identificabili automaticamente come vani elettronici: dichiarare le scatole protette per rappresentarle. Il report conta i voxel dei vuoti chiusi preservati, non una garanzia di tenuta. Le bocche sono centri approssimati delle zone di apertura; il diametro e il raggio organici sono nominali. Non è una mesh booleana esatta: la ricostruzione cambia anche la superficie esterna, può perdere dettagli e non trasferisce UV o texture sul derivato. L'originale GLB texturizzato rimane nell'archivio. I buffer originali possono rimanere nel derivato ma non sono attivi sulla nuova superficie.

```python
from pathlib import Path
from forma.services.fluidic_advanced import OpenChannelRecipe, open_channel_glb
r = OpenChannelRecipe(points_mm=[(-30,-4,-20),(0,-4,-20),(0,30,-20)],
    inner_diameter_mm=3, wall_mm=2, bend_radius_mm=6,
    separation_mm=2, voxel_mm=.5,
    protected_boxes=[{'min_mm':(-6.5,-8,-12.5),'max_mm':(6.5,8,-4)},
                     {'min_mm':(-3.5,-3.5,-.5),'max_mm':(3.5,3.5,6.5)}])
# Ricetta valida per examples/fluidic-advanced-demo/source.glb, non per ogni modello.
src = Path('examples/fluidic-advanced-demo/source.glb').read_bytes()
result, report = open_channel_glb(src, 20, r)
Path('open-channel.glb').write_bytes(result)
```

## Interfaccia e API

Workbench Organic & Tripo, pannello Fluidic avanzato. Scegliere tubo curvo, riduttore o condotto passante; modificare la ricetta JSON; esportare il kit o visualizzare il condotto e una sezione X/Y/Z; archiviare esplicitamente il derivato. Coordinate iniziali dimostrative da adattare. Le API multipart sono `POST /organic/advanced-fluid-kit` (`project_id`, `kind=bend|reducer`, `options_json`) e `POST /organic/open-channel` (`project_id`, `asset_id`, `options_json`, `save=false|true`, `section_mm` e `section_axis` facoltativi solo in anteprima). Il backend ricalcola prima del salvataggio e conserva il parent_id. Le API precedenti rimangono inalterate. I sorgenti Svelte sono integrati; il collaudo browser è ancora aperto.

## Esempio verificato e limiti

`examples/fluidic-advanced-demo/generate.py` genera il tubo R10, il riduttore 8–4 e un condotto curvo R6 nel modello organico con due vani, quindi reimporta gli STEP/STL/GLB. Eseguire `PYTHONPATH=backend python examples/fluidic-advanced-demo/generate.py` e poi `python examples/fluidic-advanced-demo/render.py`. Il report registra le verifiche numeriche. Non stampare i volumi del lume o le sezioni dimostrative come componenti funzionali. Occorrono prove indipendenti di tenuta, pressione, compatibilità dei materiali, isolamento dall'elettronica e stampabilità. Rimangono da implementare reti curve ramificate, diametri differenti per ramo, pompe, valvole, serbatoi, raccordi con ritenzione e guarnizioni, booleane mesh esatte e trasferimento UV, apertura associativa di canali preesistenti, simulazione idraulica e integrazione CAD/ECAD. Nessun credito Tripo consumato.
