# Giunzioni universali con fermo a vite — v2.19.0-dev.17.1

Estende `GENERAL_RAIL_JOINTS.md` (documentazione storica dev.17). Profili rettangolari e a coda di rondine condivisi; maschio/femmina integrati oppure due femmine e chiave separata. Il profilo rettangolare senza fissaggio serve soprattutto al centraggio. Le sedi sono ora disponibili anche in `box_closure` per `style='recess_adjustable'` e `style='panel_frame'`, oltre a `modular_nest`. Altri stili di chiusura rifiutano esplicitamente le guide, senza ignorarle. Le quote sono locali in mm.

## Chiave dall'alto con pannello e cornice

- Impostare `insertion='top'`, `role='female'` su entrambe le sedi. Se incassato, la profondità dello scasso deve coincidere con lo spessore del coperchio; `z + height = height_box`. Con coperchio pieno tradizionale, `z + height = height_box + lid`.
- Il supporto e la cava cieca sono lavorati nel corpo, l'accesso nella cornice o nel coperchio. La lastra intermedia resta intatta. Il backend rifiuta guide che invadono la sede della lastra e i fissaggi riservati.
- `retainer_diameter=0` disabilita il fermo (default compatibile con le ricette precedenti). Un valore positivo genera quattro fori passanti nella testa della chiave, due fori corrispondenti nel coperchio e due piloti nel corpo **per ciascun box**. `retainer_pilot` e `retainer_depth` regolano il foro pilota. Il software non genera le viti né filettature: la ritenzione richiede ferramenta reale. Il dimensionamento deve lasciare margine attorno ai fori e non è una prova meccanica.
- Una presa più larga è necessaria quando si abilita il fermo. Esempio verificato: collo 10, profondità 7 per lato, flare 2, altezza 20, presa 3, sporgenza 5, gioco 0,25, foro passante 2,4, pilota 1,8, profondità pilota 3. Diametro e lunghezza della vite reale devono essere scelti in funzione del materiale e del foro; misurare e provare su un campione.

## Ricette Python

```python
rail = dict(role='female', insertion='top', width=10, depth=7,
            flare=2, height=20, z=10, grip_height=3,
            grip_overhang=5, retainer_diameter=2.4,
            retainer_pilot=1.8, retainer_depth=3)
common = dict(width=100, length=110, height=30, wall=3,
              lid=2.5, panel_inset=14, frame_width=17,
              chambers=1, left_enabled=False, right_enabled=False,
              screw_style='boss', screw_count=0, lid_mode='frame')
a = dict(common, side_rails=[dict(rail, side='right', offset=0)])
b = dict(common, width=120, side_rails=[dict(rail, side='left', offset=0)])
plan = cad.nest_connector_plan(a,b,axis='x')
Key = cad.define_assembly_generator('Key','joint_key',**plan['keys'][0]['settings'])
k = Key(name='K',location=plan['keys'][0]['position'])
# Per asse Y applicare anche la rotazione restituita dal piano.
Box = cad.define_assembly_generator('Box','box_closure',
    style='panel_frame', width=100,length=110,height=30,wall=3,
    panel_inset=14,frame_width=17,layout='assembly',
    side_rails=[dict(rail,side='right',offset=0)])
box = Box(name='Scatola A')
box.update(width=110)
```

Il piano `nest_connector_plan` continua a operare sui formicai. Le scatole generiche supportano le sedi mediante la stessa funzione condivisa, ma richiedono posa esplicita e controllo di compatibilità; non sono automaticamente unite da quel piano. Le liste `side_rails` sono nella ricetta OOP, non modificabili come quote scalari per istanza. Il wizard contiene l'editor riutilizzato (non verificato nel browser). Le giunzioni integrate maschio/femmina restano supportate; la chiave è facoltativa.

## Esempio e limiti
`examples/retained-joint-demo/` contiene progetto JSON, script, risultati, STL e STEP e immagini di geometrie effettive. Nessun test di resistenza, tenuta, anti-fuga, forza di estrazione, usura o montaggio reale. Le posizioni di inserimento sono campionate; viti non modellate. Il nuovo blocco non è un fermo elastico senza attrezzi. Restano cartucce-porta/tappi universali, applicazione automatica su qualsiasi faccia CAD, case ECAD, reti persistenti XYZ, maschi integrati con tunnel sul medesimo lato e tutti i gate di rilascio.

> Aggiornamento dev.17.4: vedere [Quick Lock — completamento](QUICK_LOCK_COMPLETION.md) per ponte imperdibile, baionetta protetta, fermi strutturali senza attrezzi e ricette box. Le limitazioni sopra riportate sono storiche.
