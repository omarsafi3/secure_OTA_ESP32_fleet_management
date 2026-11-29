#include "ota_manager.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "esp_app_format.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hardware_ui.h"
#include "mbedtls/base64.h"
#include "mbedtls/md.h"
#include "mbedtls/pk.h"
#include "mbedtls/sha256.h"
#include "nvs.h"
#include "sdkconfig.h"

static const char *TAG = "ota_manager";

extern const uint8_t ca_cert_pem_start[] asm("_binary_ca_cert_pem_start");
extern const uint8_t ca_cert_pem_end[]   asm("_binary_ca_cert_pem_end");
extern const uint8_t fw_sign_pub_pem_start[] asm("_binary_fw_sign_pub_pem_start");
extern const uint8_t fw_sign_pub_pem_end[]   asm("_binary_fw_sign_pub_pem_end");

static void parse_semver(const char *v, int out[3]) {
    out[0] = out[1] = out[2] = 0;
    if (!v) return;
    if (v[0] == 'v' || v[0] == 'V') v++;
    sscanf(v, "%d.%d.%d", &out[0], &out[1], &out[2]);
}

int ota_compare_semver(const char *a, const char *b) {
    int va[3], vb[3];
    parse_semver(a, va);
    parse_semver(b, vb);
    for (int i = 0; i < 3; i++) {
        if (va[i] < vb[i]) return -1;
        if (va[i] > vb[i]) return 1;
    }
    return 0;
}

const char *ota_get_running_version(void) {
    const esp_app_desc_t *desc = esp_app_get_description();
    return desc ? desc->version : "0.0.0";
}

const char *ota_get_running_partition_label(void) {
    const esp_partition_t *part = esp_ota_get_running_partition();
    return part ? part->label : "unknown";
}

const char *ota_get_state_string(void) {
    const esp_partition_t *running = esp_ota_get_running_partition();
    esp_ota_img_states_t state = ESP_OTA_IMG_UNDEFINED;
    if (!running || esp_ota_get_state_partition(running, &state) != ESP_OK) {
        return "VALID";
    }
    switch (state) {
        case ESP_OTA_IMG_NEW:            return "NEW";
        case ESP_OTA_IMG_PENDING_VERIFY: return "PENDING_VERIFY";
        case ESP_OTA_IMG_VALID:          return "VALID";
        case ESP_OTA_IMG_INVALID:        return "INVALID";
        case ESP_OTA_IMG_ABORTED:        return "ABORTED";
        default:                         return "UNDEFINED";
    }
}

uint32_t ota_get_rollback_count(void) {
    nvs_handle_t h;
    uint32_t cnt = 0;
    if (nvs_open("fleet", NVS_READONLY, &h) == ESP_OK) {
        nvs_get_u32(h, "rollback_cnt", &cnt);
        nvs_close(h);
    }
    return cnt;
}

