#include <stdio.h>
#include <string.h>
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/task.h"
#include "hardware_ui.h"
#include "mqtt_fleet.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "ota_manager.h"
#include "sdkconfig.h"

static const char *TAG = "fleet_main";
static const int WIFI_CONNECTED_BIT = BIT0;
static EventGroupHandle_t s_wifi_eg = NULL;

static void wifi_event_handler(void *arg, esp_event_base_t base,
                               int32_t id, void *data) {
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(s_wifi_eg, WIFI_CONNECTED_BIT);
        vTaskDelay(pdMS_TO_TICKS(1500));
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        xEventGroupSetBits(s_wifi_eg, WIFI_CONNECTED_BIT);
    }
}

static void wifi_init_sta(void) {
    s_wifi_eg = xEventGroupCreate();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(
        IP_EVENT, IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL, NULL));

    wifi_config_t wifi_cfg = {0};
    strlcpy((char *)wifi_cfg.sta.ssid, CONFIG_FLEET_WIFI_SSID, sizeof(wifi_cfg.sta.ssid));
    strlcpy((char *)wifi_cfg.sta.password, CONFIG_FLEET_WIFI_PASSWORD, sizeof(wifi_cfg.sta.password));
    wifi_cfg.sta.threshold.authmode = WIFI_AUTH_WPA2_PSK;

    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wifi_cfg));
    ESP_ERROR_CHECK(esp_wifi_start());
}

static void resolve_device_id(char out[FLEET_MAX_ID_LEN]) {
    if (strlen(CONFIG_FLEET_DEVICE_ID) > 0) {
        strlcpy(out, CONFIG_FLEET_DEVICE_ID, FLEET_MAX_ID_LEN);
        return;
    }
    uint8_t mac[6] = {0};
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(out, FLEET_MAX_ID_LEN, "esp32s3-%02x%02x%02x", mac[3], mac[4], mac[5]);
}

static uint32_t increment_boot_count(void) {
    nvs_handle_t h;
    uint32_t cnt = 0;
    if (nvs_open("fleet", NVS_READWRITE, &h) == ESP_OK) {
        nvs_get_u32(h, "boot_cnt", &cnt);
        cnt++;
        nvs_set_u32(h, "boot_cnt", cnt);
        nvs_commit(h);
        nvs_close(h);
    }
    return cnt;
}

void app_main(void) {
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    hardware_ui_init();
    hardware_set_led(LED_BOOTING);

    uint32_t boot_count = increment_boot_count();
    char device_id[FLEET_MAX_ID_LEN];
    resolve_device_id(device_id);
    ESP_LOGI(TAG, "Démarrage %s | version=%s | partition=%s | etat=%s",
             device_id, ota_get_running_version(),
             ota_get_running_partition_label(), ota_get_state_string());

    wifi_init_sta();
    EventBits_t wifi_bits = xEventGroupWaitBits(s_wifi_eg, WIFI_CONNECTED_BIT,
                                                pdFALSE, pdTRUE, pdMS_TO_TICKS(30000));
    if (!(wifi_bits & WIFI_CONNECTED_BIT)) {
        if (strcmp(ota_get_state_string(), "PENDING_VERIFY") == 0) {
            ota_trigger_rollback(NULL, "Wi-Fi inaccessible en phase PENDING_VERIFY");
        }
    }

    mqtt_fleet_init(device_id, boot_count);
    if (!mqtt_fleet_wait_connected(20000)) {
        if (strcmp(ota_get_state_string(), "PENDING_VERIFY") == 0) {
            ota_trigger_rollback(NULL, "Broker MQTT inaccessible en phase PENDING_VERIFY");
        }
    }

    ota_check_and_validate_boot(mqtt_fleet_emit_event);
    hardware_set_led(LED_HEALTHY);

    while (1) {
        mqtt_fleet_publish_telemetry();
        vTaskDelay(pdMS_TO_TICKS(CONFIG_FLEET_TELEMETRY_INTERVAL_S * 1000));
    }
}
