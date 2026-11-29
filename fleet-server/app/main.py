"""API FastAPI & serveur de distribution firmware HTTPS pour la gestion de flotte OTA."""

from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .crypto import compute_sha256, parse_semver, verify_firmware_signature
from .db import FleetDB
from .mqtt_client import FleetMQTTBridge
from .rollout import RolloutConflictError, abort_rollout, promote_rollout, start_canary_rollout

ROOT_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = ROOT_DIR.parent

DB_PATH = Path(os.getenv("FLEET_DB_PATH", str(ROOT_DIR / "data" / "fleet.db")))
RELEASES_DIR = Path(os.getenv("FLEET_RELEASES_DIR", str(ROOT_DIR / "data" / "releases")))
PUB_KEY_PATH = Path(os.getenv("FLEET_PUB_KEY", str(ROOT_DIR / "certs" / "fw_sign_pub.pem")))
CA_CERT_PATH = Path(os.getenv("FLEET_CA_CERT", str(PROJECT_ROOT / "certs" / "ca.crt")))
API_KEY = os.getenv("FLEET_API_KEY", "isims-ota-admin-key-2026")
FLEET_HOST = os.getenv("FLEET_HOST", "127.0.0.1")
FLEET_HTTPS_PORT = int(os.getenv("FLEET_HTTPS_PORT", "8443"))
BASE_URL = os.getenv("FLEET_BASE_URL", f"https://{FLEET_HOST}:{FLEET_HTTPS_PORT}")


class RolloutCreateRequest(BaseModel):
    version: str
    canary_percent: int = Field(default=10, ge=1, le=100)
    auto_promote: bool = False


class DevicePatchRequest(BaseModel):
    is_canary: bool


class AttackDispatchRequest(BaseModel):
    device_id: str
    attack_type: str  # unsigned | tampered | bad_hash | downgrade | network_cut
    version: str = "1.9.9"
    base_version: str = "1.1.0"
    truncate_pct: int = Field(default=45, ge=5, le=95)


