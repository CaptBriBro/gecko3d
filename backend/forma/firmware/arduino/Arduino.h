// Arduino-ESP32 API as seen by a sketch, run by the simulator. Same names as core 3.x (and the 2.x LEDC calls).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cctype>
#include <functional>
#include <memory>
#include "forma_rt.h"
#include "WString.h"
#include "Print.h"
#ifndef ESP32
#define ESP32 1
#endif
#define ARDUINO_ARCH_ESP32 1
#ifndef ARDUINO
#define ARDUINO 10812
#endif
#define FORMA_SIMULATOR 1
#define ESP_ARDUINO_VERSION_MAJOR 3
#define ESP_ARDUINO_VERSION_VAL(a, b, c) (((a) << 16) | ((b) << 8) | (c))
#define ESP_ARDUINO_VERSION ESP_ARDUINO_VERSION_VAL(3, 3, 0)
typedef uint8_t byte; typedef bool boolean; typedef uint16_t word;
#define HIGH 1
#define LOW 0
#define INPUT 0x01
#define OUTPUT 0x03
#define PULLUP 0x04
#define INPUT_PULLUP 0x05
#define PULLDOWN 0x08
#define INPUT_PULLDOWN 0x09
#define OPEN_DRAIN 0x10
#define OUTPUT_OPEN_DRAIN 0x13
#define ANALOG 0xC0
#define RISING 1
#define FALLING 2
#define CHANGE 3
#define LSBFIRST 0
#define MSBFIRST 1
#define PI 3.1415926535897932384626433832795
#define HALF_PI (PI / 2)
#define TWO_PI (PI * 2)
#define DEG_TO_RAD (PI / 180)
#define RAD_TO_DEG (180 / PI)
#define IRAM_ATTR
#define DRAM_ATTR
#define RTC_DATA_ATTR
#define ICACHE_RAM_ATTR
#define ARDUINO_ISR_ATTR
#define EXT_RAM_ATTR
#define bitRead(v, b) (((v) >> (b)) & 1)
#define bitSet(v, b) ((v) |= (1UL << (b)))
#define bitClear(v, b) ((v) &= ~(1UL << (b)))
#define bitToggle(v, b) ((v) ^= (1UL << (b)))
#define bitWrite(v, b, x) ((x) ? bitSet(v, b) : bitClear(v, b))
#define bit(b) (1UL << (b))
#define lowByte(w) ((uint8_t)((w) & 0xff))
#define highByte(w) ((uint8_t)((w) >> 8))
#define sq(x) ((x) * (x))
#define radians(d) ((d) * DEG_TO_RAD)
#define degrees(r) ((r) * RAD_TO_DEG)
#define constrain(a, l, h) ((a) < (l) ? (l) : ((a) > (h) ? (h) : (a)))
#define digitalPinToInterrupt(p) (p)
#define pgm_read_byte(a) (*(const uint8_t *)(a))
#define pgm_read_word(a) (*(const uint16_t *)(a))
#define pgm_read_dword(a) (*(const uint32_t *)(a))
#define pgm_read_ptr(a) (*(const void *const *)(a))
#define strlen_P strlen
#define strcpy_P strcpy
#define memcpy_P memcpy
#define snprintf_P snprintf
#define noInterrupts()
#define interrupts()
template <class A, class B> auto min(const A &a, const B &b) -> typename std::common_type<A, B>::type { return b < a ? b : a; }
template <class A, class B> auto max(const A &a, const B &b) -> typename std::common_type<A, B>::type { return a < b ? b : a; }
using std::abs; using std::isnan; using std::isinf; using std::round;
unsigned long millis(); unsigned long micros();
void delay(uint32_t ms); void delayMicroseconds(uint32_t us); void yield();
void pinMode(int pin, int mode); void digitalWrite(int pin, int v); int digitalRead(int pin);
int analogRead(int pin); uint32_t analogReadMilliVolts(int pin); void analogWrite(int pin, int v);
void analogReadResolution(int bits); void analogWriteResolution(int pin, int bits); void analogWriteFrequency(int pin, uint32_t f);
typedef enum { ADC_0db, ADC_2_5db, ADC_6db, ADC_11db, ADC_12db = 3 } adc_attenuation_t;
void analogSetAttenuation(adc_attenuation_t a); void analogSetPinAttenuation(int pin, adc_attenuation_t a);
void dacWrite(int pin, int v); int touchRead(int pin);
void attachInterrupt(int pin, std::function<void()> f, int mode); void attachInterruptArg(int pin, void (*f)(void *), void *arg, int mode); void detachInterrupt(int pin);
bool ledcAttach(int pin, uint32_t f, int bits); bool ledcAttachChannel(int pin, uint32_t f, int bits, int ch); bool ledcDetach(int pin);
bool ledcWrite(int pin_or_channel, uint32_t duty); uint32_t ledcRead(int pin); uint32_t ledcWriteTone(int pin, uint32_t f); bool ledcFade(int pin, uint32_t a, uint32_t b, int ms);
double ledcSetup(int ch, double f, int bits); void ledcAttachPin(int pin, int ch); void ledcDetachPin(int pin); uint32_t ledcChangeFrequency(int pin, uint32_t f, int bits);
void tone(int pin, unsigned f, unsigned long ms = 0); void noTone(int pin);
unsigned long pulseIn(int pin, int level, unsigned long timeout = 1000000); inline unsigned long pulseInLong(int p, int l, unsigned long t = 1000000) { return pulseIn(p, l, t); }
void shiftOut(int d, int c, int order, uint8_t v); uint8_t shiftIn(int d, int c, int order);
long random(long hi); long random(long lo, long hi); void randomSeed(unsigned long s); uint32_t esp_random();
inline long map(long x, long a, long b, long c, long d) { return b == a ? c : (x - a) * (d - c) / (b - a) + c; }
float temperatureRead();
inline char *itoa(int v, char *b, int base) { strcpy(b, String((long)v, (unsigned char)base).c_str()); return b; }
inline char *dtostrf(double v, int w, unsigned p, char *b) { sprintf(b, "%*.*f", w, (int)p, v); return b; }
inline bool isDigit(int c) { return isdigit(c); } inline bool isAlpha(int c) { return isalpha(c); } inline bool isSpace(int c) { return isspace(c); }
class HardwareSerial : public Stream {
  int n_;
public:
  explicit HardwareSerial(int n) : n_(n) {}
  void begin(unsigned long = 115200, uint32_t = 0, int = -1, int = -1) {} void end() {}
  void setDebugOutput(bool) {} void setRxBufferSize(size_t) {} void setTxBufferSize(size_t) {} void setTxTimeoutMs(uint32_t) {}
  using Print::write;
  size_t write(uint8_t c) override { return write(&c, 1); }
  size_t write(const uint8_t *b, size_t n) override { if (n_ == 0) forma::serial_out((const char *)b, n); forma::spend(2); return n; }
  int available() override; int read() override; int peek() override; int availableForWrite() { return 128; }
  explicit operator bool() const { return true; }
};
extern HardwareSerial Serial, Serial0, Serial1, Serial2;
#define SERIAL_8N1 0x800001c
// Only the number changes: the simulated program does not run slower.
inline uint32_t &forma_cpu_mhz() { static uint32_t f = 160; return f; } inline uint32_t getCpuFrequencyMhz() { return forma_cpu_mhz(); }
inline bool setCpuFrequencyMhz(uint32_t f) { if (f != 240 && f != 160 && f != 80 && f != 40 && f != 20 && f != 10) return false; forma_cpu_mhz() = f; return true; }
class EspClass { public: [[noreturn]] void restart() { forma::restart("riavvio chiesto dal programma"); }
  uint32_t getFreeHeap() { return 280000; } uint32_t getHeapSize() { return 320000; } uint32_t getMinFreeHeap() { return 250000; } uint32_t getMaxAllocHeap() { return 110000; }
  uint32_t getCpuFreqMHz() { return getCpuFrequencyMhz(); } uint64_t getEfuseMac() { return 0x0000F0A1B2C3D4ull; } const char *getChipModel() { return "ESP32 (simulato)"; } int getChipRevision() { return 1; } int getChipCores() { return 1; }
  uint32_t getFlashChipSize() { return 4194304; } uint32_t getSketchSize() { return 300000; } uint32_t getFreeSketchSpace() { return 1310720; } const char *getSdkVersion() { return "simulato"; }
  [[noreturn]] void deepSleep(uint64_t us); };
