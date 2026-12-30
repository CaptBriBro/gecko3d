// The few ESP-IDF and FreeRTOS calls sketches use most.
#pragma once
#include <cstdint>
#include <ctime>
#include <deque>
#include <vector>
#include "forma_rt.h"
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1
#define ESP_ERROR_CHECK(x) do { esp_err_t e_ = (x); if (e_ != ESP_OK) forma::fatal("ESP_ERROR_CHECK fallito: " #x); } while (0)
#define ESP_LOGE(t, f, ...) Serial.printf("E (%lu) %s: " f "\n", millis(), t, ##__VA_ARGS__)
#define ESP_LOGW(t, f, ...) Serial.printf("W (%lu) %s: " f "\n", millis(), t, ##__VA_ARGS__)
#define ESP_LOGI(t, f, ...) Serial.printf("I (%lu) %s: " f "\n", millis(), t, ##__VA_ARGS__)
#define ESP_LOGD(t, f, ...)
#define log_e(f, ...) Serial.printf("[E] " f "\n", ##__VA_ARGS__)
#define log_w(f, ...) Serial.printf("[W] " f "\n", ##__VA_ARGS__)
#define log_i(f, ...) Serial.printf("[I] " f "\n", ##__VA_ARGS__)
#define log_d(f, ...)
uint32_t esp_random();
inline void esp_fill_random(void *b, size_t n) { uint8_t *p = (uint8_t *)b; while (n--) *p++ = (uint8_t)esp_random(); }
inline int64_t esp_timer_get_time() { forma::spend(1); return (int64_t)forma::now(); }
[[noreturn]] inline void esp_restart() { forma::restart("riavvio chiesto dal programma"); }
typedef enum { ESP_RST_UNKNOWN, ESP_RST_POWERON, ESP_RST_EXT, ESP_RST_SW, ESP_RST_PANIC, ESP_RST_DEEPSLEEP = 8 } esp_reset_reason_t;
inline esp_reset_reason_t esp_reset_reason() { return ESP_RST_POWERON; }
inline uint32_t esp_get_free_heap_size() { return 280000; }
esp_err_t esp_sleep_enable_timer_wakeup(uint64_t us); [[noreturn]] void esp_deep_sleep_start(); esp_err_t esp_light_sleep_start();
typedef void *TaskHandle_t; typedef void (*TaskFunction_t)(void *); typedef int BaseType_t; typedef unsigned UBaseType_t; typedef uint32_t TickType_t;
#define pdMS_TO_TICKS(ms) ((TickType_t)(ms))
#define portTICK_PERIOD_MS 1
#define portMAX_DELAY 0xffffffffu
#define configTICK_RATE_HZ 1000
#define pdTRUE 1
#define pdFALSE 0
#define pdPASS 1
#define pdFAIL 0
#define tskNO_AFFINITY 0x7fffffff
typedef int portMUX_TYPE;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(m)
#define portEXIT_CRITICAL(m)
#define portENTER_CRITICAL_ISR(m)
#define portEXIT_CRITICAL_ISR(m)
#define portYIELD_FROM_ISR(...)
inline BaseType_t xTaskCreatePinnedToCore(TaskFunction_t f, const char *n, uint32_t, void *arg, UBaseType_t, TaskHandle_t *h, BaseType_t) {
  int id = forma::spawn([f, arg] { f(arg); }, n); if (h) *h = (void *)(intptr_t)id; return id ? pdPASS : pdFAIL; }
inline BaseType_t xTaskCreate(TaskFunction_t f, const char *n, uint32_t s, void *a, UBaseType_t p, TaskHandle_t *h) { return xTaskCreatePinnedToCore(f, n, s, a, p, h, 0); }
inline void vTaskDelete(TaskHandle_t h) { forma::kill_task(h ? (int)(intptr_t)h : forma::current_task()); }
inline void vTaskDelay(TickType_t t) { forma::sleep_us(t * 1000ull); }
inline TickType_t xTaskGetTickCount() { return (TickType_t)(forma::now() / 1000); }
inline void vTaskDelayUntil(TickType_t *last, TickType_t t) { uint64_t w = (uint64_t)(*last += t) * 1000; if (w > forma::now()) forma::sleep_us(w - forma::now()); }
inline TaskHandle_t xTaskGetCurrentTaskHandle() { return (void *)(intptr_t)forma::current_task(); }
inline BaseType_t xPortGetCoreID() { return 0; }
inline void taskYIELD() { forma::yield_task(); }
inline uint64_t forma_ticks(TickType_t t) { return t == portMAX_DELAY ? ~0ull : t * 1000ull; }
struct forma_queue { size_t item, cap; std::deque<std::vector<uint8_t>> q; };
typedef forma_queue *QueueHandle_t; typedef forma_queue *SemaphoreHandle_t;
inline QueueHandle_t xQueueCreate(unsigned n, unsigned size) { return new forma_queue{size, n, {}}; }
inline BaseType_t xQueueSend(QueueHandle_t h, const void *d, TickType_t t) { if (!forma::wait_for([h] { return h->q.size() < h->cap; }, forma_ticks(t))) return pdFALSE; const uint8_t *p = (const uint8_t *)d; h->q.emplace_back(p, p + (p ? h->item : 0)); return pdTRUE; }
#define xQueueSendToBack xQueueSend
inline BaseType_t xQueueSendFromISR(QueueHandle_t h, const void *d, BaseType_t *w) { if (w) *w = 0; if (h->q.size() >= h->cap) return pdFALSE; const uint8_t *p = (const uint8_t *)d; h->q.emplace_back(p, p + (p ? h->item : 0)); return pdTRUE; }
inline BaseType_t xQueueReceive(QueueHandle_t h, void *d, TickType_t t) { if (!forma::wait_for([h] { return !h->q.empty(); }, forma_ticks(t))) return pdFALSE; if (d && h->item) memcpy(d, h->q.front().data(), h->item); h->q.pop_front(); return pdTRUE; }
inline UBaseType_t uxQueueMessagesWaiting(QueueHandle_t h) { return (UBaseType_t)h->q.size(); }
inline SemaphoreHandle_t xSemaphoreCreateBinary() { return xQueueCreate(1, 0); }
inline SemaphoreHandle_t xSemaphoreCreateCounting(unsigned m, unsigned n) { auto h = xQueueCreate(m, 0); while (n--) h->q.emplace_back(); return h; }
inline SemaphoreHandle_t xSemaphoreCreateMutex() { return xSemaphoreCreateCounting(1, 1); }
inline BaseType_t xSemaphoreTake(SemaphoreHandle_t h, TickType_t t) { return xQueueReceive(h, nullptr, t); }
inline BaseType_t xSemaphoreGive(SemaphoreHandle_t h) { return xQueueSend(h, nullptr, 0); }
inline BaseType_t xSemaphoreGiveFromISR(SemaphoreHandle_t h, BaseType_t *w) { return xQueueSendFromISR(h, nullptr, w); }
inline void vSemaphoreDelete(SemaphoreHandle_t h) { delete h; }
inline void vQueueDelete(QueueHandle_t h) { delete h; }
