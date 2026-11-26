#pragma once

#include <stdbool.h>
#include "app_config.h"

void mqtt_fleet_init(const char *device_id, uint32_t boot_count);
bool mqtt_fleet_wait_connected(uint32_t timeout_ms);
void mqtt_fleet_emit_event(const char *event_type,
                           const char *severity,
                           const char *from_version,
                           const char *to_version,
                           const char *detail,
                           int rollout_id);
void mqtt_fleet_publish_telemetry(void);
