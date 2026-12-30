# Fluidic & Channel Designer — v2.21-dev.7

## Tre modalità
- Tubo indipendente: solido CAD con lume connesso e bocche aperte.
- Distributore CAD: blocco rettangolare con rete di condotti e porte sulle facce, perpendicolari alla superficie.
- Canale organico: volume interno sigillato, sottratto in materiale pieno. Conserva primitive, buffer, UV e texture del modello GLB sorgente. Può partire da una mesh già lavorata con camere interne. Per l'accesso al lume occorre una successiva apertura o separazione del corpo; non è un contenitore idraulico pronto all'uso.

## Ricetta parametrica
Tutte le coordinate sono locali alla mesh, in mm, non coordinate world. Verificare mm_per_unit. `inner_diameter_mm` (0.5–80), `wall_mm` (0.5–30), `separation_mm` (0.5–100); nodi con ID e coordinate XYZ, archi con ID dei due estremi. 2–24 nodi e 1–23 archi. Il grafo deve essere connesso, ad albero, con grado massimo 4. Le foglie sono porte nominali. Rami rettilinei di lunghezza maggiore di quattro raggi esterni; angoli tra rami incidenti >=60°; rami non incidenti distanti più di due raggi esterni più separazione. Diametro uniforme; no riduttori, raccordi filettati, pompe o serbatoi ancora. Le giunzioni locali sono unione CAD di cilindri e, dove necessario, sfere. I rami collineari vengono uniti prima della costruzione per evitare cuciture STEP ridondanti. Non garantisce un raggio di piega tangente specificato.

```python
from forma.services.fluidic import (FluidRecipe, FluidNode, FluidEdge,
    BlockSpec, build_tube, build_manifold, channel_glb, export_network)
r = FluidRecipe(inner_diameter_mm=4, wall_mm=2, separation_mm=2,
    nodes=[FluidNode(id=id, point_mm=p) for id,p in [
        ('in',(0,20,20)), ('j',(20,20,20)),
        ('out1',(40,20,20)), ('out2',(20,40,20))]],
    edges=[FluidEdge(first='j',second=id) for id in ('in','out1','out2')])
tube, lumen, report = build_tube(r)
block = BlockSpec(min_mm=(0,0,0), max_mm=(40,40,40))
part, lumen, report = build_manifold(r,block)
zip_bytes = export_network(r,block)
```

Il report restituisce ricetta, porte, direzioni verso l'esterno, sezioni nominali, lunghezza delle linee centrali, numero di diramazioni, volume lume e materiale. Non confondere lunghezza complessiva della rete con lunghezza idraulica effettiva di un ramo. Il volume `lumen` rappresenta il fluido, non un pezzo da stampare. Le sonde CAD delle bocche verificano apertura nominale, non la portata. L'esportatore rifiuta STEP non validi o con volume incompatibile e STL non chiusi/orientati o disconnessi dopo reimportazione.

## Canali nella forma organica
`channel_glb(data, mm_per_unit, recipe)` restituisce bytes GLB e rapporto. Usa il medesimo volume lume CAD tessellato e invertito, aggiungendolo come cavità interna al modello chiuso. L'AABB espansa di ciascun ramo deve evitare tutte le superfici della mesh sorgente, comprese cavità precedenti, e il winding del centro del ramo deve indicare materiale pieno. Margine nominale = raggio interno + max(parete, separazione) + tolleranza numerica. È un controllo conservativo condizionato alla validità della mesh, non misura esatta di tutti gli spessori. Può rifiutare soluzioni realizzabili. Nessun algoritmo di routing automatico: l'utente dichiara i nodi.

La ricetta e lo SHA-256 del sorgente sono inseriti negli extras. L'originale resta intatto nell'archivio. I materiali delle superfici interne nuove sono neutri. Sono supportate mesh statiche attive e trasformazioni rigide come nelle lavorazioni precedenti. Una sezione planare è disponibile per anteprima, oppure si possono salvare le metà con il modulo di taglio esistente. Non salva automaticamente una sezione come corpo intero.

## API e GUI
- POST `/organic/fluidic-kit` con project_id, options_json e block_json opzionale: ZIP STEP, STL, report e note. Il kit verifica i file prima della restituzione.
- POST `/organic/channel` con project_id, asset_id, options_json, save, section_mm opzionale e section_axis x/y/z. Preview GLB non persistente, oppure salvataggio derivato nell'archivio. Non invia dati a Tripo.
- Nel workbench Organic, selezionare un asset, aprire Fluidic & Channel Designer, scegliere modalità, modificare JSON, calcolare la sezione o salvare/scaricare il kit. I parametri esempio vanno adattati alla forma. Il pannello è sorgente Svelte non collaudato nel browser.

## Dimostrazione
`PYTHONPATH=backend python examples/fluidic-demo/generate.py` dalla root (dipendenze backend installate). `render.py` crea preview CPU, non screenshot del browser. Esempio: T di diametro interno 4 mm, parete 2 mm, tre bocche e lunghezza centrale totale 60 mm; distributore 40 mm cubico con stesso lume; canale organico Ø2 mm, lungo 12 mm, separato da PCB e sensore della dev.6. I 3 STEP e 6 STL sono reimportati; due metà organiche e GLB completo disponibili. Vedere report.json.

## Residui e sicurezza
La geometria non certifica tenuta, pressione, portata, compatibilità dei materiali con acqua potabile, resistenza, facilità di pulizia o assenza di perdite. Non usare prototipi non collaudati per impianti in pressione o vicino a elettronica alimentata. Tenere separati acqua ed elettronica anche nella prova fisica. Restano: raggi di curvatura tangenti parametrici, diametri differenziati e cicli, raccordi/valvole/serbatoi, apertura delle porte su mesh organiche, guarnizioni, integrazione ECAD automatica, montabilità, simulazione fluidodinamica, prove fisiche. Nessun trasferimento o credito Tripo consumato. Mantiene i residui precedenti (texture derivati voxel, gyroid, Vite/browser, SQLModel, MCP live, ngspice live, regressione integrale).
