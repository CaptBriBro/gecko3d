#include "Arduino.h"
#include "Wire.h"
#include "SPI.h"
#include "WiFi.h"
#include "Adafruit_SSD1306.h"
#include "FastLED.h"
#include "EEPROM.h"
#include <map>
#include <random>
using namespace forma;
const String emptyString;
HardwareSerial Serial(0), Serial0(0), Serial1(1), Serial2(2);
EspClass ESP; TwoWire Wire(0), Wire1(1); SPIClass SPI; WiFiClass WiFi; CFastLED FastLED; EEPROMClass EEPROM;
static struct { double f = 1000; int bits = 8; double duty = 0; bool ledc = false; int ch = -1; bool pwm = false; } P_[PINS];
static struct { double f = 5000; int bits = 8; } C_[16];
static int adc_bits = 12;
unsigned long millis() { spend(1); return (unsigned long)(now() / 1000) & 0xffffffffu; }
unsigned long micros() { spend(1); return (unsigned long)now() & 0xffffffffu; }
void delay(uint32_t ms) { if (ms) sleep_us(ms * 1000ull); else yield_task(); }
void delayMicroseconds(uint32_t us) { spend(us); }
void yield() { yield_task(); }
void pinMode(int p, int m) { Pin &q = pin(p, "pinMode"); q.mode = m; P_[p].pwm = false; event("M %llu %d %d", (unsigned long long)now(), p, m); dirty(); spend(2); }
void digitalWrite(int p, int v) { Pin &q = pin(p, "digitalWrite"); q.level = v ? 1 : 0; P_[p].pwm = false; drive(p, v ? 1 : 0); spend(1); }
int digitalRead(int p) { Pin &q = pin(p, "digitalRead"); spend(1); if (q.mode == OUTPUT) return q.level; return digital(p); }
static double adc(int p) { static bool seen[PINS]; pin(p, "analogRead"); if (!seen[p]) { seen[p] = true; event("A %llu %d", (unsigned long long)now(), p); dirty(); } spend(60); return volts(p); }
int analogRead(int p) { double v = adc(p); long m = (1L << adc_bits) - 1; return (int)constrain(std::lround(v / 3.3 * m), 0L, m); }
uint32_t analogReadMilliVolts(int p) { return (uint32_t)std::lround(std::max(0., std::min(3300., adc(p) * 1000))); }
void analogReadResolution(int b) { adc_bits = constrain(b, 9, 12); }
void analogSetAttenuation(adc_attenuation_t) {} void analogSetPinAttenuation(int, adc_attenuation_t) {}
static void out(int p) { P_[p].pwm = true; pwm(p, P_[p].f, P_[p].duty); spend(2); }
void analogWrite(int p, int v) { pin(p, "analogWrite"); P_[p].duty = v / double((1 << P_[p].bits) - 1); out(p); }
void analogWriteResolution(int p, int b) { pin(p, "analogWriteResolution"); for (int i = 0; i < PINS; i++) if (i == p || !P_[i].ledc) P_[i].bits = constrain(b, 1, 20); }   // core 3.x: also the default of the next pins
void analogWriteFrequency(int p, uint32_t f) { pin(p, "analogWriteFrequency"); for (int i = 0; i < PINS; i++) if (i == p || !P_[i].ledc) P_[i].f = f; if (P_[p].pwm) out(p); }
bool ledcAttach(int p, uint32_t f, int b) { pin(p, "ledcAttach"); if (b < 1 || b > 20 || f == 0 || f * double(1u << b) > 80e6) { Serial.println("ledcAttach: frequenza e risoluzione non compatibili"); return false; } P_[p].f = f; P_[p].bits = b; P_[p].duty = 0; P_[p].ledc = true; out(p); return true; }
bool ledcAttachChannel(int p, uint32_t f, int b, int ch) { bool r = ledcAttach(p, f, b); return r; }
bool ledcDetach(int p) { pin(p, "ledcDetach"); P_[p].ledc = false; P_[p].duty = 0; out(p); return true; }
bool ledcWrite(int c, uint32_t d) {
  if (c >= 0 && c < PINS && P_[c].ledc) { P_[c].duty = d / double(1u << P_[c].bits); if (d >= (1u << P_[c].bits) - 1) P_[c].duty = 1; out(c); return true; }
  bool any = false; for (int p = 0; p < PINS; p++) if (P_[p].ch == c && c >= 0) { P_[p].f = C_[c].f; P_[p].bits = C_[c].bits; P_[p].duty = std::min(1., d / double((1u << C_[c].bits) - 1)); out(p); any = true; }
  if (!any) note("ledc", "ledcWrite su un pin o canale non preparato con ledcAttach: non esce nulla"); return any; }
