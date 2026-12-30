#pragma once
#include "Arduino.h"
#define UPDATE_SIZE_UNKNOWN 0xFFFFFFFF
#define U_FLASH 0
#define U_SPIFFS 100
class UpdateClass { public: bool begin(size_t = UPDATE_SIZE_UNKNOWN, int = U_FLASH, int = -1, uint8_t = 0, const char * = nullptr) { forma::note("ota", "L'aggiornamento del programma via rete non viene simulato: risulta sempre rifiutato"); return false; } size_t write(uint8_t *, size_t) { return 0; } bool end(bool = false) { return false; } void abort() {} bool hasError() { return true; } uint8_t getError() { return 1; } const char *errorString() { return "non simulato"; } void printError(Print &p) { p.println(errorString()); } bool isFinished() { return false; } bool isRunning() { return false; } size_t progress() { return 0; } size_t size() { return 0; } bool setMD5(const char *) { return true; } template <class F> UpdateClass &onProgress(F) { return *this; } };
extern UpdateClass Update;
