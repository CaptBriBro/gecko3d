#pragma once
#include "Arduino.h"
#define SPI_MODE0 0
struct SPISettings { SPISettings(uint32_t = 0, int = 0, int = 0) {} };
class SPIClass { public: void begin(int = -1, int = -1, int = -1, int = -1) { forma::note("spi", "I componenti SPI non sono simulati: le letture valgono 0"); } void end() {} void beginTransaction(SPISettings) {} void endTransaction() {} uint8_t transfer(uint8_t) { forma::spend(1); return 0; } };
extern SPIClass SPI;
