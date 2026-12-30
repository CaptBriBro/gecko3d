# Physical Joint Designer — v2.21.0-dev.4

## Scopo
Il nuovo kernel esatto CadQuery/OpenCascade produce kit indipendenti in mm. Il servizio associa una cerniera a una coppia padre/figlio di un rig rigido già verificato. Il pivot è un riferimento geometrico: non è una prova che le parti organiche contengano materiale sufficiente. Nessun taglio, fusione, incollaggio, collisione mesh/CAD o generazione di sedi sulle mesh viene eseguito. L'originale GLB non è modificato. La posa del kit è sempre quella zero, anche se la ricetta contiene angoli differenti; non segue ancora una posa animata.

## Kit locali
- Cerniera: foglia fissa con due snodi esterni, foglia mobile con snodo centrale, perno con testa; fori passanti trasversali nelle foglie. Asse locale Z. Gioco radiale tra perno e foro, gioco assiale tra snodi. Perno non trattenuto all'estremità opposta alla testa: aggiungere una ritenzione adeguata prima dell'uso.
- Guida scorrevole: rail e cursore a coda di rondine, asse locale X, gioco nominale ottenuto con offset della sezione. La verifica limita la corsa al pieno ingaggio; non ci sono arresti fisici alle estremità. Solo API Python, non ancora un giunto prismatico nel rig della GUI.
- Valori di esempio in mm: perno 5, gioco radiale 0,25 (foro nominale 5,5), parete barilotto 2, snodo centrale 10, esterni 6 ciascuno, gioco assiale 0,3, foglia lunga 12 e spessa 3, foro fissaggio 3. Guida: rail 50, cursore 20, corsa di pieno ingaggio ±15, sezione base 12, collo 7, altezza 5, parete 3, gioco 0,25.

## Python
```python
from forma.cad.physical_joints import HingeSpec, hinge, slider, check_motion
parts = hinge(HingeSpec(pin_diameter=5, radial_clearance=.25))
report = check_motion(parts, 'hinge', -90, 90, 15)
rail = slider()
slide_report = check_motion(rail, 'slider', -15, 15, 5)
```

```python
from forma.services.mesh_rigging import suggest_rig
from forma.services.physical_joints import study_hinge, preview_hinge, export_hinge
source = open('geodesic.glb','rb').read()
recipe = suggest_rig(source)['recipe']
req = {'recipe': recipe, 'node': recipe['joints'][1]['node'],
       'dimensions': {'pin_diameter': 5}, 'sample_step': 15}
kit, world, report = study_hinge(source, 30, req) # mm per unità dichiarati
preview = preview_hinge(source, 30, req)
if report['motion']['clear_at_samples']:
    open('hinge-kit.zip','wb').write(export_hinge(source, 30, req))
```

La gerarchia e il checksum sorgente sono verificati tramite `pose_rig`. Il pivot scena viene moltiplicato per la scala dichiarata in archivio; X, Y, Z non vengono scambiati. Asse Z locale parallelo all'asse di rotazione; asse X verso il centro della parte figlia proiettato sul piano normale all'asse, con fallback deterministico se collineare. La foglia fissa si estende verso X negativo. Questo orientamento automatico è una proposta, non un criterio di ancoraggio. Si può modificare pivot/asse nella ricetta precedente. Il report contiene la terna, gli ingombri e i volumi. La scala deve essere confermata dall'utente su una dimensione nota.

## UI e API
Nel pannello Organic, aprire una segmentazione statica, generare o riaprire un rig locale, scegliere una articolazione non radice, impostare le dimensioni, calcolare lo studio. È possibile chiedere un'anteprima GLB con l'originale texturizzato e i tre solidi tessellati aggiunti come nodi distinti, da isolare nella viewport. L'anteprima non archivia un nuovo asset. Il download ZIP richiede uno studio corrente senza collisioni campionate; il backend ripete lo studio al download. Gli asset restano immutati. API form: `project_id`, `asset_id`, `recipe_json` contenente l'intero HingeRequest, endpoint `/organic/hinge-study`, `/organic/hinge-preview`, `/organic/hinge-export`. La ricetta è associata tramite hash, non basta un nome di file. Esportazione singoli STEP/STL locali e STEP composto in coordinate mondo; report e ricetta inclusi. Il client scarta risultati obsoleti; nessuna modifica automatica del progetto CAD. Per importare come riferimento nel CAD usare il singolo STEP o l'assembly a seconda delle coordinate desiderate.

## Verifiche e limiti
Ogni solido deve essere valido, unico, di volume positivo. La verifica interseca ogni coppia in B-rep a pose campionate (max 73); interferenze sopra 1e-5 mm³ bloccano lo ZIP cerniera. L'intervallo include zero. Non è verifica cinematica continua, del gioco minimo in ogni posizione, auto-intersezione della mesh, resistenza, fatica, usura, materiale, stampa o assemblaggio fisico. Il gioco nominale non costituisce una tolleranza garantita. Le facce delle anteprime CAD non hanno la texture organica; gli attributi, le texture e il buffer originale GLB sono conservati. La guida non può ancora essere applicata al rig rotazionale. Giunti sferici, cardanici, motorizzati, ritenzione e adattamento di ancoraggi alle forme organiche sono residui. La prossima fase implementerà il guscio organico, poi camere, sedi, passaggi acqua e integrazione mesh/CAD/ECAD. Tripo MCP resta disponibile attraverso il client precedente, senza chiamate live o crediti in questa fase.

Demo: `PYTHONPATH=backend python examples/physical-joints-demo/generate.py` e `render.py` (Trimesh/Matplotlib per verifica/immagine). Il report registra le verifiche di reimportazione indipendenti. La trasparenza nell'immagine è illustrativa per mostrare il posizionamento interno; non dimostra l'aggancio.