extern EspClass ESP;
class IPAddress : public Printable { uint8_t a_[4];
public: IPAddress(uint8_t a = 0, uint8_t b = 0, uint8_t c = 0, uint8_t d = 0) : a_{a, b, c, d} {}
  String toString() const { char b[20]; snprintf(b, 20, "%d.%d.%d.%d", a_[0], a_[1], a_[2], a_[3]); return b; } uint8_t operator[](int i) const { return a_[i]; }
  bool fromString(const char *s) { int a, b, c, d; if (sscanf(s, "%d.%d.%d.%d", &a, &b, &c, &d) != 4) return false; *this = IPAddress(a, b, c, d); return true; }
  bool fromString(const String &s) { return fromString(s.c_str()); }
  bool operator==(const IPAddress &o) const { return !memcmp(a_, o.a_, 4); } bool operator!=(const IPAddress &o) const { return !(*this == o); }
  size_t printTo(Print &p) const override { return p.print(toString()); } };
void configTime(long gmt, int dst, const char *a, const char *b = nullptr, const char *c = nullptr); void configTzTime(const char *tz, const char *a, const char *b = nullptr, const char *c = nullptr);
bool getLocalTime(struct tm *t, uint32_t ms = 5000);
#ifndef LED_BUILTIN
#define LED_BUILTIN FORMA_LED
#endif
static const uint8_t SDA = FORMA_SDA, SCL = FORMA_SCL, SS = 5, MOSI = 23, MISO = 19, SCK = 18;
static const uint8_t A0 = FORMA_A0, A1 = FORMA_A0 + 1, A2 = FORMA_A0 + 2, A3 = FORMA_A0 + 3, A4 = FORMA_A0 + 4;
#define GPIO_NUM(n) GPIO_NUM_##n = n
typedef enum { GPIO_NUM_NC = -1, GPIO_NUM(0), GPIO_NUM(1), GPIO_NUM(2), GPIO_NUM(3), GPIO_NUM(4), GPIO_NUM(5), GPIO_NUM(6), GPIO_NUM(7), GPIO_NUM(8), GPIO_NUM(9), GPIO_NUM(10), GPIO_NUM(12), GPIO_NUM(13), GPIO_NUM(14), GPIO_NUM(15), GPIO_NUM(16), GPIO_NUM(17), GPIO_NUM(18), GPIO_NUM(19), GPIO_NUM(20), GPIO_NUM(21), GPIO_NUM(22), GPIO_NUM(23), GPIO_NUM(25), GPIO_NUM(26), GPIO_NUM(27), GPIO_NUM(32), GPIO_NUM(33), GPIO_NUM(34), GPIO_NUM(35), GPIO_NUM(36), GPIO_NUM(39) } gpio_num_t;
#include "esp_sys.h"
