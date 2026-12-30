#pragma once
#include "Wire.h"
class BH1750 { uint8_t a_; TwoWire *w_ = &Wire; uint8_t m_ = 0x10;
public: enum Mode { UNCONFIGURED = 0, CONTINUOUS_HIGH_RES_MODE = 0x10, CONTINUOUS_HIGH_RES_MODE_2 = 0x11, CONTINUOUS_LOW_RES_MODE = 0x13, ONE_TIME_HIGH_RES_MODE = 0x20, ONE_TIME_HIGH_RES_MODE_2 = 0x21, ONE_TIME_LOW_RES_MODE = 0x23 };
  BH1750(uint8_t a = 0x23) : a_(a) {} bool begin(Mode m = CONTINUOUS_HIGH_RES_MODE, uint8_t a = 0, TwoWire *w = nullptr) { if (a) a_ = a; if (w) w_ = w; return configure(m); }
  bool configure(Mode m) { m_ = m; w_->beginTransmission(a_); w_->write((uint8_t)1); if (w_->endTransmission()) return false; w_->beginTransmission(a_); w_->write((uint8_t)m); return w_->endTransmission() == 0; } bool measurementReady(bool = false) { return true; }
  float readLightLevel() { if (w_->requestFrom(a_, 2) != 2) return -1; int hi = w_->read(); float v = (hi << 8 | w_->read()) / 1.2f; return m_ == 0x11 || m_ == 0x21 ? v / 2 : v; } };
