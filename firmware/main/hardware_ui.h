#pragma once

#include <stdbool.h>
#include "app_config.h"

void hardware_ui_init(void);
void hardware_set_led(led_state_t state);
void hardware_blink_security_alert(uint32_t duration_ms);
const char *hardware_get_led_state(void);
float hardware_read_temp_c(void);
