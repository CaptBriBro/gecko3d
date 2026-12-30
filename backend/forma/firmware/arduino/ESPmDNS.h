#pragma once
#include "WiFi.h"
class MDNSResponder { public: bool begin(const char *) { return true; } bool begin(const String &) { return true; } void end() {} bool addService(const char *, const char *, uint16_t) { return true; } void addServiceTxt(const char *, const char *, const char *, const char *) {} void update() {} };
static MDNSResponder MDNS;
