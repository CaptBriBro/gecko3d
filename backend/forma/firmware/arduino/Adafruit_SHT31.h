#pragma once
#include "Wire.h"
class Adafruit_SHT31 { TwoWire *w_; uint8_t a_ = 0x44; float t_ = NAN, h_ = NAN;
  static uint8_t crc(const uint8_t *d) { uint8_t c = 0xff; for (int i = 0; i < 2; i++) { c ^= d[i]; for (int k = 0; k < 8; k++) c = c & 0x80 ? (c << 1) ^ 0x31 : c << 1; } return c; }
  bool go() { t_ = h_ = NAN; w_->beginTransmission(a_); w_->write((uint8_t)0x24); w_->write((uint8_t)0x00); if (w_->endTransmission()) return false; delay(20); uint8_t b[6]; if (w_->requestFrom(a_, 6) != 6) return false; for (auto &x : b) x = w_->read(); if (crc(b) != b[2] || crc(b + 3) != b[5]) return false; t_ = -45 + 175.f * (b[0] << 8 | b[1]) / 65535; h_ = 100.f * (b[3] << 8 | b[4]) / 65535; return true; }
public: Adafruit_SHT31(TwoWire *w = &Wire) : w_(w) {} bool begin(uint8_t a = 0x44) { a_ = a; w_->begin(); w_->beginTransmission(a_); return w_->endTransmission() == 0; } float readTemperature() { go(); return t_; } float readHumidity() { go(); return h_; } bool readBoth(float *t, float *h) { bool r = go(); *t = t_; *h = h_; return r; } void heater(bool) {} };
