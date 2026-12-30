# Print & Manufacturing Studio — reticoli TPMS (dev.9)

## Griglie superficiali e strutture interne
La griglia CAD piana e la perforazione organica proiettata già presenti (dev.5/5.1) rimangono disponibili: pattern quadrato, rotondo, esagonale, romboidale, triangolare, Voronoi; cornice, nervatura, passo, rotazione, due zone di passo e keepout. La griglia passante apre la parete: non utilizzarla come barriera idraulica. La dev.9 aggiunge una funzione distinta che alleggerisce materiale pieno **senza perforare** le superfici della sorgente, incluse le cavità preesistenti. Non rimuove il materiale del guscio per creare una griglia passante. Non promette tenuta.

## Ricetta TPMS
Tutte le dimensioni in mm locali della mesh, non world. `LatticeOptions`:
- `pattern`: `gyroid` oppure `schwarz_p`, superfici periodiche a foglio, non tralicci CAD esatti. Il campo normalizzato gyroid è `(sin(x)cos(y)+sin(y)cos(z)+sin(z)cos(x))/1.5`; Schwarz P è `(cos(x)+cos(y)+cos(z))/3`, con coordinate angolari `2*pi*posizione/period_mm`. Fase ancorata all'origine locale.
- `period_mm` periodo spaziale, massimo 100, minimo 16 voxel. `voxel_mm` 0.1–5. `skin_mm` margine minimo richiesto dalle superfici, almeno 3 voxel. Il motore usa un margine raster aggiuntivo di 5 voxel e verifica la distanza campionata finale. Questo può rendere la pelle più spessa del valore richiesto.
- `threshold_low`, `threshold_high` da 0.15 a 0.9: soglia normalizzata del campo; rimozione dove `abs(field)>threshold`. Soglia maggiore trattiene più materiale nel medesimo campo, ma non è una densità percentuale né uno spessore di nervatura esatto. Interpolazione lineare lungo `gradient_axis` x/y/z tra gli estremi dell'inviluppo locale. Le frazioni misurate delle fasce possono non essere monotone per forme non uniformi, fasi e keepout.
- `keepouts`: fino a 32 scatole locali `center_mm`, `size_mm` per proteggere materiale vicino a viti, supporti, guarnizioni e zone funzionali. Non aggiunge materiale dentro vuoti esistenti. Non riconosce automaticamente i carichi o la ferramenta.

## Algoritmo e verifiche
Sorgente GLB statico, una mesh attiva, topologia chiusa/orientata, trasformazione rigida. Raster per raggi orientati (4 milioni di voxel, 250 mila raggi, 8 milioni di prove; errore volume raster <=10%). Verifica che il materiale iniziale e quello trattenuto siano connessi a 6 vicini. Si omettono le componenti di rimozione con meno di 8 voxel, si limitano le nuove regioni a 128; nessun contatto neppure diagonale con aria originaria sulla griglia. Marching cubes sul **volume rimosso**, non su tutta la forma, poi orientamento invertito delle nuove superfici interne. Le primitive, i buffer, le UV, i materiali e le trasformazioni originari restano inalterati. Per le superfici interne nuove si usa materiale neutro. Distanza conservativa campionata da tutte le superfici sorgente: distanza minima dei vertici nuovi dai campioni sorgente meno passo e massima lunghezza spigolo nuovo; controllo winding su un punto per regione voxel. Limite 1,5 milioni di campioni (budget di suddivisione) e 100.000 facce complessive. Rifiuto se margini, topologia o bilancio volumetrico non rispettati. Questi controlli sono condizionati alla validità della mesh sorgente, non certificano la geometria continua o la resistenza. I nuovi vuoti sono sigillati; non è un algoritmo per drenaggio o eliminazione di polvere/resina. Non riempire i vuoti con materiale non previsto e non usare processi che lascino materiale intrappolato senza drenaggio verificato.

