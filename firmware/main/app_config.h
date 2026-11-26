#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define FLEET_MAX_ID_LEN        48
#define FLEET_MAX_VER_LEN       32
#define FLEET_MAX_URL_LEN       256
#define FLEET_MAX_SHA_LEN       65
#define FLEET_MAX_SIG_LEN       768

typedef enum {
    LED_BOOTING = 0,
    LED_HEALTHY,
    LED_OTA_PROGRESS,
    LED_SECURITY_ALERT,
    LED_ROLLBACK
} led_state_t;

typedef struct {
    char version[FLEET_MAX_VER_LEN];
    char url[FLEET_MAX_URL_LEN];
    char sha256[FLEET_MAX_SHA_LEN];
    char signature[FLEET_MAX_SIG_LEN];
    size_t size;
    int rollout_id;
} ota_command_t;

typedef void (*ota_event_cb_t)(const char *event_type,
                               const char *severity,
                               const char *from_version,
                               const char *to_version,
                               const char *detail,
                               int rollout_id);
