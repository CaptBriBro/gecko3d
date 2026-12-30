#pragma once
#include "WString.h"
#include <cstdarg>
#include <vector>
#define DEC 10
#define HEX 16
#define OCT 8
#define BIN 2
class Print;
class Printable { public: virtual ~Printable() {} virtual size_t printTo(Print &p) const = 0; };
class Print {
public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  virtual size_t write(const uint8_t *b, size_t n) { for (size_t i = 0; i < n; i++) write(b[i]); return n; }
  size_t write(const char *s) { return s ? write((const uint8_t *)s, strlen(s)) : 0; }
  size_t write(const char *s, size_t n) { return write((const uint8_t *)s, n); }
  size_t print(const char *s) { return write(s); }
  size_t print(const String &s) { return write(s.c_str(), s.length()); }
  size_t print(const std::string &s) { return write(s.data(), s.size()); }
  size_t print(const __FlashStringHelper *s) { return write(reinterpret_cast<const char *>(s)); }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(const Printable &p) { return p.printTo(*this); }
  template <class T, class = typename std::enable_if<std::is_arithmetic<T>::value>::type> size_t print(T v) { return print(String(v)); }
  template <class T, class = typename std::enable_if<std::is_arithmetic<T>::value>::type> size_t print(T v, int f) { return print(String(v, (unsigned char)f)); }
  size_t println() { return write("\r\n"); }
  template <class T> size_t println(const T &v) { return print(v) + println(); }
  template <class T> size_t println(const T &v, int f) { return print(v, f) + println(); }
  size_t printf(const char *f, ...) __attribute__((format(printf, 2, 3))) {
    va_list a; va_start(a, f); int n = vsnprintf(nullptr, 0, f, a); va_end(a); if (n < 0) return 0;
    std::vector<char> b(n + 1); va_start(a, f); vsnprintf(b.data(), n + 1, f, a); va_end(a); return write((const uint8_t *)b.data(), n); }
  virtual void flush() {}
};
class Stream : public Print {
protected: unsigned long timeout_ = 1000;
public:
  virtual int available() = 0; virtual int read() = 0; virtual int peek() = 0;
  void setTimeout(unsigned long t) { timeout_ = t; }
  int timedRead();
  size_t readBytes(char *b, size_t n) { size_t i = 0; for (; i < n; i++) { int c = timedRead(); if (c < 0) break; b[i] = c; } return i; }
  size_t readBytes(uint8_t *b, size_t n) { return readBytes((char *)b, n); }
  size_t readBytesUntil(char e, char *b, size_t n) { size_t i = 0; for (; i < n; i++) { int c = timedRead(); if (c < 0 || c == e) break; b[i] = c; } return i; }
  String readString() { String s; int c; while ((c = timedRead()) >= 0) s += (char)c; return s; }
  String readStringUntil(char e) { String s; int c; while ((c = timedRead()) >= 0 && c != e) s += (char)c; return s; }
  long parseInt() { String s = number(false); return s.toInt(); }
  float parseFloat() { String s = number(true); return s.toFloat(); }
private:
  String number(bool dot) { String s; int c; while ((c = peek_()) >= 0 && !isdigit(c) && c != '-') read(); while ((c = peek_()) >= 0 && (isdigit(c) || c == '-' || (dot && c == '.'))) s += (char)read(); return s; }
  int peek_();
};
