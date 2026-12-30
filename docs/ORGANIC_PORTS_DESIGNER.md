# Organic Ports Designer — v2.21-dev.8.5 (primo incremento)

## Scopo
Il modulo aggiunge due porte aperte sul fondo di un contenitore organico con cartuccia, appoggi e guarnizione perimetrale della dev.8.4. Un condotto CAD a U con due curve tangenti viene tessellato all'interno del materiale, poi un taglio planare inferiore apre le due estremità. Le zone esterne non interessate conservano gli attributi UV/materiali originali. Il fondo lavorato e le pareti del condotto sono neutri. L'originale non cambia. Non si apre associativamente il vecchio canale sigillato: si ricalcola dalla sorgente piena con una ricetta nuova. Non include la cerniera o altre chiusure in combinazione automatica.

## Ricetta
`PortRequest` contiene `seal` (SealRequest con `hydraulic=null`) e `ports` (PortSpec). Tutti i parametri delle porte sono nelle coordinate locali della mesh in millimetri, non nella scena GLB o nel frame ruotato della cartuccia. Le porte sono orientate lungo -Z, simmetriche lungo X attorno a `center_xy_mm`.

| Campo | Valore dimostrativo | Significato |
|---|---:|---|
| spacing_mm | 36 | Interasse fra le porte |
| center_xy_mm | [0,0] | Centro delle due porte |
| bottom_z_mm | -130 | Quota del nuovo fondo piano |
| crown_z_mm | -100 | Quota della linea centrale orizzontale |
| tail_mm | 8 | Estensione temporanea sotto il piano di taglio (rimossa) |
| diameter_mm | 4 | Diametro nominale del condotto |
| bend_radius_mm | 6 | Raggio asse curve tangenti |
| land_mm | 2 | Margine conservativo di materiale |
| spigot_length_mm | 4 | Lunghezza innesto positivo +Z |
| radial_clearance_mm | 0,25 | Gioco radiale nominale dell'innesto |
| bore_mm | 2 | Diametro minimo nominale del raccordo |
| flange_diameter_mm | 16 | Diametro flangia |
| flange_thickness_mm | 4 | Spessore flangia |
| nozzle_length_mm | 8 | Lunghezza tratto cilindrico esterno |
| nozzle_diameter_mm | 6 | Diametro esterno tratto cilindrico |
| gland_width_mm | 2 | Larghezza gola anulare sulla faccia flangia |
| gland_depth_mm | 1,2 | Profondità gola |
| gasket_height_mm | 1,5 | Altezza libera nominale della sezione |
| gasket_width_mm | 1,4 | Larghezza libera nominale della sezione |

Il raccordo è un B-rep separato, non saldato alla mesh. Il lume è rettilineo, lo spigotto cilindrico ha gioco e non garantisce ritenzione. La gola anulare è sulla flangia, non sul guscio. Il proxy compresso assume volume costante e sezione rettangolare; il rapporto calcola compressione e riempimento nominali (non consigli universali di progetto per elastomeri). Il raccordo non contiene filetti, barbigli, viti o meccanismi di serraggio; il tubo esterno non è trattenuto.

