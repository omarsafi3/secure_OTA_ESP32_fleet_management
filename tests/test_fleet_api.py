"""Tests d'intégration FastAPI (authentification API, rejet binaire altéré, cycle rollout)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
_import_tmp = Path(tempfile.mkdtemp(prefix="ota_test_import_"))
os.environ.setdefault("FLEET_DB_PATH", str(_import_tmp / "import.db"))
os.environ.setdefault("FLEET_RELEASES_DIR", str(_import_tmp / "releases"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "fleet-server"))

from app.main import create_app
from sign_firmware import sign_bytes

API_HEADERS = {"X-API-Key": "isims-ota-admin-key-2026"}


def test_api_auth_upload_and_rollout(tmp_path: Path):
    app = create_app(
        enable_mqtt=False,
        db_path=tmp_path / "test.db",
        releases_dir=tmp_path / "releases",
        pub_key_path=ROOT / "keys" / "fw_sign_pub.pem",
    )
    dispatched = []
    app.state.mqtt_publish = lambda did, payload: dispatched.append((did, payload))

    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/").status_code == 200

        # Upload sans clé API -> 401
        resp_unauth = client.post(
            "/api/firmwares",
            data={"version": "1.1.0", "signature": "abc"},
            files={"file": ("fw.bin", b"123", "application/octet-stream")},
        )
        assert resp_unauth.status_code == 401

        # Upload avec signature invalide -> 400
        resp_bad_sig = client.post(
            "/api/firmwares",
            headers=API_HEADERS,
            data={"version": "1.1.0", "signature": "aW52YWxpZF9zaWc="},
            files={"file": ("fw.bin", b"MALICIOUS", "application/octet-stream")},
        )
        assert resp_bad_sig.status_code == 400

        # Upload avec signature RSA-3072 valide -> 200
        fw_bytes = b"VALID-ESP32S3-IMAGE-DATA"
        _, sig_b64 = sign_bytes(fw_bytes, (ROOT / "keys" / "secure_boot_signing_key.pem").read_bytes())
        resp_ok = client.post(
            "/api/firmwares",
            headers=API_HEADERS,
            data={"version": "1.1.0", "signature": sig_b64, "notes": "test"},
            files={"file": ("fw.bin", fw_bytes, "application/octet-stream")},
        )
        assert resp_ok.status_code == 200
        assert resp_ok.json()["version"] == "1.1.0"

        # Seed un device et démarrer un canary
        app.state.db.upsert_telemetry({"device_id": "esp32s3-01", "version": "1.0.0", "status": "online", "is_canary": True})
        r = client.post("/api/rollouts", headers=API_HEADERS, json={"version": "1.1.0", "canary_percent": 10})
        assert r.status_code == 200
        assert len(dispatched) == 1 and dispatched[0][0] == "esp32s3-01"
        rid = r.json()["id"]
        assert f"rollout_id={rid}" in dispatched[0][1]["url"]
        assert client.get(f"/api/firmwares/1.1.0/binary?rollout_id={rid}").status_code == 200

        # Interrompre le déploiement bloque immédiatement le téléchargement binaire
        aborted = client.post(f"/api/rollouts/{rid}/abort", headers=API_HEADERS)
        assert aborted.status_code == 200
        assert aborted.json()["state"] == "aborted"
        assert aborted.json()["targets"][0]["status"] == "aborted"
        assert client.get(f"/api/firmwares/1.1.0/binary?rollout_id={rid}").status_code == 409
