# Robot attorno a pezzi veri

Menu **Robot**: braccio robotico, base rotante, esapodi e camminatori, telaio per drone. Scegli servi, motori, schede e batteria: i pezzi da stampare prendono le sedi dalle loro misure.

Le voci del menu sono «Esapodi e camminatori», «Braccio robotico», «Base rotante», «Telaio per drone» e, sotto «Fallo muovere», **Programma e comandi**.
I pezzi più grandi del piano di stampa vengono divisi e uniti con spine o chiavi («Stampa e tolleranze»). Un telaio diviso è meno robusto: se puoi, riduci le misure.

## Prima di stampare
1. Scegli i pezzi in «Pezzi veri». Apri **Misure** e confronta con il calibro quelle con l'asterisco: sono valori usuali, non letti da una scheda tecnica.
2. Premi **Provino** e stampa solo quei pezzetti: una culla e una forcella per ogni tipo di servo.
3. Se il servo entra a fatica aumenta «Gioco attorno ai pezzi»; se balla diminuiscilo. Se le viti non entrano aumenta «Fori delle viti più larghi di».
4. Premi **Da stampare** e aggiungi alla scena: i pezzi sono sdraiati e separati, pronti per l'esportazione.

## Com'è fatto uno snodo
- **Culla.** Tiene il servo, che entra dal davanti e si avvita dalle alette. Due tacche fanno passare il cavo.
- **Forcella.** Scorre sulla culla di lato, con la squadretta già montata sul servo. La squadretta entra in una scanalatura e si ferma da fuori con due vitine. I fori sono asole, perché il passo cambia da marca a marca.
- **Perno.** Dalla parte opposta all'albero, una vite M3 × 8 nella culla: il servo non porta il peso da solo.

| Accoppiamento | Gioco |
|---|---|
| Corpo del servo nella culla, squadretta nella scanalatura | quello scelto per lato, 0,25 mm all'inizio |
| Sopra la squadretta | 0,2 mm |
| Forcella e culla | 0,4 mm |
| Anello di tenuta e disco | 0,4 mm |
| Vite M3 passante / autofilettante | 3,4 / 2,6 mm, più l'aumento scelto (0,1 mm all'inizio) |

## Farlo muovere con un programma
1. Aggiungi il robot alla scena, montato. Poi apri **Robot → Programma i movimenti** e premi **Collega e programma**: nel circuito arrivano scheda, PCA9685, alimentatore e motori, e viene scritto un programma di partenza.
2. Premi **Avvia**. Il programma viene compilato davvero e ogni motore muove il suo snodo con la velocità del suo datasheet. Un robot con le zampe si appoggia a terra e cammina; se il peso cade fuori dai piedi compare «Perde l'equilibrio».
3. Cambia il codice e premi **Riavvia**, oppure carica un tuo file `.ino`. Con «Collega e tieni il mio programma» restano i tuoi file: usa i canali elencati nel circuito.
4. In «Componenti e ambiente» puoi scegliere quale snodo muove ogni motore e invertirne il verso.

### Comandi del robot con le zampe
Appena acceso sta fermo e aspetta un comando. Nella scheda **Comandi** scegli che cosa fa partire ogni azione:
- **Terminale**: una parola o una lettera (`w` avanti, `s` indietro, `a` e `d` per girare, `x` fermo, `+` e `-` per la velocità), con il cavo USB.
- **Pulsante**: ne aggiunge uno al circuito, fra un GPIO e GND.
- **Wi-Fi**: una pagina con i tasti, sulla rete creata dal robot o su quella di casa. Nome e password sono in `rete.h`. Ogni tasto apre `/comando?nome=avanti`, quindi anche un altro programma può mandare comandi.

«Un comando tuo» aggiunge la funzione `comando_...()` in fondo al programma: scrivi lì che cosa fa. `comandi.h` viene riscritto a ogni modifica; le tue funzioni e `rete.h` no. Con «cammina solo finché tieni premuto» il robot si ferma quando lasci, e anche dopo un secondo senza notizie dal telefono.

Durante la simulazione compare un telecomando sopra la scena: non muove il robot da solo, manda il comando al programma per la via scelta. Con «Tastiera» usi frecce, spazio e lettere.

Codice: `backend/forma/firmware/commands.py`, `frontend/src/lib/editor/robotCommands.ts`, `RobotCommands.svelte`, `RobotPad.svelte`. Prove: `tests/test_robot_commands.py`.

Regola degli angoli: con il servo a 90° il pezzo dopo è dritto, in fila con quello prima. Solo l'ultimo pezzo delle zampe, a 90°, guarda in giù. Monta le squadrette così e i gradi del programma valgono anche sul robot vero.

I passo-passo contano l'angolo da dove si trovano all'accensione. Con due robot sulla stessa scheda il programma di partenza muove solo l'ultimo collegato.

## I modelli
- **Base rotante.** Il disco gira su una corona di sfere di acciaio. Motore: servo, 28BYJ-48 o NEMA 17. Nel braccio un anello avvitato impedisce al disco di sollevarsi.
- **Braccio.** Tre snodi e una pinza con un dito fisso e uno mobile. Il controllo confronta il carico a braccio teso con un terzo della coppia di stallo.
- **Camminatori.** 4, 6 o 8 zampe con 2 o 3 servi. Il corpo si allarga finché ci stanno schede, batteria e zampe in movimento. Il controllo confronta il peso con metà della coppia di stallo. Oltre 16 servi una PCA9685 non basta.
- **Drone.** 4 o 6 motori. I bracci si allungano finché le eliche non toccano né tra loro né la batteria. Se il telaio non entra nel piano, i bracci si staccano e si avvitano tra due piastre.

## Limiti
- Pesi e forze sono stime. La spinta dei motori non è in catalogo: il programma dice quella necessaria, da confrontare con la tabella del produttore.
- Un telaio di drone stampato è meno rigido di uno in carbonio. Prova i motori senza eliche e controlla le regole di volo.
- La mano del braccio e l'anca delle zampe hanno assi incrociati: servono supporti di stampa.
- Le pose estreme possono far toccare il braccio con la sua base.
- La simulazione non calcola la forza dei servi, gli urti tra i pezzi e il volo dei droni. Di un drone si vedono girare le eliche.
- I robot con le zampe poggiano sui piedi che reggono il peso, senza scivolare e senza inerzia: un robot vero, se si muove in fretta, oscilla di più.
- L'angolo dei servi all'accensione è quello del disegno. Un servo vero parte da dove si trova.

## Codice
Ogni pezzo porta in `robot_rig` i suoi snodi, la massa e i punti che toccano terra, nelle sue coordinate (`solid.py`, funzione `rig`). `backend/forma/firmware/robots.py` collega i motori e scrive i programmi; `frontend/src/lib/editor/robotMotion.ts` calcola pose, appoggio e passo. Prove: `tests/test_robot_program.py`, `frontend/tests/robotMotion.test.cjs`.

`backend/forma/cad/robot/`: `parts.py` (catalogo con le fonti), `joint.py` (culla e forcella), `models.py` (i quattro robot), `solid.py` (forme). Per un pezzo nuovo aggiungi una voce a `PARTS`, elenca in `nominal` le misure non confermate e lancia `tests/test_robot.py`.
