#include "mqtt_fleet.h"

#include <stdio.h>
#include <string.h>
#include "cJSON.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "hardware_ui.h"
#include "mqtt_client.h"
#include "ota_manager.h"
#include "sdkconfig.h"

static const char *TAG = "mqtt_fleet";
static const int MQTT_CONNECTED_BIT = BIT0;

extern const uint8_t ca_cert_pem_start[] asm("_binary_ca_cert_pem_start");

static esp_mqtt_client_handle_t s_client = NULL;
static EventGroupHandle_t s_mqtt_eg = NULL;
static char s_device_id[FLEET_MAX_ID_LEN] = {0};
static uint32_t s_boot_count = 0;
static volatile bool s_ota_running = false;

static void ota_worker_task(void *arg) {
    ota_command_t *cmd = (ota_command_t *)arg;
    ota_perform_update(cmd, mqtt_fleet_emit_event);
    free(cmd);
    s_ota_running = false;
    vTaskDelete(NULL);
}

static void handle_ota_message(const char *data, int len) {
    char *json_str = malloc((size_t)len + 1);
    if (!json_str) return;
    memcpy(json_str, data, (size_t)len);
    json_str[len] = '\0';

    cJSON *root = cJSON_Parse(json_str);
    free(json_str);
    if (!root) return;

    cJSON *act = cJSON_GetObjectItem(root, "action");
    if (cJSON_IsString(act) && strcmp(act->valuestring, "abort") == 0) {
        cJSON *rid_item = cJSON_GetObjectItem(root, "rollout_id");
        int target_rid = cJSON_IsNumber(rid_item) ? rid_item->valueint : 0;
        ota_request_abort(target_rid);
        ESP_LOGW(TAG, "Interruption OTA demandée via MQTT (rollout_id=%d)", target_rid);
        cJSON_Delete(root);
        return;
    }

    if (s_ota_running) {
        ESP_LOGW(TAG, "OTA déjà en cours, commande ignorée");
        cJSON_Delete(root);
        return;
    }

    ota_command_t *cmd = calloc(1, sizeof(ota_command_t));
    if (!cmd) {
        cJSON_Delete(root);
        return;
    }

    cJSON *ver = cJSON_GetObjectItem(root, "version");
    cJSON *url = cJSON_GetObjectItem(root, "url");
    cJSON *sha = cJSON_GetObjectItem(root, "sha256");
    cJSON *sig = cJSON_GetObjectItem(root, "signature");
    cJSON *sz  = cJSON_GetObjectItem(root, "size");
    cJSON *rid = cJSON_GetObjectItem(root, "rollout_id");

    if (cJSON_IsString(ver)) strlcpy(cmd->version, ver->valuestring, sizeof(cmd->version));
    if (cJSON_IsString(url)) strlcpy(cmd->url, url->valuestring, sizeof(cmd->url));
    if (cJSON_IsString(sha)) strlcpy(cmd->sha256, sha->valuestring, sizeof(cmd->sha256));
    if (cJSON_IsString(sig)) strlcpy(cmd->signature, sig->valuestring, sizeof(cmd->signature));
    if (cJSON_IsNumber(sz))  cmd->size = (size_t)sz->valuedouble;
    if (cJSON_IsNumber(rid)) cmd->rollout_id = rid->valueint;
    cJSON_Delete(root);

    s_ota_running = true;
    /* Pile de 12 Ko indispensable pour TLS + RSA-3072 mbedTLS */
    if (xTaskCreate(ota_worker_task, "ota_worker", 12288, cmd, 5, NULL) != pdPASS) {
        s_ota_running = false;
        free(cmd);
    }
}

static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data) {
    esp_mqtt_event_handle_t event = (esp_mqtt_event_handle_t)event_data;
    char cmd_topic[96];
    char status_topic[96];
    snprintf(cmd_topic, sizeof(cmd_topic), "fleet/devices/%s/cmd/ota", s_device_id);
    snprintf(status_topic, sizeof(status_topic), "fleet/devices/%s/status", s_device_id);

    switch ((esp_mqtt_event_id_t)event_id) {
        case MQTT_EVENT_CONNECTED:
            ESP_LOGI(TAG, "Connecté au broker MQTT TLS");
            xEventGroupSetBits(s_mqtt_eg, MQTT_CONNECTED_BIT);
            esp_mqtt_client_subscribe(s_client, cmd_topic, 1);
            esp_mqtt_client_publish(s_client, status_topic, "{\"status\":\"online\"}", 0, 1, 1);
            break;
        case MQTT_EVENT_DISCONNECTED:
            ESP_LOGW(TAG, "Déconnecté du broker MQTT");
            xEventGroupClearBits(s_mqtt_eg, MQTT_CONNECTED_BIT);
            break;
        case MQTT_EVENT_DATA:
            if (event->topic_len == (int)strlen(cmd_topic) &&
                strncmp(event->topic, cmd_topic, (size_t)event->topic_len) == 0) {
                handle_ota_message(event->data, event->data_len);
            }
            break;
        default:
            break;
    }
}

