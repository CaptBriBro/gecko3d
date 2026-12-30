# Libreria generale delle giunzioni — dev.17

**Aggiornamento:** per dev.17.1 vedere [giunzioni con fermo a vite](RETAINED_RAIL_JOINTS.md). Le limitazioni e gli esempi seguenti descrivono la release storica dev.17.

Libreria indipendente dall'uso finale. `forma.cad.rail_joints` espone le sezioni 2D di guide maschio, femmina e chiave doppia, in coordinate locali (normale uscente, tangente) in mm. Riusa la tolleranza conservativa della dev.16. I giunti generali esistenti (`JointKernel`, `face_couple`) restano disponibili; non sono stati riscritti. Nuovo alias `joint_key` per comando meccanico, generatore assembly e Python, mantenendo `nest_connector` per compatibilità.

## Scelta per singolo attacco

- Maschio integrato + femmina integrata: guide scorrevoli rettangolari o trapezoidali; il piano esplicito X/Y accetta ora anche l'ordine femmina/maschio. Una stessa interfaccia deve avere un verso di montaggio coerente (niente ruoli misti fra le guide della coppia).
- Due femmine + chiave separata: inserimento dal basso (legacy) oppure dall'alto. Lato, posizione, z, larghezza, profondità, profilo, flare, altezza sono parametri per guida. Il gioco è ancora quello del box, non un gioco diverso per ogni guida.
- Per l'accesso dall'alto: solo femmine con `insertion="top"` e coperchio tradizionale pieno `lid_mode="surface"`. Impostare `z + height = height_box + lid`, lasciare materiale sotto la cava. Il coperchio viene intagliato e la cava del corpo è cieca. `grip_height` e `grip_overhang` per guida devono corrispondere nella coppia; la presa superiore integrata arresta la discesa, non impedisce l'estrazione volontaria o accidentale. Non è un sistema snap-fit, né un dispositivo anti-sfilamento.
- Il tunnel di comunicazione può coesistere con guide femmina disassate se i controlli geometrici passano; i maschi integrati sul lato con tunnel restano esclusi, poiché le sequenze di inserimento non sono compatibili. Il rettangolare non trattiene separazione trasversale.
- In modalità frame/recess l'accesso superiore è rifiutato, non viene tagliata la lastra. Le modalità dal basso e gli incastri diretti precedenti rimangono.

## Esempio Python (millimetri)

```python
common = dict(width=100, length=110, height=30, lid=2.5,
              chambers=1, left_enabled=False, right_enabled=False,
              screw_style="boss", screw_count=0, lid_mode="surface")
rail = dict(role="female", insertion="top", z=12.5, height=20,
            width=10, depth=4, flare=2, grip_height=3, grip_overhang=1)
a = dict(common, side_rails=[dict(rail, side="right", offset=y) for y in (-33,33)])
b = dict(common, width=120, side_rails=[dict(rail, side="left", offset=y) for y in (-33,33)])
plan = cad.nest_connector_plan(a,b,axis="x")
# Generatore indipendente del settore applicativo
Key = cad.define_assembly_generator("Chiave", "joint_key", **plan["keys"][0]["settings"])
k = Key(name="K", location=plan["keys"][0]["position"])
# Per asse Y, applicare anche la rotazione restituita dal piano ai pezzi.
# Comando autonomo equivalente:
cad.joint_key(width=10, depth=4, flare=2, height=20, grip_height=3)
```

Il piano non modifica il progetto, verifica accostamento e inserimento in pose campionate; non è rete persistente. Le nuove quote scalari della chiave sono aggiornabili per istanza. Le liste `side_rails` restano proprietà della ricetta. `joint_key` genera solo la chiave autonoma, non crea automaticamente sedi su facce CAD arbitrarie. Per il momento il generatore delle sedi è integrato in `modular_nest`; la generalizzazione a scatole, case ECAD e corpi autonomi resta nel backlog. Il wizard contiene le opzioni, ma non è stato verificato nel browser.

Esempio completo: `examples/quick-joint-demo/generate.py` genera il progetto con due chiavi, tunnel e coperchi; `render.py` crea immagini dagli STL. I risultati geometrici sono in `results.json`.

## Limiti

Nessuna prova di tenuta, resistenza, fatica, stampa, sicurezza anti-fuga o per animali vivi. Da completare cartuccia-porta universale (riutilizzare il generatore `sliding_hatch` esistente), fermo anti-estrazione, innesti superiori con doppia battuta, applicazione generalizzata alle facce, direzioni/rotazioni arbitrarie e rete XYZ persistente. Non attribuire al prototipo sicurezza fisica.

> Aggiornamento dev.17.4: vedere [Quick Lock — completamento](QUICK_LOCK_COMPLETION.md) per ponte imperdibile, baionetta protetta, fermi strutturali senza attrezzi e ricette box. Le limitazioni sopra riportate sono storiche.
