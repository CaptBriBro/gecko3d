#pragma once
#include "Arduino.h"
#define NEO_RGB 0x06
#define NEO_GRB 0x52
#define NEO_BRG 0x58
#define NEO_RGBW 0xC6
#define NEO_GRBW 0xD2
#define NEO_KHZ800 0x0000
#define NEO_KHZ400 0x0100
typedef uint16_t neoPixelType;
class Adafruit_NeoPixel {
  std::vector<uint32_t> px_; int pin_, type_; uint8_t br_ = 255; bool on_ = false;
public:
  Adafruit_NeoPixel(uint16_t n = 0, int pin = 6, neoPixelType t = NEO_GRB) : px_(n), pin_(pin), type_(t & 0xff) {}
  void begin() { on_ = true; pinMode(pin_, OUTPUT); } void setPin(int p) { pin_ = p; } void updateLength(uint16_t n) { px_.assign(n, 0); } void updateType(neoPixelType t) { type_ = t & 0xff; }
  uint16_t numPixels() const { return px_.size(); } void clear() { std::fill(px_.begin(), px_.end(), 0); } bool canShow() { return true; } int16_t getPin() const { return pin_; }
  void setBrightness(uint8_t b) { br_ = b; } uint8_t getBrightness() const { return br_; }
  void setPixelColor(uint16_t i, uint32_t c) { if (i < px_.size()) px_[i] = c; }
  void setPixelColor(uint16_t i, uint8_t r, uint8_t g, uint8_t b, uint8_t w = 0) { setPixelColor(i, Color(r, g, b, w)); }
  uint32_t getPixelColor(uint16_t i) const { return i < px_.size() ? px_[i] : 0; }
  void fill(uint32_t c = 0, uint16_t f = 0, uint16_t n = 0) { for (size_t i = f; i < (n ? std::min<size_t>(px_.size(), f + n) : px_.size()); i++) px_[i] = c; }
  static uint32_t Color(uint8_t r, uint8_t g, uint8_t b, uint8_t w = 0) { return (uint32_t(w) << 24) | (uint32_t(r) << 16) | (uint32_t(g) << 8) | b; }
  static uint32_t ColorHSV(uint16_t h, uint8_t s = 255, uint8_t v = 255) {
    double x = h / 65536. * 6; int k = (int)x; double f = x - k; auto c = [&](double a) { return (uint8_t)std::lround(((a * 255 * s / 255.) + (255 - s)) * v / 255.); };
    double r = 0, g = 0, b = 0; switch (k) { case 0: r = 1; g = f; break; case 1: r = 1 - f; g = 1; break; case 2: g = 1; b = f; break; case 3: g = 1 - f; b = 1; break; case 4: r = f; b = 1; break; default: r = 1; b = 1 - f; } return Color(c(r), c(g), c(b)); }
  static uint8_t gamma8(uint8_t x) { return (uint8_t)std::lround(std::pow(x / 255., 2.6) * 255); }
  static uint32_t gamma32(uint32_t c) { return Color(gamma8(c >> 16), gamma8(c >> 8), gamma8(c), gamma8(c >> 24)); }
  static uint8_t sine8(uint8_t x) { return (uint8_t)std::lround(127.5 + 127.5 * std::sin(x / 256. * TWO_PI)); }
  void rainbow(uint16_t first = 0, int8_t reps = 1, uint8_t s = 255, uint8_t v = 255, bool g = true) { for (size_t i = 0; i < px_.size(); i++) { uint32_t c = ColorHSV(first + i * reps * 65536 / px_.size(), s, v); px_[i] = g ? gamma32(c) : c; } }
  void show() { if (!on_) { forma::note("neopixel", "Manca strip.begin(): la striscia resta spenta"); return; }
    std::vector<uint8_t> d; bool w = type_ == NEO_RGBW || type_ == NEO_GRBW;
    for (uint32_t c : px_) { uint8_t r = (c >> 16 & 255) * br_ / 255, g = (c >> 8 & 255) * br_ / 255, b = (c & 255) * br_ / 255; if (type_ == NEO_RGB || type_ == NEO_RGBW) d.insert(d.end(), {r, g, b}); else if (type_ == NEO_BRG) d.insert(d.end(), {b, r, g}); else d.insert(d.end(), {g, r, b}); if (w) d.push_back((c >> 24) * br_ / 255); }
    forma::pin(pin_, "NeoPixel"); forma::event("X %llu %d %s", (unsigned long long)forma::now(), pin_, d.empty() ? "-" : forma::hex(d.data(), d.size()).c_str()); forma::spend(10 * d.size() + 300); }
};
