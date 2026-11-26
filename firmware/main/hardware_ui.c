#include "hardware_ui.h"

#include "driver/gpio.h"
#include "driver/rmt_tx.h"
#include "driver/temperature_sensor.h"
#include "esp_log.h"
#include "sdkconfig.h"

static const char *TAG = "hardware_ui";

static rmt_channel_handle_t s_led_chan = NULL;
static rmt_encoder_handle_t s_led_encoder = NULL;
static temperature_sensor_handle_t s_temp_sensor = NULL;

void hardware_ui_init(void) {
    gpio_config_t btn_cfg = {
        .pin_bit_mask = (1ULL << CONFIG_FLEET_BOOT_BTN_GPIO),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&btn_cfg);

    rmt_tx_channel_config_t tx_cfg = {
        .clk_src = RMT_CLK_SRC_DEFAULT,
        .gpio_num = CONFIG_FLEET_RGB_LED_GPIO,
        .mem_block_symbols = 64,
        .resolution_hz = 10000000, /* 0.1 us par tick pour WS2812 */
        .trans_queue_depth = 4,
    };
    if (rmt_new_tx_channel(&tx_cfg, &s_led_chan) == ESP_OK) {
        rmt_bytes_encoder_config_t enc_cfg = {
            .bit0 = { .level0 = 1, .duration0 = 3, .level1 = 0, .duration1 = 9 },
            .bit1 = { .level0 = 1, .duration0 = 7, .level1 = 0, .duration1 = 6 },
            .flags.msb_first = 1,
        };
        if (rmt_new_bytes_encoder(&enc_cfg, &s_led_encoder) == ESP_OK) {
            rmt_enable(s_led_chan);
        }
    } else {
        ESP_LOGW(TAG, "RMT LED non initialisée sur GPIO %d", CONFIG_FLEET_RGB_LED_GPIO);
    }

    temperature_sensor_config_t tsens_cfg = TEMPERATURE_SENSOR_CONFIG_DEFAULT(10, 80);
    if (temperature_sensor_install(&tsens_cfg, &s_temp_sensor) == ESP_OK) {
        temperature_sensor_enable(s_temp_sensor);
    }
}

void hardware_set_led(led_state_t state) {
    if (!s_led_chan || !s_led_encoder) {
        return;
    }
    /* WS2812 utilise l'ordre GRB (intensité modérée pour le confort visuel) */
    uint8_t grb[3] = {0, 0, 0};
    switch (state) {
        case LED_BOOTING:        grb[0] = 0;  grb[1] = 0;  grb[2] = 32; break; /* Bleu */
        case LED_HEALTHY:        grb[0] = 32; grb[1] = 0;  grb[2] = 0;  break; /* Vert */
        case LED_OTA_PROGRESS:   grb[0] = 20; grb[1] = 36; grb[2] = 0;  break; /* Ambre */
        case LED_SECURITY_ALERT: grb[0] = 0;  grb[1] = 40; grb[2] = 0;  break; /* Rouge */
        case LED_ROLLBACK:       grb[0] = 0;  grb[1] = 32; grb[2] = 32; break; /* Magenta */
    }
    rmt_transmit_config_t tx_conf = { .loop_count = 0 };
    rmt_transmit(s_led_chan, s_led_encoder, grb, sizeof(grb), &tx_conf);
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