## GUI e API
Workbench Organic, pannello Reticoli volumetrici TPMS con pelle continua. Selezionare asset, impostare pattern, periodo, risoluzione, pelle, soglie, asse, eventuali zone piene JSON. Calcolare rapporto, visualizzare modello completo o sezione X/Y/Z a quota locale, archiviare un derivato oppure esportare il kit. La sezione è solo anteprima; non viene salvata come reticolo completo. Se il piano coincide con vertici o il taglio supera i limiti, spostare la quota o ridurre la complessità. Pannello sorgente integrato; browser non collaudato. Massa teorica calcolata come volume rimosso × densità del materiale dichiarata, non massa slicer.

`POST /organic/lattice` multipart: `project_id`, `asset_id`, `options_json`, `action=study|preview|save|export`, `section_mm` e `section_axis=x|y|z` facoltativi solo con preview. Preview GLB non persistente, studio JSON, save derivato con parent_id, export ZIP GLB/STL/report/README. Il backend ricalcola ogni azione. STL in millimetri locali, senza trasformazioni della scena; verifica reimportazione, volume e topologia. Nessuna chiamata a Tripo.

```python
from pathlib import Path
from forma.services.mesh_lattice import LatticeOptions, SolidZone, lattice_glb, export_lattice
source = Path('examples/lattice-demo/source.glb').read_bytes()
options = LatticeOptions(pattern='gyroid', period_mm=12, voxel_mm=.75,
                         skin_mm=2.5, threshold_low=.35, threshold_high=.35)
result, report = lattice_glb(source, 20, options)
Path('lattice.glb').write_bytes(result)
Path('lattice-kit.zip').write_bytes(export_lattice(source, 20, options))
```

## Demo verificata
`PYTHONPATH=backend python examples/lattice-demo/generate.py` e `render.py`. Forma sintetica texturizzata delle versioni precedenti, scala 20 mm/unità. Gyroid uniforme: volume iniziale 37.440,87 mm³, rimozione 6.761,36 mm³ (18,06%), 3 regioni vuote a 6 vicini. Schwarz P con soglie .25–.55 lungo Z: rimozione 3.742,05 mm³ (9,99%), 25 regioni. Le ricette differiscono, non confronto a parità di massa/resistenza. Entrambi periodo 12 mm, voxel .75 mm, pelle richiesta 2.5 mm; distanza campionata conservativa rispettivamente 3.91 e 3.94 mm. 4 GLB e 4 STL reimportati, incluse sezioni reali. Rendering CPU delle geometrie effettive. Il test cubico separato dimostra un gradiente misurato crescente e una scatola protetta.

## Residui
Reticoli aperti e drenabili, dimensionamento esatto delle nervature e densità target con inversione numerica, ulteriori TPMS, mappatura conformale delle griglie, trasferimento UV su perforazioni voxel, connessioni e interfacce meccaniche complete, analisi FEA, orientamento e supporti di stampa, esportazione 3MF, stima slicer e collaudo fisico. Nessuna certificazione di stampabilità, tenuta, resistenza, dissipazione o idoneità a uso con acqua/elettronica. Conservare tutti i residui meccanici e fluidici storici. Build Vite/browser, SQLModel reale, ngspice e Tripo MCP live ancora aperti.

## Esempio cassetta traforata
`examples/lattice-demo/crate/generate.py` applica la funzione CAD `perforate` esistente a quattro facce planari selezionate di una cassetta 240 × 200 × 140 mm (misure ispirate alla foto di riferimento). Parete 4 mm, passo 30, nervatura 5, cornice 12 mm; 48 aperture romboidali, 120.000 mm³ rimossi su 662.016 mm³ iniziali (18,13%). Fondo pieno, nessun manico o rinforzo aggiuntivo; non replica commerciale della foto. Due STEP e due STL reimportati. `render.py` crea il confronto da STL. La riduzione è volumetrica, non prova di portata o durata.
