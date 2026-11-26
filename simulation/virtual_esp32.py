"""Simulateur matériel séparé d'un nœud ESP32-S3 N8R2 (partitions A/B sur disque, TLS, RSA-3072, rollback)."""

from __future__ import annotations

import base64
import hashlib
import json
import random
import re
import ssl
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import paho.mqtt.client as mqtt
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
FAULT_MARKER = b"OTA_SIM_FAULT_TRIGGER"


def compare_semver(a: str, b: str) -> int:
    def parse(v: str) -> tuple[int, int, int]:
        m = SEMVER_RE.match(v.strip())
        return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (0, 0, 0)

    va, vb = parse(a), parse(b)
    return (va > vb) - (va < vb)


class VirtualESP32S3:
    """Émule un ESP32-S3 N8R2 communiquant exclusivement via MQTT TLS (8883) et HTTPS (8443)."""

    def __init__(
        self,
        device_id: str,
        state_dir: Path,
        ca_cert_path: Path,
        pub_key_path: Path,
        broker_host: str = "127.0.0.1",
        broker_port: int = 8883,
        mqtt_user: str = "esp32_fleet",
        mqtt_pass: str = "iot_ota_device_2026",
        initial_version: str = "1.0.0",
        is_canary: bool = False,
        telemetry_interval_s: float = 2.5,
    ) -> None:
        self.device_id = device_id
        self.dev_dir = state_dir / device_id
        self.dev_dir.mkdir(parents=True, exist_ok=True)
        self.ca_cert_path = ca_cert_path
        self.pub_key = serialization.load_pem_public_key(pub_key_path.read_bytes())
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.mqtt_user = mqtt_user
        self.mqtt_pass = mqtt_pass
        self.telemetry_interval_s = telemetry_interval_s

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._ota_lock = threading.Lock()
        self.last_event = "BOOT_OK"
        self.start_time = time.monotonic()

        self.otadata_path = self.dev_dir / "otadata.json"
        self._init_flash(initial_version, is_canary)

        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=self.device_id,
        )
        self._client.username_pw_set(self.mqtt_user, self.mqtt_pass)
        self._client.tls_set(ca_certs=str(self.ca_cert_path), tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self._client.will_set(
            f"fleet/devices/{self.device_id}/status",
            json.dumps({"status": "offline"}),
            qos=1,
            retain=True,
        )
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def _init_flash(self, initial_version: str, is_canary: bool) -> None:
        if not self.otadata_path.exists():
            ota0 = self.dev_dir / "ota_0.bin"
            ota1 = self.dev_dir / "ota_1.bin"
            ota0.write_bytes(f"VIRTUAL_ESP32S3_V{initial_version}".encode("utf-8"))
            ota1.write_bytes(b"")
            meta = {
                "active_slot": "ota_0",
                "previous_slot": "ota_1",
                "ota_state": "VALID",
                "boot_count": 0,
                "rollback_count": 0,
                "is_canary": is_canary,
                "versions": {"ota_0": initial_version, "ota_1": None},
            }
            self.otadata_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def read_meta(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(self.otadata_path.read_text(encoding="utf-8"))

    def write_meta(self, meta: dict[str, Any]) -> None:
        with self._lock:
            self.otadata_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @property
    def current_version(self) -> str:
        meta = self.read_meta()
        return meta["versions"].get(meta["active_slot"]) or "0.0.0"

    def start(self) -> None:
        self._client.connect(self.broker_host, self.broker_port, keepalive=30)
        self._client.loop_start()
        self._boot_sequence()
        self._tel_thread = threading.Thread(target=self._telemetry_loop, daemon=True)
        self._tel_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._client.publish(
                f"fleet/devices/{self.device_id}/status",
                json.dumps({"status": "offline"}),
                qos=1,
                retain=True,
            )
            time.sleep(0.1)
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:
            pass

    def _on_connect(self, client: mqtt.Client, userdata: Any, flags: Any, rc: Any, properties: Any = None) -> None:
        if rc == 0:
            client.subscribe(f"fleet/devices/{self.device_id}/cmd/ota", qos=1)
            client.publish(
                f"fleet/devices/{self.device_id}/status",
                json.dumps({"status": "online"}),
                qos=1,
                retain=True,
            )

    def _on_message(self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            cmd = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return
        threading.Thread(target=self._handle_ota_command, args=(cmd,), daemon=True).start()

    def emit_event(
        self,
        event_type: str,
        severity: str,
        from_version: str = "",
        to_version: str = "",
        detail: str = "",
        rollout_id: int = 0,
    ) -> None:
        self.last_event = f"{event_type}: {detail}"
        payload = {
            "device_id": self.device_id,
            "event_type": event_type,
            "severity": severity,
            "from_version": from_version,
            "to_version": to_version,
            "detail": detail,
            "rollout_id": rollout_id,
        }
        self._client.publish(f"fleet/devices/{self.device_id}/events", json.dumps(payload), qos=1)

    def publish_telemetry(self) -> None:
        meta = self.read_meta()
        slot = meta["active_slot"]
        payload = {
            "device_id": self.device_id,
            "version": meta["versions"].get(slot) or "0.0.0",
            "partition": slot,
            "ota_state": meta["ota_state"],
            "status": "online",
            "rssi_dbm": random.randint(-58, -42),
            "free_heap": random.randint(235000, 248000),
            "temp_c": round(random.uniform(36.2, 41.4), 1),
            "uptime_s": int(time.monotonic() - self.start_time),
            "boot_count": meta["boot_count"],
            "rollback_count": meta["rollback_count"],
            "secure_boot": True,
            "flash_enc": True,
            "is_canary": meta["is_canary"],
        }
        self._client.publish(f"fleet/devices/{self.device_id}/telemetry", json.dumps(payload), qos=0)

    def _telemetry_loop(self) -> None:
        while not self._stop_event.wait(self.telemetry_interval_s):
            self.publish_telemetry()

    def _boot_sequence(self) -> None:
        meta = self.read_meta()
        meta["boot_count"] += 1
        self.start_time = time.monotonic()

        if meta["ota_state"] == "PENDING_VERIFY":
            active_slot = meta["active_slot"]
            slot_bytes = (self.dev_dir / f"{active_slot}.bin").read_bytes()
            new_ver = meta["versions"].get(active_slot) or ""
            pending_rid = meta.get("pending_rollout_id", 0)

            if FAULT_MARKER in slot_bytes:
                prev_slot = meta["previous_slot"]
                meta["rollback_count"] += 1
                meta["active_slot"] = prev_slot
                meta["previous_slot"] = active_slot
                meta["ota_state"] = "VALID"
                meta["boot_count"] += 1  # reboot déclenché par esp_ota_mark_app_invalid_rollback_and_reboot
                meta["pending_rollout_id"] = 0
                self.write_meta(meta)
                self.emit_event(
                    "OTA_ROLLBACK",
                    "critical",
                    new_ver,
                    meta["versions"].get(prev_slot) or "",
                    "Échec auto-test applicatif (panne simulée) -> rollback matériel",
                    pending_rid,
                )
            else:
                meta["ota_state"] = "VALID"
                meta["pending_rollout_id"] = 0
                self.write_meta(meta)
                self.emit_event(
                    "OTA_VALIDATED",
                    "info",
                    "",
                    new_ver,
                    "Auto-test santé OK, partition confirmée",
                    pending_rid,
                )
        else:
            self.write_meta(meta)

        self.publish_telemetry()

    def _verify_rsa(self, data: bytes, sig_b64: str) -> bool:
        try:
            sig = base64.b64decode(sig_b64.strip(), validate=True)
            self.pub_key.verify(sig, data, padding.PKCS1v15(), hashes.SHA256())
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False

    def _handle_ota_command(self, cmd: dict[str, Any]) -> None:
        if not self._ota_lock.acquire(blocking=False):
            return
        try:
            cur_ver = self.current_version
            target_ver = str(cmd.get("version", ""))
            url = str(cmd.get("url", ""))
            expected_sha = str(cmd.get("sha256", ""))
            sig_b64 = str(cmd.get("signature", ""))
            expected_size = int(cmd.get("size", 0) or 0)
            rollout_id = int(cmd.get("rollout_id", 0) or 0)

            if not sig_b64.strip():
                self.emit_event("SECURITY_REJECT_UNSIGNED", "critical", cur_ver, target_ver,
                                "Firmware non signé rejeté avant téléchargement", rollout_id)
                return

            if compare_semver(target_ver, cur_ver) <= 0:
                self.emit_event("SECURITY_REJECT_DOWNGRADE", "critical", cur_ver, target_ver,
                                "Tentative de rétrogradation (anti-rollback SemVer)", rollout_id)
                return

            if not url.startswith("https://"):
                self.emit_event("SECURITY_REJECT_INSECURE_URL", "critical", cur_ver, target_ver,
                                "Protocole non chiffré refusé (HTTPS requis)", rollout_id)
                return

            self.emit_event("OTA_STARTED", "info", cur_ver, target_ver,
                            "Téléchargement HTTPS chiffré en cours", rollout_id)

            try:
                chunks = bytearray()
                with httpx.Client(verify=str(self.ca_cert_path), timeout=15.0) as client:
                    with client.stream("GET", url) as resp:
                        if resp.status_code != 200:
                            self.emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, target_ver,
                                            f"Statut HTTPS {resp.status_code}", rollout_id)
                            return
                        for chunk in resp.iter_bytes():
                            chunks.extend(chunk)
                data = bytes(chunks)
            except Exception as exc:
                # Simule une coupure réseau / alimentation en cours de téléchargement
                meta = self.read_meta()
                meta["boot_count"] += 1
                self.write_meta(meta)
                self.emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, target_ver,
                                f"Coupure flux HTTPS ({type(exc).__name__}), partition active intacte", rollout_id)
                self.publish_telemetry()
                return

            if expected_size > 0 and len(data) != expected_size:
                meta = self.read_meta()
                meta["boot_count"] += 1
                self.write_meta(meta)
                self.emit_event("OTA_ABORTED_NETWORK", "warning", cur_ver, target_ver,
                                f"Téléchargement tronqué ({len(data)}/{expected_size} octets), partition active intacte",
                                rollout_id)
                self.publish_telemetry()
                return

            actual_sha = hashlib.sha256(data).hexdigest()
            if len(expected_sha) == 64 and actual_sha.lower() != expected_sha.lower():
                self.emit_event("SECURITY_REJECT_HASH", "critical", cur_ver, target_ver,
                                "Empreinte SHA-256 non conforme (binaire altéré)", rollout_id)
                return

            if not self._verify_rsa(data, sig_b64):
                self.emit_event("SECURITY_REJECT_SIGNATURE", "critical", cur_ver, target_ver,
                                "Signature RSA-3072 invalide (binaire non authentique)", rollout_id)
                return

            self.emit_event("OTA_VERIFIED", "info", cur_ver, target_ver,
                            "SHA-256 et signature RSA-3072 vérifiés", rollout_id)

            meta = self.read_meta()
            cur_slot = meta["active_slot"]
            next_slot = "ota_1" if cur_slot == "ota_0" else "ota_0"
            (self.dev_dir / f"{next_slot}.bin").write_bytes(data)
            meta["previous_slot"] = cur_slot
            meta["active_slot"] = next_slot
            meta["versions"][next_slot] = target_ver
            meta["ota_state"] = "PENDING_VERIFY"
            meta["pending_rollout_id"] = rollout_id
            self.write_meta(meta)

            self.emit_event("OTA_APPLIED", "info", cur_ver, target_ver,
                            f"Partition {next_slot} flashée, redémarrage en PENDING_VERIFY", rollout_id)
            time.sleep(0.35)
            self._boot_sequence()
        finally:
            self._ota_lock.release()