uint32_t ledcRead(int p) { return p >= 0 && p < PINS ? (uint32_t)std::lround(P_[p].duty * (1u << P_[p].bits)) : 0; }
uint32_t ledcWriteTone(int p, uint32_t f) { if (p < 0 || p >= PINS) return 0; for (int i = 0; i < PINS; i++) if ((P_[p].ledc && i == p) || (!P_[p].ledc && P_[i].ch == p)) { if (f) P_[i].f = f; P_[i].duty = f ? .5 : 0; out(i); } return f; }
bool ledcFade(int p, uint32_t a, uint32_t b, int ms) { int n = std::max(1, ms / 10); for (int i = 0; i <= n; i++) { ledcWrite(p, a + (int64_t(b) - int64_t(a)) * i / n); delay(ms / n); } return true; }
double ledcSetup(int c, double f, int b) { if (c < 0 || c > 15) return 0; C_[c].f = f; C_[c].bits = b; return f; }
void ledcAttachPin(int p, int c) { pin(p, "ledcAttachPin"); P_[p].ch = c; P_[p].f = C_[c & 15].f; P_[p].duty = 0; out(p); }
void ledcDetachPin(int p) { pin(p, "ledcDetachPin"); P_[p].ch = -1; P_[p].duty = 0; out(p); }
uint32_t ledcChangeFrequency(int p, uint32_t f, int b) { pin(p, "ledcChangeFrequency"); P_[p].f = f; P_[p].bits = b; out(p); return f; }
void tone(int p, unsigned f, unsigned long ms) { pin(p, "tone"); P_[p].f = f ? f : 1; P_[p].duty = f ? .5 : 0; out(p); if (ms) spawn([p, ms] { sleep_us(ms * 1000ull); noTone(p); }, "tone"); }
void noTone(int p) { pin(p, "noTone"); P_[p].duty = 0; out(p); }
void dacWrite(int p, int v) { pin(p, "dacWrite"); event("V %llu %d %.4f", (unsigned long long)now(), p, constrain(v, 0, 255) / 255. * 3.3); dirty(); spend(2); }
int touchRead(int p) { note("touch", "I sensori a sfioramento dell'ESP32 non sono simulati"); return 80; }
void attachInterrupt(int p, std::function<void()> f, int m) { Pin &q = pin(p, "attachInterrupt"); q.isr = f; q.edge = m; q.last = digital(p); }
void attachInterruptArg(int p, void (*f)(void *), void *a, int m) { attachInterrupt(p, [f, a] { f(a); }, m); }
void detachInterrupt(int p) { pin(p, "detachInterrupt").isr = nullptr; }
unsigned long pulseIn(int p, int l, unsigned long t) { pin(p, "pulseIn"); std::string r = ask("pulse " + std::to_string(p) + " " + std::to_string(l) + " " + std::to_string(t)); long w = 0, u = 0; sscanf(r.c_str(), "%ld %ld", &w, &u); sleep_us(w + u); return u; }
void shiftOut(int d, int c, int o, uint8_t v) { for (int i = 0; i < 8; i++) { digitalWrite(d, (o == LSBFIRST ? v >> i : v >> (7 - i)) & 1); digitalWrite(c, 1); digitalWrite(c, 0); } }
uint8_t shiftIn(int d, int c, int o) { uint8_t v = 0; for (int i = 0; i < 8; i++) { digitalWrite(c, 1); v |= digitalRead(d) << (o == LSBFIRST ? i : 7 - i); digitalWrite(c, 0); } return v; }
static std::mt19937 gen(20260101);
uint32_t esp_random() { spend(1); return gen(); }
long random(long hi) { return hi <= 0 ? 0 : (long)(esp_random() % (unsigned long)hi); }
long random(long lo, long hi) { return lo >= hi ? lo : lo + random(hi - lo); }
void randomSeed(unsigned long s) { gen.seed((unsigned)s); }
float temperatureRead() { return 42; }
int HardwareSerial::available() { spend(1); return n_ == 0 ? (int)serial_in.size() : 0; }
int HardwareSerial::read() { spend(1); if (n_ || serial_in.empty()) return -1; int c = (uint8_t)serial_in[0]; serial_in.erase(0, 1); return c; }
int HardwareSerial::peek() { return n_ || serial_in.empty() ? -1 : (uint8_t)serial_in[0]; }
int Stream::timedRead() { if (!available()) wait_for([this] { return peek() >= 0; }, timeout_ * 1000ull); return read(); }
int Stream::peek_() { if (peek() < 0) wait_for([this] { return peek() >= 0; }, timeout_ * 1000ull); return peek(); }
static uint64_t wake_us = 0;
esp_err_t esp_sleep_enable_timer_wakeup(uint64_t us) { wake_us = us; return ESP_OK; }
void esp_deep_sleep_start() { ESP.deepSleep(wake_us); }
esp_err_t esp_light_sleep_start() { sleep_us(wake_us ? wake_us : 1000); return ESP_OK; }
void EspClass::deepSleep(uint64_t us) { for (int p = 0; p < PINS; p++) if (P_[p].pwm || pin(p, "").mode == OUTPUT) pinMode(p, INPUT); if (!us) { note("sonno", "deep sleep senza sveglia: la scheda resta spenta fino a Riavvia"); for (;;) sleep_us(3600000000ull); } sleep_us(us); restart(); }
static double epoch = 0; static bool ntp = false;
void configTime(long g, int d, const char *, const char *, const char *) { std::string r = ask("time"); epoch = atof(r.c_str()) + g + d - now() / 1e6; ntp = true; }
void configTzTime(const char *, const char *, const char *, const char *) { configTime(atoi(ask("tz").c_str()), 0, nullptr); }
bool getLocalTime(struct tm *t, uint32_t ms) { if (!ntp || WiFi.status() != WL_CONNECTED) { delay(ms); return false; } time_t s = (time_t)(epoch + now() / 1e6); gmtime_r(&s, t); return true; }
