# Programmi ESP32: simulazione e scheda vera

Il progetto può contenere il programma di un ESP32. Lo stesso sketch gira nella simulazione, con i componenti e i collegamenti disegnati, oppure si carica sulla scheda via USB.

## Per iniziare
1. Apri **Elettronica → Programma e simula ESP32** e scegli «Primo LED». Vengono aggiunti scheda, LED, resistenza, collegamenti e programma.
2. Premi **Avvia**. Il LED si accende nell'elenco e, se lo hai messo nella scena, anche in 3D.
3. Cambia i numeri nel programma, premi **Riavvia** e guarda cosa succede.
4. Aggiungi altri componenti dalla libreria. I pin liberi, le resistenze e i transistor necessari vengono scelti da soli.

## Come funziona
- **Programma.** `clang++` compila davvero lo sketch C++ (`firmware/toolchain.py`). Le librerie Arduino sono sostituite da quelle in `firmware/arduino/`.
- **Tempo.** È virtuale: `delay(1000)` dura un secondo simulato, che può scorrere anche 60 volte più in fretta.
- **Circuito.** `circuit.py` calcola tensioni e correnti dalle reti del progetto. Il PWM è la media pesata dei suoi stati.
- **Componenti.** Sono in `firmware/devices/`, un comportamento per modello. I valori dei datasheet stanno in `firmware/datasheets.json` con fonte e condizioni. Quello che manca nel datasheet è scritto nelle note del componente.
- **Ambiente.** Un solo volume d'aria con temperatura, umidità e luce. Tappetini e lampade scaldano, ventole e pareti disperdono, i sensori misurano il risultato.

## Schede
ESP32-C3 SuperMini, ESP32 DevKit V1 (30 pin), **ESP32 DevKit 38 pin** (WROOM-32, file a 25,4 mm) ed **ESP32-CAM** (AI-Thinker). Sull’ESP32-CAM la fotocamera non è simulata, molti GPIO servono a microSD, PSRAM e avvio (vengono evitati da soli) e per caricare il programma serve un adattatore USB-seriale. Le schede con USB dichiarano la porta (`Board.ports`): il **Contenitore per circuito** apre da solo il foro, «da verificare».

## Alimentazione e batterie
- **Batteria LiPo 1S** con capacità, carica iniziale, scarica massima (C) e **misure** (spessore, larghezza, lunghezza: 503450 = 5 × 34 × 50 mm). Le misure cambiano il modello 3D, non l’ingombro del componente nel layout.
- **Batteria 18650**: valori predefiniti di una cella da 2500 mAh (INR18650-25R), modificabili.
- **Step-up MT3608** e **step-down MP1584EN**: tensione d’uscita (trimmer) e rendimento stimato. Sotto la tensione minima d’ingresso il modulo resta spento; oltre la massima avvisa che si rompe.
- **Caricabatterie TP4056** con protezione: corrente di carica scelta con RPROG, carica a corrente costante fino a 4,2 V, fine carica a un decimo, LED rosso/blu, protezione da scarica profonda e cortocircuito.

Le batterie non vengono collegate da sole: passano dal TP4056 (B+ e B−) e da un convertitore. Il circuito risolto conosce solo resistenze, generatori, diodi e interruttori: un convertitore è un generatore regolato in uscita e, in ingresso, la resistenza che assorbe la stessa potenza divisa per il rendimento, aggiornati a ogni passo. La tensione a riposo della cella segue una curva tipica, non quella di un datasheet. La resistenza interna è una stima modificabile.

## Aspetto 3D
Schede, moduli, batterie, servo, passo-passo e motori hanno un modello realistico disegnato solo per la scena (`frontend/src/lib/components/firmware/boardModel.ts`, `moduleModel.ts`, `motorModel.ts`): circuito serigrafato con piste e fori, connettori, chip con le scritte, LED che si accendono con la simulazione. Servo, passo-passo, motori e PCA9685 usano le quote vere del catalogo robot (`cad/robot/parts.py`, inviate come `visual.shape`); l’ingombro dei servo comprende alette e squadretta. Non entrano in solidi, stampe o export e non sono modelli meccanici verificati.

