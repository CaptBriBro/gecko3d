# Cartuccia-porta universale — dev.17.2

Generatore autonomo `door_cartridge` della libreria generale delle giunzioni. Il telaio, l'inserto e il perno sono tre solidi indipendenti. Stessa interfaccia nominale per l'inserto passante e quello cieco. L'asse normale al piano di montaggio XY è Z, lo scorrimento è lungo Y, con introduzione da Y negativo verso il centro. Un perno estraibile a mano, in una sede cieca, intercetta la corsa dell'inserto; il perno stesso non è trattenuto contro il sollevamento. Le guide hanno doppio labbro e una battuta fissa all'estremità opposta.

## Parametri (mm)

| Campo | Default | Intervallo / note |
|---|---:|---|
| `opening_width` | 12 | 4–80, luce X |
| `opening_length` | 10 | 4–80, luce Y |
| `overlap` | 4 | 2–15, sovrapposizione inserto per lato |
| `frame_thickness` | 4 | 2–12 |
| `panel_thickness` | 2.5 | 1.5–8 |
| `rail_wall` | 2 | 1.5–6, parete e labbro |
| `clearance` | 0.25 | 0.1–0.8, per lato |
| `pin_diameter` | 3 | 2–6 |
| `pin_embed` | 2.5 | 1–8, almeno 1 mm di fondo residuo |
| `grip_height` | 3 | 1–8, presa inserto e testa perno |
| `mount_diameter` | 3.2 | 0–6, 0 disabilita i quattro fori |
| `variant` | blind | `blind` o `open` |
| `layout` | assembly | `assembly`, `print`, `exploded` |

Le quote non sono indipendentemente combinabili: il backend controlla fondo residuo, larghezza testa perno, interferenze e luce di passaggio. La testa del perno ha diametro `pin_diameter + 3` mm. L'inserto nominale ha ingombro planare `(opening_width+2*overlap) × (opening_length+2*overlap)`. Il telaio comprende una battuta, una flangia asimmetrica per la sede del perno e quattro fori passanti opzionali distribuiti ai lati delle guide. La presa si trova sul margine pieno dell'inserto. Le posizioni dei fori sono calcolate dalla ricetta; non ancora personalizzabili individualmente. Il telaio non è a tenuta stagna.

## Python e classi

```python
cad.door_cartridge(variant='open', opening_width=12, opening_length=10)
Door = cad.define_assembly_generator('PortaUniversale', 'door_cartridge',
    opening_width=12, opening_length=10, variant='blind', clearance=0.25)
a = Door(name='Porta A')
a.update(opening_width=18)
```

Il generatore restituisce tre solidi e usa la stessa timeline CAD e il servizio `MechanicalService` delle altre giunzioni. La ricetta è accettata dal comando strutturato `MechanicalCommand` e dal wizard sperimentale. Regolare la posizione dell'istanza con le normali funzioni CAD/OOP. L'aggiornamento della larghezza conserva gli ID delle tre parti (test dedicato). Per un inserto di ricambio generare la variante desiderata con le medesime quote ed esportare il solo ruolo `cartridge_insert`; non servono due telai sullo stesso host.

## Montaggio e limiti

1. Montare il telaio su una superficie già forata con luce rettangolare corrispondente; usare ferramenta appropriata (non inclusa). Nessun foro automatico sull'host.
2. Togliere il perno, far scorrere l'inserto fino alla battuta; reinserire il perno. Sostituire l'inserto per modificare l'apertura.
3. Validare fisicamente tolleranze, ritenzione, orientamento, resistenza, ventilazione e tenuta. Il perno non è autobloccante e non è idoneo a garantire il blocco se capovolto o orientato lateralmente. Il sistema non costituisce una chiusura anti-fuga certificata. Sostituire gli inserti solo in condizioni controllate, a moduli vuoti finché non validati.

La variante cieca copre la luce nominale, ma rimangono i giochi di montaggio: nessuna prova di tenuta o di sicurezza per animali. Non è una saracinesca azionabile mantenendo sempre chiuso il telaio. Le nove pose per ciascuna inserzione sono controlli campionati, non una prova continua. Il fermo a scatto per le chiavi strutturali, il perno imperdibile, il montaggio associativo su facce arbitrarie e l'integrazione automatica nei box/ECAD sono attività residue. Gli attacchi maschio/femmina e a chiave delle release precedenti non sono sostituiti.

Esempio riproducibile: `examples/door-cartridge-demo/generate.py`. I file STL/STEP e i render sono inclusi; vedere il registro di verifica.

> Aggiornamento dev.17.4: vedere [Quick Lock — completamento](QUICK_LOCK_COMPLETION.md) per ponte imperdibile, baionetta protetta, fermi strutturali senza attrezzi e ricette box. Le limitazioni sopra riportate sono storiche.
