# Schema elettrico

**Elettronica → Schema elettrico** mostra il circuito con i simboli elettrici e permette di collegare i pin a mano.

## Come si usa
- **Collegare.** Tira un filo da un pin all'altro tenendo premuto il mouse. In alternativa clicca un pin e poi il secondo. Se un pin è già in un'altra rete compare l'avviso: per unire due reti usa **Unisci reti** nel pannello a destra.
- **Scollegare.** Seleziona un pin e premi **Scollega pin**, oppure apri la rete a destra e premi × accanto al pin.
- **Spostare e girare.** Trascina un simbolo. **R** o **Ruota** lo girano di 90°. **Riordina** rimette tutto nella disposizione automatica.
- **Guardare.** La rotella ingrandisce, trascinare lo sfondo sposta il foglio, **Adatta** inquadra tutto.
- **Etichette al posto dei fili.** Ogni rete diventa un'etichetta col suo nome su ciascun pin. Serve quando i fili sono troppi.
- **Elenco pin.** È la vista a blocchi di prima: ogni componente con l'elenco dei pin. Si usa anche da tastiera.

Due fili che si incrociano non sono collegati: lo sono solo dove c'è un pallino.

## Cosa si vede
- **Simboli.** Resistenza (rettangolo IEC), fotoresistenza, LED, diodo, batteria, alimentatore, pulsante, potenziometro, cicalino, motore, lampada o striscia, riscaldatore e MOSFET a canale N. Schede, moduli e sensori sono riquadri con i nomi dei pin: ingressi e alimentazione a sinistra, uscite a destra.
- **Schede.** I pin sono in due colonne nello stesso ordine della scheda vera, con la porta USB in alto.
- **Massa e alimentazione.** Le reti di massa (GND, 0V…) hanno il simbolo di massa su ogni pin invece dei fili. Le reti di alimentazione con tre o più pin (5V, 3V3, VCC…) hanno un'etichetta.
- **Simulazione.** Mentre il programma ESP32 gira compaiono le tensioni dei pin della scheda (o la percentuale di PWM), i LED e le lampade accesi del loro colore, i valori dei sensori, l'angolo dei servo e i giri dei motori. I componenti danneggiati diventano rossi.

## Dove stanno i dati
- I collegamenti sono solo in `Project.nets`, la stessa lista usata da simulazione, layout, PCB e CAD. I fili disegnati non vengono salvati: sono ricalcolati dalle reti.
- La posizione e la rotazione dei simboli stanno in `Project.schematic`, per istanza. Il comando è `place` di `/api/v1/schematic/edit`, controllato dal backend come gli altri comandi dello schema. Quando sposti un simbolo vengono salvati tutti i simboli, così quelli disposti in automatico non si spostano. Un progetto senza posizioni salvate ha la stessa impronta di prima.
- Simboli, disposizione e fili si calcolano in `frontend/src/lib/editor/schematicSymbols.ts` e `schematicRoute.ts` (funzioni pure, provate in `tests/schematicSheet.test.cjs`). Il disegno è in `lib/components/schematic/`.

## Limiti
- È un disegno del circuito, non un CAD elettronico: niente fogli multipli, bus, annotazione automatica, ERC sul disegno o esportazione KiCad.
- La disposizione automatica avvicina i componenti ai pin a cui sono collegati, ma con molti componenti può incrociare fili o passare vicino ai simboli: sposta a mano quello che non torna.
- I fili si calcolano di nuovo a ogni modifica e non si possono piegare a mano.
- Un componente senza modello nella simulazione usa il riquadro generico: il simbolo dipende dal tipo dichiarato, non dal datasheet.