void ota_increment_rollback_count(void) {
    nvs_handle_t h;
    uint32_t cnt = ota_get_rollback_count() + 1;
    if (nvs_open("fleet", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_u32(h, "rollback_cnt", cnt);
        nvs_commit(h);
        nvs_close(h);
    }
}

esp_err_t ota_verify_rsa_signature(const uint8_t sha256[32], const char *sig_b64) {
    if (!sig_b64 || strlen(sig_b64) == 0) {
        return ESP_ERR_INVALID_ARG;
    }

    uint8_t sig_buf[512];
    size_t sig_len = 0;
    if (mbedtls_base64_decode(sig_buf, sizeof(sig_buf), &sig_len,
                              (const unsigned char *)sig_b64, strlen(sig_b64)) != 0) {
        ESP_LOGE(TAG, "Décodage Base64 de la signature impossible");
        return ESP_ERR_INVALID_ARG;
    }

    /* mbedTLS 3.x exige le caractère nul final dans la taille de la clé PEM */
    size_t raw_len = (size_t)(fw_sign_pub_pem_end - fw_sign_pub_pem_start);
    char pem_buf[1024];
    if (raw_len == 0 || raw_len >= sizeof(pem_buf)) {
        return ESP_ERR_INVALID_SIZE;
    }
    memcpy(pem_buf, fw_sign_pub_pem_start, raw_len);
    pem_buf[raw_len] = '\0';
    size_t pem_len = strlen(pem_buf) + 1;

    mbedtls_pk_context pk;
    mbedtls_pk_init(&pk);
    int rc = mbedtls_pk_parse_public_key(&pk, (const unsigned char *)pem_buf, pem_len);
    if (rc != 0) {
        ESP_LOGE(TAG, "Erreur parsing clé publique RSA (-0x%04x)", -rc);
        mbedtls_pk_free(&pk);
        return ESP_FAIL;
    }

    rc = mbedtls_pk_verify(&pk, MBEDTLS_MD_SHA256, sha256, 32, sig_buf, sig_len);
    mbedtls_pk_free(&pk);
    if (rc != 0) {
        ESP_LOGE(TAG, "Vérification signature RSA-3072 ÉCHOUÉE (-0x%04x)", -rc);
        return ESP_ERR_INVALID_RESPONSE;
    }
    return ESP_OK;
}

static void sha256_to_hex(const uint8_t digest[32], char out[65]) {
    for (int i = 0; i < 32; i++) {
        snprintf(out + (i * 2), 3, "%02x", digest[i]);
    }
    out[64] = '\0';
}

static volatile int s_abort_rollout_id = -1;

void ota_request_abort(int rollout_id) {
    s_abort_rollout_id = rollout_id;
}

static bool ota_is_aborted(int rid) {
    return s_abort_rollout_id == 0 || (rid > 0 && s_abort_rollout_id == rid);
}

esp_err_t ota_perform_update(const ota_command_t *cmd, ota_event_cb_t emit_event) {
    s_abort_rollout_id = -1;
    const char *cur_ver = ota_get_running_version();

    if (strlen(cmd->signature) == 0) {
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_UNSIGNED", "critical", cur_ver, cmd->version,
                   "Firmware non signé rejeté avant téléchargement", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return ESP_ERR_INVALID_ARG;
    }

    if (ota_compare_semver(cmd->version, cur_ver) <= 0) {
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_DOWNGRADE", "critical", cur_ver, cmd->version,
                   "Tentative de rétrogradation (anti-rollback SemVer)", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return ESP_ERR_INVALID_VERSION;
    }

    if (strncmp(cmd->url, "https://", 8) != 0) {
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_INSECURE_URL", "critical", cur_ver, cmd->version,
                   "Protocole non chiffré refusé (HTTPS requis)", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return ESP_ERR_INVALID_ARG;
    }

    hardware_set_led(LED_OTA_PROGRESS);
    emit_event("OTA_STARTED", "info", cur_ver, cmd->version,
               "Téléchargement HTTPS chiffré en cours", cmd->rollout_id);

    const esp_partition_t *update_part = esp_ota_get_next_update_partition(NULL);
    if (!update_part) {
        emit_event("OTA_FAILED", "critical", cur_ver, cmd->version,
                   "Aucune partition OTA cible disponible", cmd->rollout_id);
        return ESP_FAIL;
    }

    esp_http_client_config_t http_cfg = {
        .url = cmd->url,
        .cert_pem = (const char *)ca_cert_pem_start,
        .timeout_ms = 15000,
        .keep_alive_enable = true,
    };
    esp_http_client_handle_t client = esp_http_client_init(&http_cfg);
    if (!client) {
        hardware_set_led(LED_HEALTHY);
        return ESP_FAIL;
    }

    esp_err_t err = esp_http_client_open(client, 0);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Échec connexion HTTPS: %s", esp_err_to_name(err));
        esp_http_client_cleanup(client);
        hardware_set_led(LED_HEALTHY);
        emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, cmd->version,
                   "Connexion HTTPS impossible", cmd->rollout_id);
        return err;
    }

    int content_len = esp_http_client_fetch_headers(client);
    int status_code = esp_http_client_get_status_code(client);
    if (status_code != 200) {
        esp_http_client_close(client);
        esp_http_client_cleanup(client);
        hardware_set_led(LED_HEALTHY);
        emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, cmd->version,
                   "Réponse HTTP invalide du serveur de flotte", cmd->rollout_id);
        return ESP_FAIL;
    }

    esp_ota_handle_t ota_handle = 0;
    err = esp_ota_begin(update_part, OTA_WITH_SEQUENTIAL_WRITES, &ota_handle);
    if (err != ESP_OK) {
        esp_http_client_close(client);
        esp_http_client_cleanup(client);
        hardware_set_led(LED_HEALTHY);
        return err;
    }

    mbedtls_sha256_context sha_ctx;
    mbedtls_sha256_init(&sha_ctx);
    mbedtls_sha256_starts(&sha_ctx, 0);

    uint8_t buf[4096];
    size_t total_read = 0;
    bool io_error = false;
    bool aborted_by_cmd = false;
    while (1) {
        if (ota_is_aborted(cmd->rollout_id)) {
            aborted_by_cmd = true;
            break;
        }
        int r = esp_http_client_read(client, (char *)buf, sizeof(buf));
        if (r < 0) {
            io_error = true;
            break;
        }
        if (r == 0) {
            break;
        }
        mbedtls_sha256_update(&sha_ctx, buf, (size_t)r);
        if (esp_ota_write(ota_handle, buf, (size_t)r) != ESP_OK) {
            io_error = true;
            break;
        }
        total_read += (size_t)r;
    }

    esp_http_client_close(client);
    esp_http_client_cleanup(client);

    if (aborted_by_cmd || ota_is_aborted(cmd->rollout_id)) {
        mbedtls_sha256_free(&sha_ctx);
        esp_ota_abort(ota_handle);
        hardware_set_led(LED_HEALTHY);
        emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, cmd->version,
                   "Mise à jour interrompue à la demande", cmd->rollout_id);
        return ESP_ERR_INVALID_STATE;
    }

    if (io_error || total_read == 0 ||
        (cmd->size > 0 && total_read != cmd->size) ||
        (content_len > 0 && total_read != (size_t)content_len)) {
        mbedtls_sha256_free(&sha_ctx);
        esp_ota_abort(ota_handle);
        hardware_set_led(LED_HEALTHY);
        emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, cmd->version,
                   "Téléchargement interrompu (partition active intacte)", cmd->rollout_id);
        return ESP_ERR_INVALID_SIZE;
    }

    uint8_t digest[32];
    char digest_hex[65];
    mbedtls_sha256_finish(&sha_ctx, digest);
    mbedtls_sha256_free(&sha_ctx);
    sha256_to_hex(digest, digest_hex);

    if (strlen(cmd->sha256) == 64 && strcasecmp(digest_hex, cmd->sha256) != 0) {
        esp_ota_abort(ota_handle);
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_HASH", "critical", cur_ver, cmd->version,
                   "Empreinte SHA-256 non conforme (binaire altéré)", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return ESP_ERR_INVALID_CRC;
    }

    if (ota_verify_rsa_signature(digest, cmd->signature) != ESP_OK) {
        esp_ota_abort(ota_handle);
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_SIGNATURE", "critical", cur_ver, cmd->version,
                   "Signature RSA-3072 invalide (binaire non authentique)", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return ESP_ERR_INVALID_RESPONSE;
    }

    err = esp_ota_end(ota_handle);
    if (err != ESP_OK) {
        hardware_set_led(LED_SECURITY_ALERT);
        emit_event("SECURITY_REJECT_SIGNATURE", "critical", cur_ver, cmd->version,
                   "Validation bootloader/Secure Boot échouée", cmd->rollout_id);
        hardware_blink_security_alert(5000);
        return err;
    }

    if (ota_is_aborted(cmd->rollout_id)) {
        hardware_set_led(LED_HEALTHY);
        emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, cmd->version,
                   "Mise à jour interrompue avant redémarrage", cmd->rollout_id);
        return ESP_ERR_INVALID_STATE;
    }

    emit_event("OTA_VERIFIED", "info", cur_ver, cmd->version,
               "SHA-256 et signature RSA-3072 vérifiés", cmd->rollout_id);

    err = esp_ota_set_boot_partition(update_part);
    if (err != ESP_OK) {
        return err;
    }

    emit_event("OTA_APPLIED", "info", cur_ver, cmd->version,
               "Partition basculée, redémarrage en mode PENDING_VERIFY", cmd->rollout_id);
    vTaskDelay(pdMS_TO_TICKS(600));
    esp_restart();
    return ESP_OK;
}

