#pragma once
// Same calls as Adafruit's library for the PCA9685, over the simulated I2C bus.
#include "Wire.h"
#define PCA9685_MODE1 0x00
#define PCA9685_MODE2 0x01
#define PCA9685_PRESCALE 0xFE
#define PCA9685_I2C_ADDRESS 0x40
#define FREQUENCY_OSCILLATOR 25000000
#define PCA9685_PRESCALE_MIN 3
#define PCA9685_PRESCALE_MAX 255
class Adafruit_PWMServoDriver {
  uint8_t a_; TwoWire *w_; uint32_t osc_ = FREQUENCY_OSCILLATOR;
  uint8_t read8(uint8_t r) { w_->beginTransmission(a_); w_->write(r); w_->endTransmission(); return w_->requestFrom(a_, 1) ? w_->read() : 0; }
  void write8(uint8_t r, uint8_t v) { w_->beginTransmission(a_); w_->write(r); w_->write(v); w_->endTransmission(); }
public:
  Adafruit_PWMServoDriver(uint8_t a = PCA9685_I2C_ADDRESS, TwoWire &w = Wire) : a_(a), w_(&w) {}
  bool begin(uint8_t prescale = 0) {
    w_->begin(); w_->beginTransmission(a_); if (w_->endTransmission()) return false;
    reset(); setOscillatorFrequency(FREQUENCY_OSCILLATOR); if (prescale) setExtClk(prescale); else setPWMFreq(1000); return true; }
  void reset() { write8(PCA9685_MODE1, 0x80); delay(10); }
  void sleep() { write8(PCA9685_MODE1, read8(PCA9685_MODE1) | 0x10); delay(5); }
  void wakeup() { write8(PCA9685_MODE1, read8(PCA9685_MODE1) & ~0x10); }
  void setExtClk(uint8_t p) { uint8_t m = (read8(PCA9685_MODE1) & ~0x80) | 0x10; write8(PCA9685_MODE1, m); write8(PCA9685_PRESCALE, p); delay(5); write8(PCA9685_MODE1, (m & ~0x10) | 0xA0); }
  void setPWMFreq(float hz) {
    hz = constrain(hz, 1.f, 3500.f); float v = osc_ / (hz * 4096.f) + .5f - 1; v = constrain(v, (float)PCA9685_PRESCALE_MIN, (float)PCA9685_PRESCALE_MAX);
    uint8_t old = read8(PCA9685_MODE1); write8(PCA9685_MODE1, (old & ~0x80) | 0x10); write8(PCA9685_PRESCALE, (uint8_t)v); write8(PCA9685_MODE1, old & ~0x10); delay(5); write8(PCA9685_MODE1, (old & ~0x10) | 0xA0); }
  void setOutputMode(bool totempole) { uint8_t m = read8(PCA9685_MODE2); write8(PCA9685_MODE2, totempole ? m | 4 : m & ~4); }
  uint16_t getPWM(uint8_t n, bool off = false) { w_->beginTransmission(a_); w_->write((uint8_t)(6 + 4 * n + (off ? 2 : 0))); w_->endTransmission(); if (w_->requestFrom(a_, 2) != 2) return 0; int lo = w_->read(); return lo | w_->read() << 8; }
  uint8_t setPWM(uint8_t n, uint16_t on, uint16_t off) { w_->beginTransmission(a_); w_->write((uint8_t)(6 + 4 * n)); w_->write((uint8_t)on); w_->write((uint8_t)(on >> 8)); w_->write((uint8_t)off); w_->write((uint8_t)(off >> 8)); return w_->endTransmission(); }
  void setPin(uint8_t n, uint16_t v, bool invert = false) { v = v > 4095 ? 4095 : v; if (invert) v = 4095 - v; if (v == 4095) setPWM(n, 4096, 0); else if (!v) setPWM(n, 0, 4096); else setPWM(n, 0, v); }
  uint8_t readPrescale() { return read8(PCA9685_PRESCALE); }
  void writeMicroseconds(uint8_t n, uint16_t us) { double step = 1e6 * (readPrescale() + 1) / osc_; setPWM(n, 0, (uint16_t)(us / step)); }
  uint32_t getOscillatorFrequency() { return osc_; } void setOscillatorFrequency(uint32_t f) { osc_ = f; }
};
