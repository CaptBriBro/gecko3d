// Subset of FastLED: colours, helpers and WS281x output. Palettes are close to the originals, not byte-identical.
#pragma once
#include "Arduino.h"
#define FASTLED_VERSION 3009000
typedef uint8_t fract8;
inline uint8_t scale8(uint8_t i, uint8_t s) { return (uint16_t(i) * (1 + s)) >> 8; }
inline uint8_t scale8_video(uint8_t i, uint8_t s) { return (uint16_t(i) * s >> 8) + ((i && s) ? 1 : 0); }
inline uint8_t qadd8(uint8_t a, uint8_t b) { int t = a + b; return t > 255 ? 255 : t; }
inline uint8_t qsub8(uint8_t a, uint8_t b) { return a > b ? a - b : 0; }
inline uint8_t sin8(uint8_t x) { return (uint8_t)std::lround(127.5 + 127.5 * std::sin(x / 256. * TWO_PI)); }
inline uint8_t cos8(uint8_t x) { return sin8(x + 64); }
inline int16_t sin16(uint16_t x) { return (int16_t)std::lround(32645 * std::sin(x / 65536. * TWO_PI)); }
inline uint8_t triwave8(uint8_t i) { if (i & 128) i = 255 - i; return i << 1; }
inline uint8_t ease8InOutQuad(uint8_t i) { double x = i / 255.; x = x < .5 ? 2 * x * x : 1 - 2 * (1 - x) * (1 - x); return (uint8_t)std::lround(x * 255); }
inline uint8_t random8() { return (uint8_t)esp_random(); } inline uint8_t random8(uint8_t n) { return n ? esp_random() % n : 0; } inline uint8_t random8(uint8_t a, uint8_t b) { return a + random8(b - a); }
inline uint16_t random16() { return (uint16_t)esp_random(); } inline uint16_t random16(uint16_t n) { return n ? esp_random() % n : 0; }
inline uint8_t beat8(uint16_t bpm, uint32_t base = 0) { return (uint8_t)((millis() - base) * bpm * 256 / 60000); }
inline uint8_t beatsin8(uint16_t bpm, uint8_t lo = 0, uint8_t hi = 255, uint32_t base = 0, uint8_t ph = 0) { return lo + scale8(sin8(beat8(bpm, base) + ph), hi - lo); }
inline uint16_t beatsin16(uint16_t bpm, uint16_t lo = 0, uint16_t hi = 65535, uint32_t = 0, uint16_t ph = 0) { double s = .5 + .5 * std::sin(TWO_PI * (millis() * (double)bpm / 60000 + ph / 65536.)); return lo + (uint16_t)std::lround(s * (hi - lo)); }
struct CHSV { uint8_t h = 0, s = 0, v = 0; uint8_t &hue = h, &sat = s, &val = v; CHSV() {} CHSV(uint8_t a, uint8_t b, uint8_t c) : h(a), s(b), v(c) {} CHSV(const CHSV &o) : h(o.h), s(o.s), v(o.v) {} CHSV &operator=(const CHSV &o) { h = o.h; s = o.s; v = o.v; return *this; } };
struct CRGB {
  union { struct { uint8_t r, g, b; }; struct { uint8_t red, green, blue; }; uint8_t raw[3]; };
  enum HTMLColorCode { Black = 0, White = 0xFFFFFF, Red = 0xFF0000, Green = 0x008000, Lime = 0x00FF00, Blue = 0x0000FF, Yellow = 0xFFFF00, Cyan = 0x00FFFF, Aqua = 0x00FFFF, Magenta = 0xFF00FF, Orange = 0xFFA500, DarkOrange = 0xFF8C00, OrangeRed = 0xFF4500, Purple = 0x800080, Violet = 0xEE82EE, Pink = 0xFFC0CB, HotPink = 0xFF69B4, DeepPink = 0xFF1493, Gold = 0xFFD700, Brown = 0xA52A2A, Teal = 0x008080, Navy = 0x000080, SkyBlue = 0x87CEEB, DeepSkyBlue = 0x00BFFF, Turquoise = 0x40E0D0, ForestGreen = 0x228B22, SeaGreen = 0x2E8B57, Indigo = 0x4B0082, Gray = 0x808080, Grey = 0x808080, Maroon = 0x800000, Olive = 0x808000, Amber = 0xFFBF00, WarmWhite = 0xFDF5E6, FairyLight = 0xFFE42D };
  CRGB() : r(0), g(0), b(0) {} CRGB(uint8_t a, uint8_t c, uint8_t d) : r(a), g(c), b(d) {} CRGB(uint32_t c) : r(c >> 16), g(c >> 8), b(c) {} CRGB(HTMLColorCode c) : CRGB((uint32_t)c) {} CRGB(int c) : CRGB((uint32_t)c) {}
  CRGB(const CHSV &c) { uint32_t v = rainbow(c); r = v >> 16; g = v >> 8; b = v; }
  static uint32_t rainbow(const CHSV &c) {        // eight equal steps, wide yellow, like hsv2rgb_rainbow
    static const uint8_t K[9][3] = {{255, 0, 0}, {171, 85, 0}, {171, 170, 0}, {0, 255, 0}, {0, 171, 85}, {0, 0, 255}, {85, 0, 171}, {171, 0, 85}, {255, 0, 0}};
    int k = c.h >> 5, f = (c.h & 31) * 8; uint32_t o = 0; for (int i = 0; i < 3; i++) { double x = K[k][i] + (K[k + 1][i] - K[k][i]) * f / 256.; x = x * c.s / 255 + (255 - c.s); x = x * c.v / 255; o = o << 8 | (uint8_t)std::lround(x); } return o; }
  CRGB &setRGB(uint8_t a, uint8_t c, uint8_t d) { r = a; g = c; b = d; return *this; } CRGB &setHSV(uint8_t h, uint8_t s, uint8_t v) { return *this = CRGB(CHSV(h, s, v)); } CRGB &setHue(uint8_t h) { return setHSV(h, 255, 255); }
  uint8_t &operator[](int i) { return raw[i]; }
  CRGB &nscale8(uint8_t s) { r = scale8(r, s); g = scale8(g, s); b = scale8(b, s); return *this; } CRGB &nscale8_video(uint8_t s) { r = scale8_video(r, s); g = scale8_video(g, s); b = scale8_video(b, s); return *this; } CRGB &fadeToBlackBy(uint8_t f) { return nscale8(255 - f); } CRGB &fadeLightBy(uint8_t f) { return nscale8_video(255 - f); }
  CRGB &operator+=(const CRGB &o) { r = qadd8(r, o.r); g = qadd8(g, o.g); b = qadd8(b, o.b); return *this; } CRGB &operator-=(const CRGB &o) { r = qsub8(r, o.r); g = qsub8(g, o.g); b = qsub8(b, o.b); return *this; } CRGB &operator|=(const CRGB &o) { r = std::max(r, o.r); g = std::max(g, o.g); b = std::max(b, o.b); return *this; } CRGB &operator%=(uint8_t s) { return nscale8_video(s); }
  bool operator==(const CRGB &o) const { return r == o.r && g == o.g && b == o.b; } bool operator!=(const CRGB &o) const { return !(*this == o); } explicit operator bool() const { return r || g || b; } uint8_t getLuma() const { return (r * 54 + g * 183 + b * 18) >> 8; }
};
inline CRGB operator+(CRGB a, const CRGB &b) { return a += b; } inline CRGB operator%(CRGB a, uint8_t s) { return a.nscale8_video(s); }
inline CRGB blend(const CRGB &a, const CRGB &b, uint8_t f) { return CRGB(uint8_t(a.r + (b.r - a.r) * f / 255), uint8_t(a.g + (b.g - a.g) * f / 255), uint8_t(a.b + (b.b - a.b) * f / 255)); }
inline void fill_solid(CRGB *l, int n, const CRGB &c) { for (int i = 0; i < n; i++) l[i] = c; }
inline void fill_rainbow(CRGB *l, int n, uint8_t h, uint8_t d = 5) { for (int i = 0; i < n; i++, h += d) l[i] = CHSV(h, 240, 255); }
inline void fill_gradient_RGB(CRGB *l, int n, const CRGB &a, const CRGB &b) { for (int i = 0; i < n; i++) l[i] = blend(a, b, n > 1 ? i * 255 / (n - 1) : 0); }
inline void fadeToBlackBy(CRGB *l, int n, uint8_t f) { for (int i = 0; i < n; i++) l[i].fadeToBlackBy(f); } inline void nscale8(CRGB *l, int n, uint8_t s) { for (int i = 0; i < n; i++) l[i].nscale8(s); }
inline void blur1d(CRGB *l, int n, uint8_t a) { CRGB c; for (int i = 0; i < n; i++) { CRGB cur = l[i], p = cur; p.nscale8(a >> 1); cur.nscale8(255 - a); cur += c; if (i) l[i - 1] += p; l[i] = cur; c = p; } }
inline CRGB HeatColor(uint8_t t) { uint8_t x = scale8_video(t, 191), h = (x & 63) << 2; return x & 128 ? CRGB(255, 255, h) : x & 64 ? CRGB(255, h, 0) : CRGB(h, 0, 0); }
struct CRGBPalette16 { CRGB e[16]; CRGBPalette16() {} CRGBPalette16(const CRGB &a) { fill_solid(e, 16, a); } CRGBPalette16(const CRGB &a, const CRGB &b) { fill_gradient_RGB(e, 16, a, b); } CRGBPalette16(const CRGB &a, const CRGB &b, const CRGB &c) { fill_gradient_RGB(e, 8, a, b); fill_gradient_RGB(e + 8, 8, b, c); } CRGBPalette16(const CRGB &a, const CRGB &b, const CRGB &c, const CRGB &d) { const CRGB k[4] = {a, b, c, d}; for (int i = 0; i < 16; i++) { int j = i / 5; e[i] = j >= 3 ? d : blend(k[j], k[j + 1], (i % 5) * 51); } } CRGB &operator[](int i) { return e[i & 15]; } };
typedef enum { NOBLEND = 0, LINEARBLEND = 1 } TBlendType;
inline CRGB ColorFromPalette(const CRGBPalette16 &p, uint8_t i, uint8_t b = 255, TBlendType t = LINEARBLEND) { int k = i >> 4, f = (i & 15) << 4; CRGB c = t && f ? blend(p.e[k], p.e[(k + 1) & 15], f) : p.e[k]; return b == 255 ? c : c.nscale8_video(b); }
inline CRGBPalette16 forma_rainbow() { CRGBPalette16 p; fill_rainbow(p.e, 16, 0, 16); return p; }
static const CRGBPalette16 RainbowColors_p = forma_rainbow(), HeatColors_p(CRGB(0, 0, 0), CRGB(255, 0, 0), CRGB(255, 255, 0), CRGB(255, 255, 255)), LavaColors_p(CRGB(0, 0, 0), CRGB(139, 0, 0), CRGB(255, 165, 0)), OceanColors_p(CRGB(0, 0, 128), CRGB(0, 0, 205), CRGB(46, 139, 87), CRGB(135, 206, 250)), ForestColors_p(CRGB(0, 100, 0), CRGB(34, 139, 34), CRGB(107, 142, 35), CRGB(154, 205, 50)), PartyColors_p(CRGB(85, 0, 171), CRGB(181, 0, 75), CRGB(171, 119, 0), CRGB(0, 85, 171)), CloudColors_p(CRGB(0, 0, 255), CRGB(135, 206, 235), CRGB(255, 255, 255), CRGB(0, 0, 139));
enum EOrder { RGB = 0012, RBG = 0021, GRB = 0102, GBR = 0120, BRG = 0201, BGR = 0210 };
template <int P, EOrder O> struct WS2812B { static const int pin = P; static const EOrder order = O; }; template <int P, EOrder O> struct WS2812 : WS2812B<P, O> {}; template <int P, EOrder O> struct WS2811 : WS2812B<P, O> {}; template <int P, EOrder O> struct WS2813 : WS2812B<P, O> {}; template <int P, EOrder O> struct SK6812 : WS2812B<P, O> {}; template <int P, EOrder O = GRB> struct NEOPIXEL : WS2812B<P, GRB> {};
enum { TypicalLEDStrip = 0xFFB0F0, TypicalSMD5050 = 0xFFB0F0, UncorrectedColor = 0xFFFFFF, DirectSunlight = 0xFFFFFF, Tungsten40W = 0xFFC58F };
class CLEDController { public: CRGB *l; int n, pin; EOrder o; CLEDController &setCorrection(uint32_t) { return *this; } CLEDController &setTemperature(uint32_t) { return *this; } CLEDController &setDither(uint8_t = 1) { return *this; } };
class CFastLED { std::vector<CLEDController *> c_; uint8_t br_ = 255; uint32_t limit_ = 0;
  CLEDController &add(CRGB *l, int n, int pin, EOrder o) { pinMode(pin, OUTPUT); c_.push_back(new CLEDController{l, n, pin, o}); return *c_.back(); }
public:
  template <template <int, EOrder> class T, int P, EOrder O> CLEDController &addLeds(CRGB *l, int n, int = 0) { return add(l, n, T<P, O>::pin, T<P, O>::order); }
  template <template <int, EOrder> class T, int P> CLEDController &addLeds(CRGB *l, int n, int = 0) { return add(l, n, P, GRB); }
  void setBrightness(uint8_t b) { br_ = b; } uint8_t getBrightness() { return br_; } void setMaxPowerInVoltsAndMilliamps(uint8_t v, uint32_t ma) { limit_ = v * ma; } void setCorrection(uint32_t) {} void setTemperature(uint32_t) {} void setDither(uint8_t = 1) {} uint16_t getFPS() { return 60; } int size() { return c_.empty() ? 0 : c_[0]->n; } CLEDController &operator[](int i) { return *c_[i]; }
  void clear(bool w = false) { for (auto c : c_) fill_solid(c->l, c->n, CRGB()); if (w) show(); } void clearData() { clear(); }
  void show(uint8_t b) { uint8_t k = br_; br_ = b; show(); br_ = k; } void showColor(const CRGB &x) { for (auto c : c_) fill_solid(c->l, c->n, x); show(); }
  void show() { double mw = 0; for (auto c : c_) for (int i = 0; i < c->n; i++) mw += 5 + (c->l[i].r * 80 + c->l[i].g * 55 + c->l[i].b * 75) / 255. * br_ / 255; uint8_t br = limit_ && mw > limit_ ? br_ * limit_ / mw : br_;
    for (auto c : c_) { std::vector<uint8_t> d; for (int i = 0; i < c->n; i++) for (int s = 6; s >= 0; s -= 3) d.push_back(scale8_video(c->l[i].raw[(c->o >> s) & 3], br)); forma::event("X %llu %d %s", (unsigned long long)forma::now(), c->pin, d.empty() ? "-" : forma::hex(d.data(), d.size()).c_str()); forma::spend(10 * d.size() + 300); } }
  void delay(unsigned long ms) { uint64_t e = forma::now() + ms * 1000ull; do { show(); forma::sleep_us(1000); } while (forma::now() < e); }
};
extern CFastLED FastLED;
#define FORMA_CAT2(a, b) a##b
#define FORMA_CAT(a, b) FORMA_CAT2(a, b)
#define EVERY_N_MILLISECONDS_I(n, N) static uint32_t n = millis(); if (millis() - n >= (uint32_t)(N) && ((n = millis()), true))
#define EVERY_N_MILLISECONDS(N) EVERY_N_MILLISECONDS_I(FORMA_CAT(every_, __COUNTER__), N)
#define EVERY_N_MILLIS EVERY_N_MILLISECONDS
#define EVERY_N_SECONDS(N) EVERY_N_MILLISECONDS((N) * 1000)
