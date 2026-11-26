#pragma once

#include <stdbool.h>
#include "app_config.h"

void hardware_ui_init(void);
void hardware_set_led(led_state_t state);
float hardware_read_temp_c(void);
bool hardware_is_fault_button_pressed(void);
