#pragma once
#include "Arduino.h"
class StreamString : public Stream, public String { public: using Print::write; size_t write(uint8_t c) override { concat((char)c); return 1; } int available() override { return length(); } int read() override { if (!length()) return -1; int c = (uint8_t)charAt(0); String::remove(0, 1); return c; } int peek() override { return length() ? (uint8_t)charAt(0) : -1; } };
