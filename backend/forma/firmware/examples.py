"""Ready-made projects: parts, wiring and a sketch with the GPIO numbers really used."""
from __future__ import annotations

from ..domain.firmware import SourceFile
from ..domain.models import Project
from .devices import MODELS
from .wiring import Wiring

EXAMPLES = (
    dict(id='blink', label='Primo LED', hint='Un LED rosso che lampeggia ogni mezzo secondo', parts=[('led', 'led_red', {})], code='''// Primo LED: si accende e si spegne
const int LED = {led.A};

void setup() {
  pinMode(LED, OUTPUT);
}

void loop() {
  digitalWrite(LED, HIGH);   // acceso
  delay(500);
  digitalWrite(LED, LOW);    // spento
  delay(500);
}
'''),
    dict(id='torches', label='Torce del castello', hint='Due LED gialli che tremolano come fiamme', parts=[('a', 'led_yellow', {}), ('b', 'led_yellow', {})], code='''// Torce: la luce cambia a caso, come una fiamma
const int TORCE[] = { {a.A}, {b.A} };

void setup() {
  for (int pin : TORCE) pinMode(pin, OUTPUT);
}

void loop() {
  for (int pin : TORCE) analogWrite(pin, random(60, 256));
  delay(random(40, 120));
}
'''),
    dict(id='button', label='Pulsante e LED', hint='Tieni premuto il pulsante: il LED si accende', parts=[('led', 'led_green', {}), ('b', 'button', {})], code='''// Il LED segue il pulsante
const int LED = {led.A};
const int PULSANTE = {b.1};

void setup() {
  Serial.begin(115200);
  pinMode(LED, OUTPUT);
  pinMode(PULSANTE, INPUT_PULLUP);   // premuto = LOW
}

void loop() {
  bool premuto = digitalRead(PULSANTE) == LOW;
  digitalWrite(LED, premuto);
  static bool prima = false;
  if (premuto != prima) Serial.println(premuto ? "Premuto" : "Rilasciato");
  prima = premuto;
  delay(10);
}
'''),
    dict(id='rainbow', label='Striscia arcobaleno', hint='Otto LED colorati che scorrono', parts=[('s', 'ws2812b', dict(count=8))], code='''// Arcobaleno su una striscia WS2812B
#include <Adafruit_NeoPixel.h>
Adafruit_NeoPixel striscia(8, {s.DIN}, NEO_GRB + NEO_KHZ800);

void setup() {
  striscia.begin();
  striscia.setBrightness(120);
}

void loop() {
  static uint16_t inizio = 0;
  striscia.rainbow(inizio);
  striscia.show();
  inizio += 400;
  delay(20);
}
'''),
    dict(id='servo', label='Servo con manopola', hint='Giri la manopola e il servo la segue', parts=[('p', 'potentiometer', {}), ('s', 'servo_sg90', {})], code='''// Il servo segue la manopola
#include <ESP32Servo.h>
Servo servo;

void setup() {
  servo.setPeriodHertz(50);
  servo.attach({s.PWM}, 500, 2400);
}

void loop() {
  int lettura = analogRead({p.W});            // da 0 a 4095
  servo.write(map(lettura, 0, 4095, 0, 180));
  delay(20);
}
'''),
    dict(id='night', label='Luce che si accende al buio', hint='Una fotoresistenza accende il LED quando cala la luce', parts=[('l', 'ldr', {}), ('led', 'led_yellow', {})], code='''// Luce crepuscolare
const int SENSORE = {l.2};
const int LED = {led.A};
const int SOGLIA = 1800;   // piu' basso = serve piu' buio

void setup() {
  Serial.begin(115200);
  pinMode(LED, OUTPUT);
}

void loop() {
  int luce = analogRead(SENSORE);
  digitalWrite(LED, luce < SOGLIA);
  Serial.println(luce);
  delay(500);
}
'''),
    dict(id='terrarium', label='Termostato del terrario', hint='Sensore, tappetino riscaldante e display: tiene 28 °C', parts=[('d', 'dht22', {}), ('h', 'heater', {}), ('o', 'ssd1306', {})], code='''// Termostato: scalda sotto 27,5 gradi e smette sopra 28,5
#include <DHT.h>
#include <Wire.h>
#include <Adafruit_SSD1306.h>
const int RELE = {h.signal};              // LOW accende, HIGH spegne
const float MINIMA = 27.5, MASSIMA = 28.5;
DHT dht({d.DATA}, DHT22);
Adafruit_SSD1306 display(128, 64, &Wire, -1);
bool scalda = false;

void setup() {
  Serial.begin(115200);
  pinMode(RELE, OUTPUT);
  digitalWrite(RELE, HIGH);
  dht.begin();
  Wire.begin({o.SDA}, {o.SCL});
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
}

void loop() {
  float t = dht.readTemperature();
  float u = dht.readHumidity();
  if (isnan(t)) scalda = false;          // sensore guasto: meglio spegnere
  else if (t < MINIMA) scalda = true;
  else if (t > MASSIMA) scalda = false;
  digitalWrite(RELE, scalda ? LOW : HIGH);

  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(2);
  display.setCursor(0, 0);
  display.print(t, 1);
  display.println(" C");
  display.print(u, 0);
  display.println(" %");
  display.println(scalda ? "SCALDA" : "spento");
  display.display();

  Serial.printf("%.1f C  %.0f %%  %s\\n", t, u, scalda ? "scalda" : "spento");
  delay(2000);
}
'''),
    dict(id='distance', label='Allarme di distanza', hint='Quando qualcosa si avvicina la striscia diventa rossa', parts=[('u', 'hc_sr04', {}), ('s', 'ws2812b', dict(count=8))], code='''// Verde se e' lontano, rosso se e' vicino
#include <Adafruit_NeoPixel.h>
const int TRIG = {u.TRIG}, ECHO = {u.ECHO};
Adafruit_NeoPixel striscia(8, {s.DIN}, NEO_GRB + NEO_KHZ800);

void setup() {
  Serial.begin(115200);
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  striscia.begin();
  striscia.setBrightness(80);
}

void loop() {
  digitalWrite(TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  float cm = pulseIn(ECHO, HIGH, 30000) / 58.0;
  bool vicino = cm > 0 && cm < 20;
  striscia.fill(vicino ? striscia.Color(255, 0, 0) : striscia.Color(0, 255, 0));
  striscia.show();
  Serial.println(cm);
  delay(100);
}
'''),
    dict(id='web', label='LED dal telefono', hint='Una pagina web con il pulsante per accendere e spegnere', parts=[('led', 'led_red', {})], code='''// Pagina web che comanda il LED
#include <WiFi.h>
#include <WebServer.h>
const char *RETE = "nome-della-rete";
const char *PASSWORD = "password";
const int LED = {led.A};
WebServer server(80);
bool acceso = false;

void pagina() {
  String html = "<h1>LED " + String(acceso ? "acceso" : "spento") + "</h1>";
  html += "<p><a href='/cambia'>Cambia</a></p>";
  server.send(200, "text/html", html);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED, OUTPUT);
  WiFi.begin(RETE, PASSWORD);
  while (WiFi.status() != WL_CONNECTED) delay(200);
  Serial.println(WiFi.localIP());
  server.on("/", pagina);
  server.on("/cambia", []() {
    acceso = !acceso;
    digitalWrite(LED, acceso);
    pagina();
  });
  server.begin();
}

void loop() {
  server.handleClient();
  delay(2);
}
'''),
)


def listing():
    return [dict(id=e['id'], label=e['label'], hint=e['hint'], parts=['ESP32'] + [MODELS[m].label.split(' (')[0] for _, m, _ in e['parts']]) for e in EXAMPLES]


def apply(project: Project, example_id: str):
    e = next((e for e in EXAMPLES if e['id'] == example_id), None)
    if e is None:
        raise ValueError('Esempio sconosciuto')
    w = Wiring(project)
    code = e['code']
    for name, model, params in e['parts']:
        _, used = w.add(model, params)
        for pin, g in used.items():
            code = code.replace('{%s.%s}' % (name, pin), str(g))
    others = [f for f in w.p.firmware.files if not f.name.endswith('.ino')]
    w.p.firmware.files = [SourceFile(name='programma.ino', content=code), *others]
    return w.done(), w.notes
