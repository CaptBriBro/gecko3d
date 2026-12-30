#pragma once
#include "DHT.h"
class DHT_Unified { DHT d_; struct T : Adafruit_Sensor { DHT &d; bool h; T(DHT &a, bool b) : d(a), h(b) {} bool getEvent(sensors_event_t *e) override { *e = {}; e->temperature = d.readTemperature(); e->relative_humidity = d.readHumidity(); e->timestamp = millis(); return true; } void getSensor(sensor_t *s) override { *s = {}; strcpy(s->name, "DHT"); s->min_delay = 2000000; } } t_, h_;
public: DHT_Unified(int p, int t, int = 6) : d_(p, t), t_(d_, false), h_(d_, true) {} void begin() { d_.begin(); } T &temperature() { return t_; } T &humidity() { return h_; } };
