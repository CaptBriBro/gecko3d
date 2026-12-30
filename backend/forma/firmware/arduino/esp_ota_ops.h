#pragma once
#include "Arduino.h"
typedef struct { int type, subtype; uint32_t address, size, erase_size; char label[17]; bool encrypted; } esp_partition_t; typedef uint32_t esp_ota_handle_t;
typedef enum { ESP_OTA_IMG_NEW, ESP_OTA_IMG_PENDING_VERIFY, ESP_OTA_IMG_VALID, ESP_OTA_IMG_INVALID, ESP_OTA_IMG_ABORTED, ESP_OTA_IMG_UNDEFINED = -1 } esp_ota_img_states_t;
inline const esp_partition_t *esp_ota_get_running_partition() { static const esp_partition_t p = {0, 0x10, 0x10000, 0x140000, 4096, "app0", false}; return &p; } inline const esp_partition_t *esp_ota_get_boot_partition() { return esp_ota_get_running_partition(); }
inline const esp_partition_t *esp_ota_get_next_update_partition(const esp_partition_t *) { static const esp_partition_t p = {0, 0x11, 0x150000, 0x140000, 4096, "app1", false}; return &p; }
inline esp_err_t esp_ota_mark_app_valid_cancel_rollback() { return ESP_OK; } inline esp_err_t esp_ota_get_state_partition(const esp_partition_t *, esp_ota_img_states_t *s) { *s = ESP_OTA_IMG_VALID; return ESP_OK; }
