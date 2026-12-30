# Advanced Surface Grid — v2.21-dev.5.1

## CAD B-rep: griglia su faccia piana

In CAD → seleziona faccia → Lavorazioni su faccia → Griglia strutturale parametrica. Sei pattern: `hex`, `square`, `round`, `diamond` (lattice quadrato ruotato di 45°), `triangle` (triangoli equilateri), `voronoi` (semi jitter deterministici, inset). Parametri in mm: `pitch` passo nominale, `web` nervatura, `border` cornice minima, `depth` spessore passante già presente, `angle` orientamento in gradi, `pitch_right` passo seconda zona (0 disabilita), `protect_radius` raggio zona piena (0 disabilita), `protect_x`, `protect_y` coordinate U/V rispetto al centro del bounding box della faccia, `seed` seme Voronoi. Zone sinistra e destra separate da nervatura piena, non gradiente continuo. Celle parziali omesse; vengono rispettati contorni, aperture esistenti, zona protetta e spessore dichiarato. Le aperture circolari CAD sono cerchi esatti. Verifica area e volume mediante booleane B-rep; nessuna verifica strutturale. Ricetta associativa conservata; modifica/rimozione come dev.5.

```python
cad.face_grid(body, point=(0,0,3), normal=(0,0,1), x_dir=(1,0,0),
              pattern='voronoi', pitch=10, pitch_right=7, web=1.6,
              border=3, depth=3, protect_radius=4, protect_x=12, seed=17)
```

## Mesh organica curva: griglia proiettata (sperimentale)

1. Importa GLB statico autosufficiente con una sola mesh attiva, verifica scala mm/unità. Usa un guscio chiuso con spazio vuoto dietro la parete da perforare, ad esempio un derivato di Organic Shell Designer.
2. In Organic & Tripo seleziona il guscio e premi Visualizza modello. Apri Griglia proiettata su guscio organico, mostra il modello e premi Seleziona superficie; clicca un punto per ottenere posizione locale e normale di triangolo. Puoi correggere manualmente posizione, normale e asse X. Non è selezione libera di una patch geodetica; la regione è rettangolare proiettata nel piano locale. La GUI WebGL è nei sorgenti, non collaudata nel browser.
3. Imposta `width_mm`, `height_mm`, `center_mm`, `normal`, `x_dir`, `front_mm` (limite verso l’esterno), `depth_mm` (massima estensione dietro il centro), `voxel_mm`, `pitch_mm`, `pitch_right_mm` (null = uniforme), `web_mm`, `border_mm`, `pattern`, `angle_deg`, `seed`. Per zone piene `keepouts` contiene cerchi nel piano proiettato con `center_mm` (U,V) e `radius_mm`; API/Python massimo 32, GUI un cerchio. Per il rilievo voxel: web/border >= 3 voxel, apertura nominale >= 4 voxel. Questi sono minimi di campionamento, non certificazione delle quote.
4. Calcola anteprima; salva esplicitamente come derivato. L'originale resta integro. Il derivato conserva i parametri e SHA nell'extras `forma_mesh_grid`; per cambiare ricetta ripetere sul genitore, non accumulare voxelizzazioni. Il report separa errore volumetrico iniziale, volume rimosso nella rappresentazione voxel e volume della mesh ricostruita. La GUI mostra report dopo salvataggio. API `/organic/grid` POST form project_id, asset_id, options_json, save (default false). Preview GLB, save asset + report. Non invia nulla a Tripo.

```python
from forma.services.mesh_grid import MeshGridOptions, KeepOut, grid_glb
opts = MeshGridOptions(center_mm=(0,0,0), normal=(0,1,0), x_dir=(1,0,0),
    width_mm=30, height_mm=40, front_mm=40, depth_mm=20,
    voxel_mm=.6, pitch_mm=7, web_mm=2, border_mm=2, pattern='triangle')
result, report = grid_glb(source_glb_bytes, 20, opts)
```

### Algoritmo e limiti

Proietta i triangoli orientati sul piano della regione, calcola intersezioni per colonne, richiede alternanza orientata delle intersezioni. Rasterizza occupazione del materiale; per ogni cella richiede che tutti i campioni appartengano alla prima parete compatibile, con almeno 3 voxel di materiale, 3 voxel di vuoto dietro, distanza conservativa dalle colonne non ammissibili. Rimuove soltanto il primo intervallo materiale della colonna: non modifica intenzionalmente la parete successiva. Le altre superfici sono comunque riapprossimate globalmente durante la ricostruzione voxel. Rifiuta volume voxel iniziale con scostamento oltre 10%, materiale disconnesso, risultato non chiuso/orientato o più corpi di superficie. Marching cubes genera la nuova triangolazione; l'output è un singolo corpo, non una certificazione di assenza di autointersezioni. Limiti: 4 milioni voxel, 250000 raggi, 8 milioni candidati intersezione, 1200 celle candidate avanzate, 180 aperture, 100000 facce di input/output. Modelli statici, nessuna skin/animazione/Draco, trasformazioni rigide. La ricostruzione può alterare piccoli dettagli, approssimare o perdere caratteristiche sotto risoluzione; ridurre il voxel nei limiti o usare CAD esatto per accoppiamenti critici. Non supporta densità continua, gyroid, tracciamento geodetico, selezione di una patch arbitraria o calcolo strutturale.

**Texture**: originale GLB e UV immutati, visualizzabili nella GUI esistente. Il derivato voxel ha una nuova geometria con materiale neutro, senza UV attive. I buffer del genitore rimangono nel GLB derivato ma non applicati alla mesh ricostruita. Il trasferimento UV o la ricostruzione esatta delle sole aperture sono residui. Nessuna garanzia di tenuta, resistenza o stampabilità.

## Demo

`examples/advanced-grid-demo/generate.py` genera tre pannelli STEP/STL e quattro gusci GLB/STL. `render.py` crea anteprime CPU dalle geometrie effettive (non screenshot della GUI). `report.json` contiene tutte le ricette e risultati. Gli STL sono in millimetri; sorgente organica 20 mm/unità, esempio ellissoidale 1 mm/unità. Avviare dalla root con `PYTHONPATH=backend python examples/advanced-grid-demo/generate.py`, poi `render.py` (matplotlib/Pillow per il rendering). Il kit include anche i GLB sorgenti.
