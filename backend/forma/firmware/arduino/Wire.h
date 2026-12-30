#pragma once
#include "Arduino.h"
class TwoWire : public Stream {
  int sda_ = SDA, scl_ = SCL, addr_ = 0, n_; bool on_ = false, held_ = false; std::vector<uint8_t> tx_, rx_; size_t at_ = 0;
  int go(int addr, size_t want) {
    std::string r = forma::ask("i2c " + std::to_string(sda_) + " " + std::to_string(scl_) + " " + std::to_string(addr) + " " + (tx_.empty() ? "-" : forma::hex(tx_.data(), tx_.size())) + " " + std::to_string(want));
    forma::spend(25 * (tx_.size() + want + 2)); tx_.clear(); held_ = false; rx_.clear(); at_ = 0;
    size_t s = r.find(' '); int e = atoi(r.c_str()); if (!e && s != std::string::npos) rx_ = forma::unhex(r.substr(s + 1)); return e; }
public:
  explicit TwoWire(int n) : n_(n) {}
  bool begin(int sda = -1, int scl = -1, uint32_t = 0) { if (sda >= 0) sda_ = sda; if (scl >= 0) scl_ = scl; on_ = true; return true; }
  bool setPins(int a, int b) { sda_ = a; scl_ = b; return true; } bool end() { on_ = false; return true; } void setClock(uint32_t) {} void setTimeOut(uint16_t) {}
  void beginTransmission(int a) { if (!on_) forma::note("wire", "Manca Wire.begin(): senza, il bus I2C non parte"); addr_ = a; tx_.clear(); }
  using Print::write;
  size_t write(uint8_t c) override { tx_.push_back(c); return 1; }
  uint8_t endTransmission(bool stop = true) { if (!on_) return 4; if (!stop) { held_ = true; return 0; } return go(addr_, 0); }
  size_t requestFrom(int a, int n, int = 1) { if (!on_) return 0; if (!held_) tx_.clear(); return go(a, n) ? 0 : rx_.size(); }
  int available() override { return (int)(rx_.size() - at_); } int read() override { return at_ < rx_.size() ? rx_[at_++] : -1; } int peek() override { return at_ < rx_.size() ? rx_[at_] : -1; }
};
extern TwoWire Wire, Wire1;
