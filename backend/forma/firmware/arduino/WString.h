#pragma once
#include <string>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <type_traits>
class __FlashStringHelper;
#define F(x) (reinterpret_cast<const __FlashStringHelper *>(x))
#define PSTR(x) (x)
#define PROGMEM
class String {
  std::string s;
  static std::string num(unsigned long long v, int base, bool neg) {
    if (base < 2) base = 10; std::string r; do { int d = v % base; r += char(d < 10 ? '0' + d : 'a' + d - 10); v /= base; } while (v);
    if (neg) r += '-'; std::reverse(r.begin(), r.end()); return r; }
public:
  String() {}
  String(const char *c) : s(c ? c : "") {}
  String(const char *c, unsigned n) : s(c ? std::string(c, n) : "") {}
  String(const __FlashStringHelper *c) : s(reinterpret_cast<const char *>(c)) {}
  String(const std::string &c) : s(c) {}
  explicit String(char c) : s(1, c) {}
  template <class T, class = typename std::enable_if<std::is_integral<T>::value && !std::is_same<T, char>::value>::type>
  explicit String(T v, unsigned char base = 10) { bool n = std::is_signed<T>::value && v < 0 && base == 10; s = num(n ? 0ull - (unsigned long long)(long long)v : (unsigned long long)(typename std::make_unsigned<typename std::conditional<std::is_same<T, bool>::value, int, T>::type>::type)v, base, n); }
  explicit String(float v, unsigned d = 2) : String((double)v, d) {}
  explicit String(double v, unsigned d = 2) { char b[400]; snprintf(b, sizeof b, "%.*f", (int)d, v); s = b; }
  unsigned length() const { return s.size(); }
  bool isEmpty() const { return s.empty(); }
  const char *c_str() const { return s.c_str(); }
  const char *begin() const { return s.c_str(); }
  const char *end() const { return s.c_str() + s.size(); }
  char *begin() { return &s[0]; }
  char *end() { return &s[0] + s.size(); }
  void clear() { s.clear(); }
  bool reserve(unsigned n) { s.reserve(n); return true; }
  char charAt(unsigned i) const { return i < s.size() ? s[i] : 0; }
  void setCharAt(unsigned i, char c) { if (i < s.size()) s[i] = c; }
  char operator[](unsigned i) const { return charAt(i); }
  char &operator[](unsigned i) { static char z; if (i >= s.size()) { z = 0; return z; } return s[i]; }
  template <class T> String &operator+=(const T &v) { concat(v); return *this; }
  bool concat(const String &o) { s += o.s; return true; }
  bool concat(const char *c) { if (c) s += c; return true; }
  bool concat(const char *c, unsigned n) { s.append(c, n); return true; }
  bool concat(const __FlashStringHelper *c) { s += reinterpret_cast<const char *>(c); return true; }
  bool concat(char c) { s += c; return true; }
  template <class T, class = typename std::enable_if<std::is_arithmetic<T>::value>::type> bool concat(T v) { s += String(v).s; return true; }
  friend String operator+(const String &a, const String &b) { return String(a.s + b.s); }
  friend String operator+(const String &a, const char *b) { return String(a.s + (b ? b : "")); }
  friend String operator+(const char *a, const String &b) { return String(std::string(a ? a : "") + b.s); }
  friend String operator+(const String &a, const __FlashStringHelper *b) { return a + reinterpret_cast<const char *>(b); }
  friend String operator+(const String &a, char b) { return String(a.s + b); }
  template <class T, class = typename std::enable_if<std::is_arithmetic<T>::value && !std::is_same<T, char>::value>::type>
  friend String operator+(const String &a, T b) { return a + String(b); }
  bool equals(const String &o) const { return s == o.s; }
  bool equalsIgnoreCase(const String &o) const { return s.size() == o.s.size() && strcasecmp(s.c_str(), o.s.c_str()) == 0; }
  int compareTo(const String &o) const { return s.compare(o.s); }
  bool operator==(const String &o) const { return s == o.s; }
  bool operator==(const char *o) const { return s == (o ? o : ""); }
  bool operator!=(const String &o) const { return s != o.s; }
  bool operator!=(const char *o) const { return !(*this == o); }
  bool operator<(const String &o) const { return s < o.s; }
  bool operator>(const String &o) const { return s > o.s; }
  explicit operator bool() const { return true; }
  bool startsWith(const String &p, unsigned off = 0) const { return s.compare(std::min<size_t>(off, s.size()), p.s.size(), p.s) == 0; }
  bool endsWith(const String &p) const { return s.size() >= p.s.size() && s.compare(s.size() - p.s.size(), p.s.size(), p.s) == 0; }
  int indexOf(char c, unsigned from = 0) const { auto i = s.find(c, from); return i == std::string::npos ? -1 : (int)i; }
  int indexOf(const String &c, unsigned from = 0) const { auto i = s.find(c.s, from); return i == std::string::npos ? -1 : (int)i; }
  int lastIndexOf(char c) const { auto i = s.rfind(c); return i == std::string::npos ? -1 : (int)i; }
  int lastIndexOf(const String &c) const { auto i = s.rfind(c.s); return i == std::string::npos ? -1 : (int)i; }
  String substring(unsigned a) const { return a >= s.size() ? String() : String(s.substr(a)); }
  String substring(unsigned a, unsigned b) const { if (a > b) std::swap(a, b); return a >= s.size() ? String() : String(s.substr(a, b - a)); }
  void replace(const String &a, const String &b) { if (a.s.empty()) return; size_t i = 0; while ((i = s.find(a.s, i)) != std::string::npos) { s.replace(i, a.s.size(), b.s); i += b.s.size(); } }
  void replace(char a, char b) { for (auto &c : s) if (c == a) c = b; }
  void remove(unsigned i) { if (i < s.size()) s.erase(i); }
  void remove(unsigned i, unsigned n) { if (i < s.size()) s.erase(i, n); }
  void toLowerCase() { for (auto &c : s) c = tolower(c); }
  void toUpperCase() { for (auto &c : s) c = toupper(c); }
  void trim() { size_t a = 0, b = s.size(); while (a < b && isspace((unsigned char)s[a])) a++; while (b > a && isspace((unsigned char)s[b - 1])) b--; s = s.substr(a, b - a); }
  long toInt() const { return atol(s.c_str()); }
  float toFloat() const { return atof(s.c_str()); }
  double toDouble() const { return atof(s.c_str()); }
  void toCharArray(char *b, unsigned n, unsigned i = 0) const { if (!n) return; std::string t = i < s.size() ? s.substr(i, n - 1) : ""; memcpy(b, t.c_str(), t.size() + 1); }
  void getBytes(uint8_t *b, unsigned n, unsigned i = 0) const { toCharArray((char *)b, n, i); }
};
class StringSumHelper : public String { public: using String::String; };
extern const String emptyString;