void mqtt_fleet_init(const char *device_id, uint32_t boot_count) {
    strlcpy(s_device_id, device_id, sizeof(s_device_id));
    s_boot_count = boot_count;
    s_mqtt_eg = xEventGroupCreate();

    static char lwt_topic[96];
    snprintf(lwt_topic, sizeof(lwt_topic), "fleet/devices/%s/status", s_device_id);

    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = CONFIG_FLEET_MQTT_URI,
        .broker.verification.certificate = (const char *)ca_cert_pem_start,
        .credentials.username = CONFIG_FLEET_MQTT_USERNAME,
        .credentials.authentication.password = CONFIG_FLEET_MQTT_PASSWORD,
        .credentials.client_id = s_device_id,
        .session.last_will.topic = lwt_topic,
        .session.last_will.msg = "{\"status\":\"offline\"}",
        .session.last_will.qos = 1,
        .session.last_will.retain = 1,
        .session.keepalive = 30,
    };

    s_client = esp_mqtt_client_init(&mqtt_cfg);
    esp_mqtt_client_register_event(s_client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    esp_mqtt_client_start(s_client);
}

bool mqtt_fleet_wait_connected(uint32_t timeout_ms) {
    EventBits_t bits = xEventGroupWaitBits(s_mqtt_eg, MQTT_CONNECTED_BIT, pdFALSE, pdTRUE,
                                           pdMS_TO_TICKS(timeout_ms));
    return (bits & MQTT_CONNECTED_BIT) != 0;
}

void mqtt_fleet_emit_event(const char *event_type,
                           const char *severity,
                           const char *from_version,
                           const char *to_version,
                           const char *detail,
                           int rollout_id) {
    if (!s_client) return;
    cJSON *obj = cJSON_CreateObject();
    cJSON_AddStringToObject(obj, "device_id", s_device_id);
    cJSON_AddStringToObject(obj, "event_type", event_type);
    cJSON_AddStringToObject(obj, "severity", severity);
    cJSON_AddStringToObject(obj, "from_version", from_version ? from_version : "");
    cJSON_AddStringToObject(obj, "to_version", to_version ? to_version : "");
    cJSON_AddStringToObject(obj, "detail", detail ? detail : "");
    cJSON_AddNumberToObject(obj, "rollout_id", rollout_id);

    char *payload = cJSON_PrintUnformatted(obj);
    cJSON_Delete(obj);
    if (!payload) return;

    char topic[96];
    snprintf(topic, sizeof(topic), "fleet/devices/%s/events", s_device_id);
    esp_mqtt_client_publish(s_client, topic, payload, 0, 1, 0);
    free(payload);
}

void mqtt_fleet_publish_telemetry(void) {
    if (!s_client) return;
    wifi_ap_record_t ap_info;
    int rssi = (esp_wifi_sta_get_ap_info(&ap_info) == ESP_OK) ? ap_info.rssi : -100;

    cJSON *obj = cJSON_CreateObject();
    cJSON_AddStringToObject(obj, "device_id", s_device_id);
    cJSON_AddStringToObject(obj, "version", ota_get_running_version());
    cJSON_AddStringToObject(obj, "partition", ota_get_running_partition_label());
    cJSON_AddStringToObject(obj, "ota_state", ota_get_state_string());
    cJSON_AddStringToObject(obj, "status", "online");
    cJSON_AddStringToObject(obj, "led_state", hardware_get_led_state());
    cJSON_AddNumberToObject(obj, "rssi_dbm", rssi);
    cJSON_AddNumberToObject(obj, "free_heap", (double)esp_get_free_heap_size());
    cJSON_AddNumberToObject(obj, "temp_c", (double)hardware_read_temp_c());
    cJSON_AddNumberToObject(obj, "uptime_s", (double)(esp_timer_get_time() / 1000000LL));
    cJSON_AddNumberToObject(obj, "boot_count", (double)s_boot_count);
    cJSON_AddNumberToObject(obj, "rollback_count", (double)ota_get_rollback_count());
#ifdef CONFIG_SECURE_BOOT_V2_ENABLED
    cJSON_AddBoolToObject(obj, "secure_boot", true);
#else
    cJSON_AddBoolToObject(obj, "secure_boot", false);
#endif
#ifdef CONFIG_SECURE_FLASH_ENC_ENABLED
    cJSON_AddBoolToObject(obj, "flash_enc", true);
#else
    cJSON_AddBoolToObject(obj, "flash_enc", false);
#endif
#ifdef CONFIG_FLEET_IS_CANARY
    cJSON_AddBoolToObject(obj, "is_canary", true);
#else
    cJSON_AddBoolToObject(obj, "is_canary", false);
#endif

    char *payload = cJSON_PrintUnformatted(obj);
    cJSON_Delete(obj);
    if (!payload) return;

    char topic[96];
    snprintf(topic, sizeof(topic), "fleet/devices/%s/telemetry", s_device_id);
    esp_mqtt_client_publish(s_client, topic, payload, 0, 0, 0);
    free(payload);
}