def create_app(enable_mqtt: bool | None = None, db_path: Path | None = None, releases_dir: Path | None = None, pub_key_path: Path | None = None) -> FastAPI:
    eff_db = FleetDB(db_path or DB_PATH)
    eff_releases = releases_dir or RELEASES_DIR
    eff_releases.mkdir(parents=True, exist_ok=True)
    eff_pub_key = pub_key_path or PUB_KEY_PATH
    staged_attacks: dict[str, bytes] = {}
    use_mqtt = (os.getenv("FLEET_DISABLE_MQTT", "0") != "1") if enable_mqtt is None else enable_mqtt

    mqtt_bridge: FleetMQTTBridge | None = None
    if use_mqtt:
        mqtt_bridge = FleetMQTTBridge(
            db=eff_db,
            broker_host=os.getenv("MQTT_HOST", "127.0.0.1"),
            broker_port=int(os.getenv("MQTT_TLS_PORT", "8883")),
            username=os.getenv("MQTT_SERVER_USER", "fleet_server"),
            password=os.getenv("MQTT_SERVER_PASS", "iot_ota_server_2026"),
            ca_cert=CA_CERT_PATH,
            base_url=BASE_URL,
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if mqtt_bridge:
            mqtt_bridge.start()
        yield
        if mqtt_bridge:
            mqtt_bridge.stop()

    app = FastAPI(title="ISIMS Secure OTA Fleet Server", version="1.0.0", lifespan=lifespan)
    app.state.db = eff_db
    app.state.mqtt_publish = mqtt_bridge.publish_ota_command if mqtt_bridge else (lambda did, payload: None)

    def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
        if x_api_key != API_KEY:
            raise HTTPException(status_code=401, detail="Clé API invalide ou manquante")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "mqtt_connected": mqtt_bridge.connected if mqtt_bridge else False,
            "devices_count": len(eff_db.list_devices()),
        }

    @app.get("/api/devices")
    def list_devices() -> list[dict[str, Any]]:
        return eff_db.list_devices()

    @app.patch("/api/devices/{device_id}", dependencies=[Depends(require_api_key)])
    def patch_device(device_id: str, body: DevicePatchRequest) -> dict[str, Any]:
        updated = eff_db.set_device_canary(device_id, body.is_canary)
        if not updated:
            raise HTTPException(status_code=404, detail="Appareil introuvable")
        return updated

    @app.get("/api/firmwares")
    def list_firmwares() -> list[dict[str, Any]]:
        return eff_db.list_firmwares()

    @app.post("/api/firmwares", dependencies=[Depends(require_api_key)])
    async def upload_firmware(
        file: UploadFile = File(...),
        version: str = Form(...),
        signature: str = Form(...),
        notes: str = Form(default=""),
    ) -> dict[str, Any]:
        try:
            parse_semver(version)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Fichier firmware vide")

        if not verify_firmware_signature(data, signature, eff_pub_key):
            eff_db.insert_event(
                device_id="fleet-server",
                event_type="SERVER_REJECT_INVALID_UPLOAD",
                severity="critical",
                to_version=version,
                detail="Rejet upload : signature RSA-3072 invalide",
            )
            raise HTTPException(status_code=400, detail="Signature RSA-3072 invalide : binaire rejeté")

        sha256 = compute_sha256(data)
        target_path = eff_releases / f"firmware_{version}.bin"
        target_path.write_bytes(data)
        record = eff_db.save_firmware(version, target_path.name, len(data), sha256, signature.strip(), notes)
        eff_db.insert_event(
            device_id="fleet-server",
            event_type="FIRMWARE_PUBLISHED",
            severity="info",
            to_version=version,
            detail=f"Firmware v{version} vérifié et publié ({len(data)} octets)",
        )
        return record

    @app.get("/api/firmwares/{version}/binary")
    def download_firmware(version: str, rollout_id: int | None = Query(default=None)) -> Response:
        fw = eff_db.get_firmware(version)
        if not fw:
            raise HTTPException(status_code=404, detail="Firmware introuvable")
        if rollout_id is not None:
            r = eff_db.get_rollout(rollout_id)
            if r and r["state"] in ("aborted", "halted_rollback"):
                raise HTTPException(status_code=409, detail="Déploiement interrompu")
        path = eff_releases / fw["filename"]
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier binaire absent")
        file_size = path.stat().st_size

        def _stream():
            with path.open("rb") as fh:
                while True:
                    if rollout_id is not None:
                        cur = eff_db.get_rollout(rollout_id)
                        if cur and cur["state"] in ("aborted", "halted_rollback"):
                            return
                    chunk = fh.read(16384)
                    if not chunk:
                        break
                    yield chunk

        return StreamingResponse(
            _stream(),
            media_type="application/octet-stream",
            headers={
                "Content-Length": str(file_size),
                "Content-Disposition": f'attachment; filename="{fw["filename"]}"',
            },
        )

    @app.get("/api/rollouts")
    def list_rollouts() -> list[dict[str, Any]]:
        return eff_db.list_rollouts()

    @app.post("/api/rollouts", dependencies=[Depends(require_api_key)])
    def create_rollout(req: RolloutCreateRequest) -> dict[str, Any]:
        try:
            return start_canary_rollout(
                eff_db,
                app.state.mqtt_publish,
                req.version,
                BASE_URL,
                canary_percent=req.canary_percent,
                auto_promote=req.auto_promote,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RolloutConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/rollouts/{rollout_id}/promote", dependencies=[Depends(require_api_key)])
    def promote_existing_rollout(rollout_id: int) -> dict[str, Any]:
        try:
            return promote_rollout(eff_db, app.state.mqtt_publish, rollout_id, BASE_URL)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RolloutConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/api/rollouts/{rollout_id}/abort", dependencies=[Depends(require_api_key)])
    def abort_existing_rollout(rollout_id: int) -> dict[str, Any]:
        try:
            return abort_rollout(eff_db, rollout_id, app.state.mqtt_publish)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/events")
    def list_events(limit: int = Query(default=100, ge=1, le=500)) -> list[dict[str, Any]]:
        return eff_db.list_events(limit=limit)

    @app.post("/api/attacks/dispatch", dependencies=[Depends(require_api_key)])
    def dispatch_security_test(req: AttackDispatchRequest) -> dict[str, Any]:
        """Injecte une commande OTA malveillante pour valider la défense Zero-Trust côté ESP32-S3."""
        fw = eff_db.get_firmware(req.base_version)
        if not fw:
            raise HTTPException(status_code=404, detail=f"Firmware de base v{req.base_version} requis")
        raw = (eff_releases / fw["filename"]).read_bytes()
        token = secrets.token_hex(8)

        if req.attack_type == "unsigned":
            staged_attacks[token] = raw
            payload = {
                "version": req.version,
                "url": f"{BASE_URL}/api/attacks/binary/{token}",
                "sha256": compute_sha256(raw),
                "signature": "",
                "size": len(raw),
                "rollout_id": 0,
            }
        elif req.attack_type == "tampered":
            mutated = bytearray(raw)
            mutated[len(mutated) // 2] ^= 0xFF
            mutated_bytes = bytes(mutated)
            staged_attacks[token] = mutated_bytes
            payload = {
                "version": req.version,
                "url": f"{BASE_URL}/api/attacks/binary/{token}",
                "sha256": compute_sha256(mutated_bytes),
                "signature": fw["signature"],
                "size": len(mutated_bytes),
                "rollout_id": 0,
            }
        elif req.attack_type == "bad_hash":
            mutated = bytearray(raw)
            mutated[len(mutated) // 3] ^= 0x55
            staged_attacks[token] = bytes(mutated)
            payload = {
                "version": req.version,
                "url": f"{BASE_URL}/api/attacks/binary/{token}",
                "sha256": fw["sha256"],
                "signature": fw["signature"],
                "size": len(mutated),
                "rollout_id": 0,
            }
        elif req.attack_type == "downgrade":
            staged_attacks[token] = raw
            payload = {
                "version": fw["version"],
                "url": f"{BASE_URL}/api/attacks/binary/{token}",
                "sha256": fw["sha256"],
                "signature": fw["signature"],
                "size": len(raw),
                "rollout_id": 0,
            }
        elif req.attack_type == "network_cut":
            staged_attacks[token] = raw
            payload = {
                "version": req.version,
                "url": f"{BASE_URL}/api/attacks/binary/{token}?truncate_pct={req.truncate_pct}",
                "sha256": fw["sha256"],
                "signature": fw["signature"],
                "size": len(raw),
                "rollout_id": 0,
            }
        else:
            raise HTTPException(status_code=400, detail="attack_type inconnu")

        app.state.mqtt_publish(req.device_id, payload)
        eff_db.insert_event(
            device_id=req.device_id,
            event_type="ATTACK_TEST_DISPATCHED",
            severity="warning",
            to_version=payload["version"],
            detail=f"Scénario sécurité '{req.attack_type}' envoyé vers {req.device_id}",
        )
        return {"dispatched": True, "attack_type": req.attack_type, "device_id": req.device_id}

    @app.get("/api/attacks/binary/{token}")
    def serve_attack_binary(token: str, truncate_pct: int | None = Query(default=None, ge=5, le=95)) -> Response:
        data = staged_attacks.get(token)
        if data is None:
            raise HTTPException(status_code=404, detail="Artefact de test introuvable")
        if truncate_pct is not None:
            cut = max(1, (len(data) * truncate_pct) // 100)
            # Déclare la taille complète mais coupe le flux TCP/HTTP pour simuler une coupure réseau/alimentation
            def _truncated():
                yield data[:cut]

            return StreamingResponse(
                _truncated(),
                media_type="application/octet-stream",
                headers={"Content-Length": str(len(data))},
            )
        return Response(content=data, media_type="application/octet-stream")

    static_dir = ROOT_DIR / "static"
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app


app = create_app()
