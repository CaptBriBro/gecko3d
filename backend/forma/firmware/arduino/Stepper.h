#pragma once
// Same calls and same coil order as the Stepper library of the Arduino IDE.
#include "Arduino.h"
class Stepper {
  int turn_, n_, pin_[5], at_ = 0; unsigned long wait_ = 0, last_ = 0;
  void coils(int k) {
    static const uint8_t two[4] = {0b01, 0b11, 0b10, 0b00}, four[4] = {0b1010, 0b0110, 0b0101, 0b1001}, five[10] = {0b01101, 0b01001, 0b01011, 0b01010, 0b11010, 0b10010, 0b10110, 0b10100, 0b10101, 0b00101};
    uint8_t m = n_ == 2 ? two[k % 4] : n_ == 4 ? four[k % 4] : five[k % 10];
    for (int i = 0; i < n_; i++) digitalWrite(pin_[i], m >> (n_ - 1 - i) & 1); }
  void init() { for (int i = 0; i < n_; i++) pinMode(pin_[i], OUTPUT); }
public:
  Stepper(int turn, int a, int b) : turn_(turn), n_(2), pin_{a, b} { init(); }
  Stepper(int turn, int a, int b, int c, int d) : turn_(turn), n_(4), pin_{a, b, c, d} { init(); }
  Stepper(int turn, int a, int b, int c, int d, int e) : turn_(turn), n_(5), pin_{a, b, c, d, e} { init(); }
  void setSpeed(long rpm) { wait_ = rpm > 0 ? 60000000UL / turn_ / rpm : 0; }
  void step(int steps) {
    int dir = steps > 0 ? 1 : -1;
    for (int left = abs(steps); left > 0; left--) {
      unsigned long gone = micros() - last_; if (gone < wait_) delayMicroseconds(wait_ - gone);
      last_ = micros(); at_ = (at_ + dir + turn_) % turn_; coils(at_); } }
  int version() { return 5; }
};
