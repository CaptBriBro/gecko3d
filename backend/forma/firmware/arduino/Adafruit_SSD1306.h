#pragma once
#include "Adafruit_GFX.h"
#include "Wire.h"
#include "SPI.h"
#define SSD1306_BLACK 0
#define SSD1306_WHITE 1
#define SSD1306_INVERSE 2
#define BLACK SSD1306_BLACK
#define WHITE SSD1306_WHITE
#define INVERSE SSD1306_INVERSE
#define SSD1306_SWITCHCAPVCC 2
#define SSD1306_EXTERNALVCC 1
class Adafruit_SSD1306 : public Adafruit_GFX { TwoWire *w_; uint8_t a_ = 0x3C; std::vector<uint8_t> b_; bool ok_ = false; void cmds(std::initializer_list<uint8_t> c) { w_->beginTransmission(a_); w_->write((uint8_t)0); for (uint8_t x : c) w_->write(x); w_->endTransmission(); }
public: Adafruit_SSD1306(int w, int h, TwoWire *t = &Wire, int = -1, uint32_t = 400000, uint32_t = 100000) : Adafruit_GFX(w, h), w_(t), b_(w * h / 8) {}
  bool begin(uint8_t = SSD1306_SWITCHCAPVCC, uint8_t a = 0, bool = true, bool periph = true) { if (a) a_ = a; if (periph) w_->begin(); w_->beginTransmission(a_); w_->endTransmission(); std::fill(b_.begin(), b_.end(), 0); ok_ = true; cmds({0xAE, 0xD5, 0x80, 0xA8, (uint8_t)(H - 1), 0xD3, 0, 0x40, 0x8D, 0x14, 0x20, 0, 0xA1, 0xC8, 0xDA, (uint8_t)(H == 64 ? 0x12 : 0x02), 0x81, 0xCF, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0x2E, 0xAF}); return true; }
  void display() { cmds({0x22, 0, 0xFF, 0x21, 0, (uint8_t)(W - 1)}); for (size_t i = 0; i < b_.size(); i += 127) { w_->beginTransmission(a_); w_->write((uint8_t)0x40); w_->write(&b_[i], std::min<size_t>(127, b_.size() - i)); w_->endTransmission(); } } void clearDisplay() { std::fill(b_.begin(), b_.end(), 0); } void invertDisplay(bool i) { cmds({(uint8_t)(i ? 0xA7 : 0xA6)}); } void dim(bool d) { cmds({0x81, (uint8_t)(d ? 0 : 0xCF)}); } void ssd1306_command(uint8_t c) { cmds({c}); } uint8_t *getBuffer() { return b_.data(); }
  void drawPixel(int16_t x, int16_t y, uint16_t c) override { if (x < 0 || y < 0 || x >= width() || y >= height()) return; int16_t t; if (rot == 1) { t = x; x = W - 1 - y; y = t; } else if (rot == 2) { x = W - 1 - x; y = H - 1 - y; } else if (rot == 3) { t = x; x = y; y = H - 1 - t; } uint8_t &p = b_[x + (y / 8) * W], m = 1 << (y & 7); if (c == 1) p |= m; else if (c == 0) p &= ~m; else p ^= m; } };