void ota_trigger_rollback(ota_event_cb_t emit_event, const char *reason) {
    hardware_set_led(LED_ROLLBACK);
    ota_increment_rollback_count();
    if (emit_event) {
        emit_event("OTA_ROLLBACK", "critical", ota_get_running_version(), "", reason, 0);
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
    ESP_LOGE(TAG, "Déclenchement rollback matériel : %s", reason);
    esp_ota_mark_app_invalid_rollback_and_reboot();
}

bool ota_check_and_validate_boot(ota_event_cb_t emit_event) {
    const esp_partition_t *running = esp_ota_get_running_partition();
    esp_ota_img_states_t state = ESP_OTA_IMG_UNDEFINED;
    if (!running || esp_ota_get_state_partition(running, &state) != ESP_OK) {
        return true;
    }
    if (state != ESP_OTA_IMG_PENDING_VERIFY) {
        return true;
    }

    ESP_LOGW(TAG, "Démarrage en état PENDING_VERIFY sur %s (v%s)",
             running->label, ota_get_running_version());

#ifdef CONFIG_FLEET_DEMO_SIMULATE_FAULT
    static const char *FAULT_MARKER = "OTA_SIM_FAULT_TRIGGER";
    ESP_LOGE(TAG, "Panne simulée détectée (%s) -> rollback", FAULT_MARKER);
    ota_trigger_rollback(emit_event, "Échec auto-test applicatif (panne simulée)");
    return false;
#endif

    if (esp_get_free_heap_size() < 40960) {
        ota_trigger_rollback(emit_event, "Mémoire heap critique au démarrage");
        return false;
    }

    esp_ota_mark_app_valid_cancel_rollback();
    ESP_LOGI(TAG, "Firmware v%s validé avec succès", ota_get_running_version());
    if (emit_event) {
        emit_event("OTA_VALIDATED", "info", "", ota_get_running_version(),
                   "Auto-test santé OK, partition confirmée", 0);
    }
    return true;
}
