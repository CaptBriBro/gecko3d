#pragma once
#include "Arduino.h"
#include "Adafruit_Sensor.h"
#define DHT11 11
#define DHT12 12
#define DHT21 21
#define DHT22 22
#define AM2301 21
class DHT { int pin_, type_; float t_ = NAN, h_ = NAN; uint64_t at_ = 0; bool any_ = false, ok_ = false;
public:
  DHT(int pin, int type, int = 6) : pin_(pin), type_(type) {}
  void begin(uint8_t = 55) { pinMode(pin_, INPUT_PULLUP); }
  bool read(bool force = false) { if (any_ && !force && forma::now() - at_ < 2000000) return ok_; any_ = true; at_ = forma::now(); std::string r = forma::ask("dht " + std::to_string(pin_) + " " + std::to_string(type_)); forma::spend(5000); double t, h; ok_ = sscanf(r.c_str(), "%lf %lf", &t, &h) == 2; t_ = ok_ ? t : NAN; h_ = ok_ ? h : NAN; return ok_; }
  float readTemperature(bool f = false, bool force = false) { read(force); return f ? convertCtoF(t_) : t_; } float readHumidity(bool force = false) { read(force); return h_; }
  float convertCtoF(float c) { return c * 1.8f + 32; } float convertFtoC(float f) { return (f - 32) * .55555f; }
  float computeHeatIndex(float t, float h, bool f = true) { double T = f ? t : convertCtoF(t), x = .5 * (T + 61 + (T - 68) * 1.2 + h * .094); if (x > 79) x = -42.379 + 2.04901523 * T + 10.14333127 * h - .22475541 * T * h - .00683783 * T * T - .05481717 * h * h + .00122874 * T * T * h + .00085282 * T * h * h - .00000199 * T * T * h * h; return f ? x : convertFtoC(x); } };
