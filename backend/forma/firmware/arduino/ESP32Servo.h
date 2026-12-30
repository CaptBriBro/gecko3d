#pragma once
#include "Arduino.h"
class Servo {
  int pin_ = -1, lo_ = 544, hi_ = 2400, us_ = 1500; double hz_ = 50;
public:
  int attach(int p, int lo = 544, int hi = 2400) { forma::pin(p, "Servo.attach"); pin_ = p; lo_ = lo; hi_ = hi; return 1; }
  void detach() { if (pin_ >= 0) forma::pwm(pin_, hz_, 0); pin_ = -1; } bool attached() { return pin_ >= 0; }
  void setPeriodHertz(int h) { hz_ = h; }
  void writeMicroseconds(int us) { us_ = us; if (pin_ < 0) { forma::note("servo", "Servo comandato prima di attach(): non si muove"); return; } forma::pwm(pin_, hz_, us * hz_ / 1e6); forma::spend(2); }
  void write(int a) { if (a >= 500) writeMicroseconds(a); else writeMicroseconds(lo_ + (hi_ - lo_) * constrain(a, 0, 180) / 180); }
  int read() { return (int)std::lround((us_ - lo_) * 180. / (hi_ - lo_)); } int readMicroseconds() { return us_; }
};
struct ESP32PWM { static void allocateTimer(int) {} };
