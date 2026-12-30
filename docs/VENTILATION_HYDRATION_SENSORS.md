# dev.21 — Ventilation, Hydration & Sensors

Millimetri. Tre generatori indipendenti, basati sulla timeline CAD comune, disponibili dal comando meccanico, da Python e dalla definizione di classi OOP. Il wizard contiene i campi numerici (GUI non verificata nel browser). Non richiedono un formicaio specifico. Il montaggio sull'ospite rimane esplicito, salvo le feritoie dell'arena.

## Griglia `vent_grille`
- `width`, `length`, `thickness`, `rim`: ingombro, spessore e bordo.
- `slot_count`, `slot_width`: numero e larghezza delle feritoie rettangolari; lunghezza utile = length − 2 rim; passo uniforme, con nervatura minima 0,8 mm.
- `mesh_depth` (0 disattiva lo scasso), `mesh_overlap`: battuta superiore rettangolare per la rete. Dimensione nominale rete: (width − 2 rim + 2 mesh_overlap) × (length − 2 rim + 2 mesh_overlap). La rete non viene generata, né il suo fermo.
- `mount_diameter`: quattro fori angolari passanti, 0 disattiva. Materiale residuo minimo 0,8 mm nei controlli dimensionali; non è garanzia di resistenza.
- Default: 50 × 30 × 4, 8 feritoie 2 × 12, area geometrica 192 mm², scasso 1 mm, rete nominale 35 × 15 mm. Area effettiva dopo la rete e portata non calcolate.

## Portaprovetta `test_tube_holder`
- `tube_diameter` (diametro esterno misurato), `clearance` (radiale), `wall`, `height`, `base_thickness`, `flange_margin`, `outlet_diameter` (0 chiude l'uscita), `mount_diameter` (0 disattiva i quattro fori).
- Sede = tube_diameter + 2 clearance. Il collare è solidale alla flangia e la provetta si appoggia sulla battuta inferiore.
- Default: provetta Ø16, sede Ø16,5, uscita Ø8, altezza 24, flangia 39,5 × 39,5, fondo 4.
- Non è un serbatoio stagno o dosatore: provetta, materiale assorbente, ritenzione, eventuali guarnizioni e controllo delle perdite sono a carico del montaggio. Il serbatoio removibile della dev.15 resta disponibile; non è stato modificato.

## Cornice `sensor_bezel`
- `device_width`, `device_length`: ingombro rettangolare nominale del dispositivo, non della sola area visibile.
- `window_width`, `window_length`: luce visibile; `thickness`, `seat_depth`, `clearance`, `rim`, `mount_diameter`.
- Scasso dal retro (Z=0); finestra passante; appoggio frontale residuo. Default: dispositivo 45 × 26, sede 45,5 × 26,5, finestra 36 × 18, spessore cornice 6, scasso 3.
- Non include il dispositivo, la ritenzione posteriore, i connettori o il routing cavo. Il foro ospite e i piloti devono essere realizzati separatamente. Non implica misura o regolazione di temperatura/umidità.

## Ventilazione integrata `modular_outworld`
`vent_count` (0 default compatibile), `vent_width`, `vent_length`, `vent_pitch`, `vent_x`, `vent_y` definiscono una serie di feritoie nel solo sportello. Interasse minimo = larghezza + 0,8 mm per più fori. Controlli su luce utile, presa e attacchi superiori. Non include rete o ritenzione della rete sullo sportello.

```python
G = cad.define_assembly_generator('Griglia', 'vent_grille', slot_count=8)
g = G(name='Ventilazione')
g.update(slot_count=6)
cad.test_tube_holder(tube_diameter=16, outlet_diameter=8)
cad.sensor_bezel(device_width=45, device_length=26, window_width=36, window_length=18)
cad.modular_outworld(vent_count=8, vent_width=1, vent_length=15, vent_pitch=3)
```

Le tre parti autonome sono orientate sul piano XY, la sede provetta in +Z. Evitare di montarle tutte all'origine nello stesso progetto: posizionare separatamente. Esempi con pose distinte in `examples/accessories-demo`.

Non utilizzare con animali vivi prima di verifiche fisiche di tenuta, ritenzione, anti-fuga, materiali e condizioni ambientali specifiche. Nessuna certificazione di stampa o prestazioni fluidiche/termiche.
