#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "app_config.h"

int ota_compare_semver(const char *a, const char *b);
esp_err_t ota_verify_rsa_signature(const uint8_t sha256[32], const char *sig_b64);
esp_err_t ota_perform_update(const ota_command_t *cmd, ota_event_cb_t emit_event);
void ota_request_abort(int rollout_id);
bool ota_check_and_validate_boot(ota_event_cb_t emit_event);
void ota_trigger_rollback(ota_event_cb_t emit_event, const char *reason);
const char *ota_get_running_version(void);
const char *ota_get_running_partition_label(void);
const char *ota_get_state_string(void);
uint32_t ota_get_rollback_count(void);
void ota_increment_rollback_count(void);
