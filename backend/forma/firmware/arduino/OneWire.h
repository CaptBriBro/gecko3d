#pragma once
#include "Arduino.h"
class OneWire { public: int pin; explicit OneWire(int p) : pin(p) {} void begin(int p) { pin = p; } bool reset() { return forma::ask("ds " + std::to_string(pin) + " 0") != "-"; }
  void write(uint8_t, uint8_t = 0) { forma::note("onewire", "OneWire diretto non simulato: usa la libreria DallasTemperature"); } uint8_t read() { return 0xff; } void reset_search() {} bool search(uint8_t *) { return false; } };
