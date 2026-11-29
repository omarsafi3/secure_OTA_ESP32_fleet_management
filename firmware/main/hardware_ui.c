#include "hardware_ui.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/temperature_sensor.h"
#include "esp_log.h"
#include "sdkconfig.h"

static const char *TAG = "hardware_ui";

static temperature_sensor_handle_t s_temp_sensor = NULL;
static led_state_t s_led_state = LED_BOOTING;

/* ---------- 3 LEDs discrètes (Rouge, Bleu, Vert) ---------- */

static void leds_off(void) {
    gpio_set_level(CONFIG_FLEET_LED_RED_GPIO,  0);
    gpio_set_level(CONFIG_FLEET_LED_BLUE_GPIO, 0);
    gpio_set_level(CONFIG_FLEET_LED_GREEN_GPIO, 0);
}

void hardware_ui_init(void) {
    /* 3 LEDs discrètes : Rouge, Bleu, Vert — sorties push-pull */
    gpio_config_t led_cfg = {
        .pin_bit_mask = (1ULL << CONFIG_FLEET_LED_RED_GPIO)
                      | (1ULL << CONFIG_FLEET_LED_BLUE_GPIO)
                      | (1ULL << CONFIG_FLEET_LED_GREEN_GPIO),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&led_cfg);
    leds_off();

    ESP_LOGI(TAG, "LEDs initialisées : Rouge=GPIO%d, Bleu=GPIO%d, Vert=GPIO%d",
             CONFIG_FLEET_LED_RED_GPIO, CONFIG_FLEET_LED_BLUE_GPIO, CONFIG_FLEET_LED_GREEN_GPIO);

    /* Capteur de température interne du SoC */
    temperature_sensor_config_t tsens_cfg = TEMPERATURE_SENSOR_CONFIG_DEFAULT(10, 80);
    if (temperature_sensor_install(&tsens_cfg, &s_temp_sensor) == ESP_OK) {
        temperature_sensor_enable(s_temp_sensor);
    }
}

void hardware_set_led(led_state_t state) {
    /*
     * Code couleur avec 3 LEDs discrètes (Rouge, Bleu, Vert) :
     *   LED_BOOTING        → Bleu seul         (démarrage)
     *   LED_HEALTHY         → Vert seul         (fonctionnement normal)
     *   LED_OTA_PROGRESS    → Bleu + Vert       (OTA en cours)
     *   LED_SECURITY_ALERT  → Rouge seul        (attaque rejetée)
     *   LED_ROLLBACK        → Rouge + Bleu      (rollback automatique)
     */
    s_led_state = state;
    leds_off();
    switch (state) {
        case LED_BOOTING:
            gpio_set_level(CONFIG_FLEET_LED_BLUE_GPIO, 1);
            break;
        case LED_HEALTHY:
            gpio_set_level(CONFIG_FLEET_LED_GREEN_GPIO, 1);
            break;
        case LED_OTA_PROGRESS:
            gpio_set_level(CONFIG_FLEET_LED_BLUE_GPIO, 1);
            gpio_set_level(CONFIG_FLEET_LED_GREEN_GPIO, 1);
            break;
        case LED_SECURITY_ALERT:
            gpio_set_level(CONFIG_FLEET_LED_RED_GPIO, 1);
            break;
        case LED_ROLLBACK:
            gpio_set_level(CONFIG_FLEET_LED_RED_GPIO, 1);
            gpio_set_level(CONFIG_FLEET_LED_BLUE_GPIO, 1);
            break;
    }
}

void hardware_blink_security_alert(uint32_t duration_ms) {
    s_led_state = LED_SECURITY_ALERT;
    leds_off();
    const uint32_t half_ms = 250;
    for (uint32_t elapsed = 0; elapsed < duration_ms; elapsed += half_ms * 2) {
        gpio_set_level(CONFIG_FLEET_LED_RED_GPIO, 1);
        vTaskDelay(pdMS_TO_TICKS(half_ms));
        gpio_set_level(CONFIG_FLEET_LED_RED_GPIO, 0);
        vTaskDelay(pdMS_TO_TICKS(half_ms));
    }
    hardware_set_led(LED_HEALTHY);
}

const char *hardware_get_led_state(void) {
    switch (s_led_state) {
        case LED_BOOTING:        return "booting";
        case LED_HEALTHY:        return "healthy";
        case LED_OTA_PROGRESS:   return "ota_progress";
        case LED_SECURITY_ALERT: return "security_alert";
        case LED_ROLLBACK:       return "rollback";
        default:                 return "off";
    }
}

float hardware_read_temp_c(void) {
    float t = 35.0f;
    if (s_temp_sensor) {
        temperature_sensor_get_celsius(s_temp_sensor, &t);
    }
    return t;
}
