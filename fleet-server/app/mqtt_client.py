"""Pont MQTT TLS vers le broker Mosquitto pour télémétrie, événements et commandes OTA."""

from __future__ import annotations

import json
import logging
import ssl
from pathlib import Path
from typing import Any

import paho.mqtt.client as mqtt

from .db import FleetDB
from .rollout import handle_device_event

logger = logging.getLogger("fleet.mqtt")


class FleetMQTTBridge:
    def __init__(
        self,
        db: FleetDB,
        broker_host: str,
        broker_port: int,
        username: str,
        password: str,
        ca_cert: Path,
        base_url: str,
    ) -> None:
        self.db = db
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.base_url = base_url
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="isims-fleet-server",
        )
        self._client.username_pw_set(username, password)
        self._client.tls_set(ca_certs=str(ca_cert), tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self.connected = False

    def start(self) -> None:
        self._client.connect_async(self.broker_host, self.broker_port, keepalive=30)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.loop_stop()
        self._client.disconnect()

    def _on_connect(self, client: mqtt.Client, userdata: Any, flags: Any, rc: Any, properties: Any = None) -> None:
        if rc == 0:
            self.connected = True
            client.subscribe("fleet/devices/+/telemetry", qos=0)
            client.subscribe("fleet/devices/+/events", qos=1)
            client.subscribe("fleet/devices/+/status", qos=1)
            logger.info("Connecté au broker MQTT TLS %s:%s", self.broker_host, self.broker_port)
        else:
            logger.error("Échec connexion MQTT rc=%s", rc)

    def _on_message(self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        parts = msg.topic.split("/")
        if len(parts) != 4 or parts[0] != "fleet" or parts[1] != "devices":
            return
        device_id = parts[2]
        kind = parts[3]
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            logger.warning("Payload JSON invalide sur %s", msg.topic)
            return

        if kind == "telemetry":
            payload.setdefault("device_id", device_id)
            self.db.upsert_telemetry(payload)
        elif kind == "status":
            self.db.set_device_status(device_id, str(payload.get("status", "offline")))
        elif kind == "events":
            payload.setdefault("device_id", device_id)
            handle_device_event(self.db, self.publish_ota_command, payload, self.base_url)

    def publish_ota_command(self, device_id: str, payload: dict[str, Any]) -> None:
        topic = f"fleet/devices/{device_id}/cmd/ota"
        self._client.publish(topic, json.dumps(payload), qos=1)
