#include "hardware_ui.h"

#include "driver/gpio.h"
#include "driver/temperature_sensor.h"
#include "esp_log.h"
#include "sdkconfig.h"

static const char *TAG = "hardware_ui";

static temperature_sensor_handle_t s_temp_sensor = NULL;

/* ---------- 3 LEDs discrètes (Rouge, Bleu, Vert) ---------- */

static void leds_off(void) {
    gpio_set_level(CONFIG_FLEET_LED_RED_GPIO,  0);
    gpio_set_level(CONFIG_FLEET_LED_BLUE_GPIO, 0);
    gpio_set_level(CONFIG_FLEET_LED_GREEN_GPIO, 0);
}

void hardware_ui_init(void) {
    /* Bouton BOOT (GPIO0) : entrée pull-up pour test de panne live */
    gpio_config_t btn_cfg = {
        .pin_bit_mask = (1ULL << CONFIG_FLEET_BOOT_BTN_GPIO),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&btn_cfg);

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

float hardware_read_temp_c(void) {
    float t = 35.0f;
    if (s_temp_sensor) {
        temperature_sensor_get_celsius(s_temp_sensor, &t);
    }
    return t;
}

bool hardware_is_fault_button_pressed(void) {
    return gpio_get_level(CONFIG_FLEET_BOOT_BTN_GPIO) == 0;
}
