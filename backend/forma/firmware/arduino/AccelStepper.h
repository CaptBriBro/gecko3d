#pragma once
// The calls of the AccelStepper library, with constant acceleration.
#include "Arduino.h"
class AccelStepper {
public:
  enum MotorInterfaceType { FUNCTION = 0, DRIVER = 1, FULL2WIRE = 2, FULL3WIRE = 3, FULL4WIRE = 4, HALF3WIRE = 6, HALF4WIRE = 8 };
private:
  uint8_t kind_; int pin_[4]; bool inv_[4] = {}; long at_ = 0, to_ = 0; float v_ = 0, max_ = 1, acc_ = 1; unsigned long last_ = 0, wait_ = 0; int en_ = -1; bool enInv_ = false; unsigned width_ = 1;
  void put(uint8_t m) { for (int i = 0; i < (kind_ == DRIVER || kind_ == FULL2WIRE ? 2 : 4); i++) digitalWrite(pin_[i], (m >> i & 1) ^ inv_[i]); }
  void one(bool fwd) {
    static const uint8_t full[4] = {0b0101, 0b0110, 0b1010, 0b1001}, half[8] = {0b0001, 0b0101, 0b0100, 0b0110, 0b0010, 0b1010, 0b1000, 0b1001}, two[4] = {0b10, 0b11, 0b01, 0b00};
    at_ += fwd ? 1 : -1; long k = at_;
    if (kind_ == DRIVER) { digitalWrite(pin_[1], fwd ^ inv_[1]); digitalWrite(pin_[0], !inv_[0]); delayMicroseconds(width_); digitalWrite(pin_[0], inv_[0]); }
    else if (kind_ == HALF4WIRE) put(half[k & 7]); else if (kind_ == FULL2WIRE) put(two[k & 3]); else put(full[k & 3]); }
  // speed for the next step: accelerate, hold, or brake in time for the target
  void plan() {
    long d = to_ - at_; float stop = v_ * v_ / (2 * acc_);
    if (!d && stop <= 1.5f) { v_ = 0; wait_ = 0; return; }
    float dir = d > 0 ? 1 : -1, s = v_ * dir, q = s * s - 2 * acc_, first = std::min(max_, std::sqrt(2 * acc_) * .676f);      // s: speed towards the target
    if (s < 0) s = q > first * first ? -std::sqrt(q) : first;
    else if (stop >= std::labs(d)) s = q > first * first ? std::sqrt(q) : first;
    else s = std::min(max_, s < 1e-3f ? first : std::sqrt(s * s + 2 * acc_));
    v_ = s * dir; wait_ = v_ ? (unsigned long)(1e6f / std::fabs(v_)) : 0; }
public:
  AccelStepper(uint8_t kind = FULL4WIRE, uint8_t a = 2, uint8_t b = 3, uint8_t c = 4, uint8_t d = 5, bool enable = true) : kind_(kind), pin_{a, b, c, d} { if (enable) enableOutputs(); }
  void moveTo(long p) { if (to_ != p) { to_ = p; plan(); } } void move(long d) { moveTo(at_ + d); }
  bool runSpeed() { if (!wait_) return false; unsigned long t = micros(); if (t - last_ < wait_) { delayMicroseconds(std::min(20ul, wait_ - (t - last_))); return false; } one(v_ > 0); last_ = t; return true; }
  bool run() { if (runSpeed()) plan(); return v_ != 0 || distanceToGo() != 0; }
  void setMaxSpeed(float s) { max_ = std::fabs(s); if (std::fabs(v_) > max_) plan(); } float maxSpeed() { return max_; }
  void setAcceleration(float a) { if (a) acc_ = std::fabs(a); } float acceleration() { return acc_; }
  void setSpeed(float s) { v_ = constrain(s, -max_, max_); wait_ = v_ ? (unsigned long)(1e6f / std::fabs(v_)) : 0; } float speed() { return v_; }
  long distanceToGo() { return to_ - at_; } long targetPosition() { return to_; } long currentPosition() { return at_; }
  void setCurrentPosition(long p) { at_ = to_ = p; v_ = 0; wait_ = 0; }
  void runToPosition() { while (run()) {} } void runToNewPosition(long p) { moveTo(p); runToPosition(); }
  bool runSpeedToPosition() { if (to_ == at_) return false; float s = std::fabs(v_); setSpeed(to_ > at_ ? s : -s); return runSpeed(); }
  void stop() { if (v_ != 0) { long n = (long)(v_ * v_ / (2 * acc_)) + 1; move(v_ > 0 ? n : -n); } } bool isRunning() { return v_ != 0 || to_ != at_; }
  void disableOutputs() { if (kind_ != DRIVER) put(0); if (en_ >= 0) digitalWrite(en_, LOW ^ enInv_); }
  void enableOutputs() { for (int i = 0; i < (kind_ == DRIVER || kind_ == FULL2WIRE ? 2 : 4); i++) pinMode(pin_[i], OUTPUT); if (en_ >= 0) { pinMode(en_, OUTPUT); digitalWrite(en_, HIGH ^ enInv_); } }
  void setEnablePin(uint8_t p = 0xff) { en_ = p == 0xff ? -1 : p; if (en_ >= 0) enableOutputs(); } void setMinPulseWidth(unsigned w) { width_ = w; }
  void setPinsInverted(bool dir = false, bool step = false, bool en = false) { inv_[0] = step; inv_[1] = dir; enInv_ = en; }
  void setPinsInverted(bool a, bool b, bool c, bool d, bool en) { inv_[0] = a; inv_[1] = b; inv_[2] = c; inv_[3] = d; enInv_ = en; }
};