## Dove stanno i dati
`Project.firmware` contiene file del programma, valori e posizione 3D dei componenti, ambiente e tipo di scheda. I collegamenti restano solo in `Project.instances` e `Project.nets`.

## API (`/api/firmware`)
| Percorso | Uso |
|---|---|
| `GET library`, `GET status` | componenti, esempi, strumenti installati |
| `POST add`, `POST example`, `POST check` | aggiunge e collega, applica un esempio, controlla i collegamenti |
| `POST sessions` | compila e avvia; gli errori tornano con riga e colonna |
| `POST sessions/{id}/step`, `reset`, `http`, `DELETE` | avanza, riavvia, interroga la pagina web dello sketch, chiude |
| `GET ports`, `POST build`, `POST upload`, `GET jobs/{id}` | scheda vera, con `arduino-cli` |

`POST /robot` `{project, group, sketch}` collega i motori di un robot della scena e scrive il programma di partenza ([ROBOT_KIT.md](ROBOT_KIT.md)).

## Librerie riconosciute
`Wire`, `WiFi`, `WebServer`, `HTTPClient`, `ESPmDNS`, `LittleFS`/`SPIFFS`, `Preferences`, `EEPROM`, `ESP32Servo`/`Servo`, `Adafruit_PWMServoDriver` (PCA9685), `Stepper`, `AccelStepper`, `Adafruit_NeoPixel`, `FastLED`, `DHT`, `DHT_U`, `OneWire` con `DallasTemperature`, `BH1750`, `Adafruit_SHT31`, `Adafruit_GFX`, `Adafruit_SSD1306`, task e code FreeRTOS, `mbedtls` (AES, SHA-1, SHA-256). `ArduinoJson` viene presa dalle librerie di Arduino IDE, se c'è. Con una libreria diversa la compilazione si ferma e ne dice il nome.

## Sicurezza
Il programma gira in un processo separato. Sul Mac `sandbox-exec` gli nega rete, scrittura su disco, lettura delle cartelle personali e avvio di altri programmi. Su Linux e Windows questa protezione non c'è: avvia solo programmi di cui ti fidi. Un programma bloccato viene chiuso dopo 4 secondi senza risposta.

## Limiti
- La simulazione non riproduce il processore: i tempi delle singole istruzioni sono indicativi. `long` occupa 64 bit invece di 32.
- Una scheda alla volta. Niente SPI, Bluetooth, touch, server asincroni.
- I file di `LittleFS` restano dopo un riavvio della scheda simulata, ma si perdono chiudendo la simulazione. Sul computer non viene scritto nulla.
- Con `WiFi.onEvent` arrivano solo collegamento, indirizzo ricevuto e `disconnect()` chiamato dal programma.
- L'aggiornamento via rete (`Update`) risulta sempre rifiutato e i file caricati da una pagina web non arrivano al programma.
- Il Wi-Fi si collega sempre, ma nulla esce dal computer. La pagina web dello sketch si apre dal pannello, che può anche inviare un'intestazione, per esempio una chiave. Le richieste in uscita (`HTTPClient`, `WiFiClient`) falliscono sempre.
- DHT22, DS18B20 e WS2812B rispondono alle loro librerie: il segnale sul filo non è riprodotto impulso per impulso.
- L'ADC è lineare da 0 a 3,3 V; quello vero lo è solo in parte. I pulsanti non rimbalzano.
- Batterie e convertitori sono modelli in continua: niente ripple, avviamento morbido o temperatura dei chip. Le soglie di protezione del TP4056 dipendono dal modulo e sono da verificare.
- Un circuito che funziona qui non è certificato. Non usare la simulazione per lavorare con la rete a 230 V.

## Aggiungere un componente
Crea una classe `Device` con `model`, `pins`, `params`, `elements()` e `state()`, registrala in `devices/__init__.py`, metti i valori in `datasheets.json` con la fonte e aggiungi una prova in `tests/test_firmware.py`.

```bash
cd backend && .venv/bin/python -m pytest -q tests/test_firmware.py   # circa 40 secondi
```
