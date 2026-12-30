#pragma once
#include "OneWire.h"
#define DEVICE_DISCONNECTED_C -127
typedef uint8_t DeviceAddress[8];
class DallasTemperature { OneWire *w_; std::vector<float> t_; int bits_ = 12; bool wait_ = true; std::vector<float> all() { std::vector<float> v; for (int i = 0; i < 16; i++) { std::string r = forma::ask("ds " + std::to_string(w_->pin) + " " + std::to_string(i)); if (r == "-") break; double q = 16 >> (bits_ - 8 > 0 ? 12 - bits_ : 0); v.push_back(std::floor(atof(r.c_str()) * q + .5) / q); } return v; }
public: explicit DallasTemperature(OneWire *w) : w_(w) {} void begin() { t_ = std::vector<float>(all().size(), 85.f); } int getDeviceCount() { return all().size(); } void setResolution(int b) { bits_ = constrain(b, 9, 12); } void setResolution(const uint8_t *, int b) { setResolution(b); } int getResolution() { return bits_; } void setWaitForConversion(bool b) { wait_ = b; } int millisToWaitForConversion(int b = 12) { return b == 9 ? 94 : b == 10 ? 188 : b == 11 ? 375 : 750; }
  void requestTemperatures() { t_ = all(); if (wait_) delay(millisToWaitForConversion(bits_)); } float getTempCByIndex(int i) { return i >= 0 && i < (int)t_.size() ? t_[i] : DEVICE_DISCONNECTED_C; } float getTempFByIndex(int i) { return getTempCByIndex(i) * 1.8f + 32; }
  bool getAddress(uint8_t *a, int i) { if (i >= getDeviceCount()) return false; memset(a, 0, 8); a[0] = 0x28; a[1] = i; return true; } float getTempC(const uint8_t *a) { return getTempCByIndex(a[1]); } bool isConnected(const uint8_t *a) { return a[1] < getDeviceCount(); } };