## Controlli
- Ricalcola cartuccia, riferimenti ECAD/CAD, appoggi, cavità e gola con il motore precedente. Non accetta vecchio canale sigillato nella ricetta.
- Il taglio deve essere sotto il limite inferiore del vano e lontano dalla gola. Viene eseguito solo sul corpo inferiore. Il vecchio coperchio resta invariato.
- Calcola un percorso CAD a U con due raccordi circolari tangenti e volume analitico del lume. Verifica gli AABB espansi dei segmenti campionati (sagitta inclusa) contro tutte le superfici della sorgente, comprese cavità/gola, e winding. È un controllo conservativo condizionato alla validità della mesh, non un certificato globale.
- La tessellazione deve essere chiusa, orientata, positiva e compatibile con il volume CAD. Controlla limiti di facce/vertici, bilancio del volume e topologia dopo aggiunta del vuoto e taglio. Il taglio deve avere esattamente tre contorni (perimetro + due aperture), una sola superficie connessa e conservare almeno il 65% del volume del corpo precedente. Non consente al taglio di rimuovere più del 35% di materiale (canale incluso).
- Verifica l'impronta anulare delle flange sulla superficie reale di taglio, le luci nominali degli innesti e sonde discrete lungo gli innesti e il percorso. Non è un'analisi continua di collisione o una misura del diametro esatto della mesh.
- Rileva le dimensioni incompatibili, raggio insufficiente, flange sovrapposte, spessore residuo insufficiente del raccordo e compressione/riempimento fuori limiti geometrici del generatore.
- L'esportatore ricalcola su sorgente, scala e ricetta vincolate a SHA-256 e richiede conferma esplicita. Reimporta STEP e STL e verifica validità, chiusura e volume.

## API e GUI
`POST /organic/ports` multipart con `project_id`, `asset_id`, `recipe_json`, `action=study|preview|export`, `snapshot`, `confirmed`. Verifica ID progetto nei riferimenti elettronici. Studio JSON; anteprima GLB con riferimenti non stampabili; export ZIP. Nessuna modifica dell'archivio asset. Nel workbench Organic, selezionare la sorgente piena, importare ricetta SealRequest (l'interfaccia rimuove il vecchio canale esplicitamente come descritto nel pannello), modificare quote e controllare il volume asportato. Approvare il taglio prima dell'esportazione. Il pannello è nei sorgenti Svelte, non verificato nel browser.

```python
from pathlib import Path
from forma.services.organic_seal import SealRequest
from forma.services.organic_ports import PortRequest, PortSpec, study_ports, export_ports
p = Path('examples/organic-seal-demo')
s = SealRequest.model_validate_json((p/'seal/recipe.json').read_text())
s.hydraulic = None
r = PortRequest(seal=s, ports=PortSpec())
data = (p/'original.glb').read_bytes()
q = study_ports(data, 110, r)
# Dopo revisione esplicita del report:
Path('ports-kit.zip').write_bytes(export_ports(data, 110, r, q['snapshot'], confirmed=True))
```

## Esempio verificato
`PYTHONPATH=backend python examples/organic-ports-demo/generate.py` e poi `python examples/organic-ports-demo/render.py`. Esempio: 2 bocche a X ±18 mm, Y=0, Z=-130 mm; lunghezza utile CAD 90,8496 mm; lume CAD nominale 1141,6492 mm³; due raccordi con lume 2 mm, compressione 20% e riempimento 87,5%. Il fondo rimuove, insieme al canale, 271709,7002 mm³ dal corpo (circa 10,43%). La forma esterna è intenzionalmente grande, il taglio non è ottimizzato. La cartuccia e la gola perimetrale rimangono nel kit. Il kit contiene due GLB/STL del guscio, due raccordi STEP/STL, cartuccia, riferimenti CAD delle guarnizioni, ricetta, report e overlay GLB. Le guarnizioni proxy e l'overlay non sono pezzi funzionali da stampare. La sezione GLB aggiuntiva della demo è solo visualizzazione.

## Limiti e prossimi passi
Non verificati: pressione, portata, tenuta, serraggio, isolamento elettrico effettivo, compatibilità del materiale con i fluidi, resistenza, montabilità e ritenzione. Non utilizzare in impianti in pressione o con elettronica alimentata senza collaudi indipendenti. Il fondo viene tagliato permanentemente solo nel derivato, e può rimuovere caratteristiche esterne. Non si garantisce conservazione globale della forma. Rimangono: fissaggi dei raccordi, O-ring commerciali, porte orientabili, apertura associativa di canali preesistenti, chiusure combinate con cerniera e guarnizione, supporti fissati in gusci cavi, sportelli di accesso, reticoli e gyroid. Nessun provider remoto chiamato. Nessun credito Tripo. I controlli SQLModel reale, ngspice live, Vite e browser restano aperti.
