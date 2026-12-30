#pragma once
#include "Arduino.h"
typedef struct { float temperature, relative_humidity, light, pressure; uint32_t timestamp; int32_t sensor_id; } sensors_event_t;
typedef struct { char name[12]; int32_t version, sensor_id, type; float max_value, min_value, resolution; int32_t min_delay; } sensor_t;
class Adafruit_Sensor { public: virtual ~Adafruit_Sensor() {} virtual bool getEvent(sensors_event_t *) = 0; virtual void getSensor(sensor_t *s) { *s = {}; } };
