"""Tests unitaires du moteur Canary 10% -> 100% et arrêt automatique sur rollback."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "fleet-server"))

from app.db import FleetDB
from app.rollout import (
    RolloutConflictError,
    handle_device_event,
    promote_rollout,
    select_canary_devices,
    start_canary_rollout,
)


def _seed_fleet(db: FleetDB, count: int) -> None:
    for i in range(1, count + 1):
        db.upsert_telemetry(
            {
                "device_id": f"esp32s3-{i:02d}",
                "version": "1.0.0",
                "partition": "ota_0",
                "status": "online",
                "is_canary": (i == 1),
            }
        )
    db.save_firmware("1.1.0", "firmware_1.1.0.bin", 1234, "a" * 64, "sig_ok")


def test_canary_selection_sizes():
    devs_3 = [{"device_id": f"d{i}", "status": "online", "is_canary": i == 2} for i in range(1, 4)]
    assert select_canary_devices(devs_3, 10) == ["d2"]

    devs_10 = [{"device_id": f"d{i:02d}", "status": "online", "is_canary": i == 1} for i in range(1, 11)]
    assert len(select_canary_devices(devs_10, 10)) == 1

    devs_25 = [{"device_id": f"d{i:02d}", "status": "online", "is_canary": i == 1} for i in range(1, 26)]
    assert len(select_canary_devices(devs_25, 10)) == 3


def test_canary_promotion_flow(tmp_path: Path):
    db = FleetDB(tmp_path / "fleet.db")
    _seed_fleet(db, 3)
    sent: list[tuple[str, dict]] = []

    rollout = start_canary_rollout(db, lambda d, p: sent.append((d, p)), "1.1.0", "https://127.0.0.1:8443", 10)
    assert [d for d, _ in sent] == ["esp32s3-01"]

    # Promotion bloquée tant que le canary n'est pas validé
    with pytest.raises(RolloutConflictError):
        promote_rollout(db, lambda d, p: sent.append((d, p)), rollout["id"], "https://127.0.0.1:8443")

    handle_device_event(
        db,
        lambda d, p: sent.append((d, p)),
        {"device_id": "esp32s3-01", "event_type": "OTA_VALIDATED", "severity": "info", "rollout_id": rollout["id"]},
        "https://127.0.0.1:8443",
    )
    assert db.get_rollout(rollout["id"])["state"] == "canary_passed"

    promote_rollout(db, lambda d, p: sent.append((d, p)), rollout["id"], "https://127.0.0.1:8443")
    assert sorted(d for d, _ in sent[1:]) == ["esp32s3-02", "esp32s3-03"]

    for d in ("esp32s3-02", "esp32s3-03"):
        handle_device_event(
            db,
            lambda x, y: None,
            {"device_id": d, "event_type": "OTA_VALIDATED", "severity": "info", "rollout_id": rollout["id"]},
            "https://127.0.0.1:8443",
        )
    assert db.get_rollout(rollout["id"])["state"] == "completed"


def test_canary_auto_halts_on_rollback(tmp_path: Path):
    db = FleetDB(tmp_path / "fleet.db")
    _seed_fleet(db, 3)
    sent: list[tuple[str, dict]] = []

    rollout = start_canary_rollout(db, lambda d, p: sent.append((d, p)), "1.1.0", "https://127.0.0.1:8443", 10)
    handle_device_event(
        db,
        lambda d, p: sent.append((d, p)),
        {"device_id": "esp32s3-01", "event_type": "OTA_ROLLBACK", "severity": "critical", "rollout_id": rollout["id"]},
        "https://127.0.0.1:8443",
    )
    assert db.get_rollout(rollout["id"])["state"] == "halted_rollback"
    with pytest.raises(RolloutConflictError):
        promote_rollout(db, lambda d, p: sent.append((d, p)), rollout["id"], "https://127.0.0.1:8443")
    assert len(sent) == 1  # Aucune commande envoyée aux nœuds production


def test_telemetry_preserves_canary_after_status_lwt(tmp_path: Path):
    db = FleetDB(tmp_path / "fleet.db")
    db.set_device_status("esp32s3-01", "online")
    db.upsert_telemetry({"device_id": "esp32s3-01", "version": "1.0.0", "status": "online", "is_canary": True})
    assert db.get_device("esp32s3-01")["is_canary"] == 1
    db.set_device_canary("esp32s3-01", False)
    db.upsert_telemetry({"device_id": "esp32s3-01", "version": "1.0.0", "status": "online", "is_canary": True})
    assert db.get_device("esp32s3-01")["is_canary"] == 0


def test_irl_led_state_lifecycle(tmp_path: Path):
    db = FleetDB(tmp_path / "fleet.db")
    db.upsert_telemetry({"device_id": "d1", "version": "1.0.0", "boot_count": 1, "status": "online"})
    assert db.get_device("d1")["led_state"] == "healthy"

    # Rejet sécurité -> LED Rouge reste allumée tant que boot_count ne change pas
    handle_device_event(
        db, lambda *_: None,
        {"device_id": "d1", "event_type": "SECURITY_REJECT_UNSIGNED", "severity": "critical"},
        "https://127.0.0.1:8443",
    )
    assert db.get_device("d1")["led_state"] == "security_alert"
    db.upsert_telemetry({"device_id": "d1", "version": "1.0.0", "boot_count": 1, "status": "online"})
    assert db.get_device("d1")["led_state"] == "security_alert"

    # Reset matériel (boot_count incrémenté) -> retour à LED_HEALTHY (Vert)
    db.upsert_telemetry({"device_id": "d1", "version": "1.0.0", "boot_count": 2, "status": "online"})
    assert db.get_device("d1")["led_state"] == "healthy"

    # Rollback -> Rouge+Bleu puis offline pendant reboot, puis reprise -> Vert
    handle_device_event(
        db, lambda *_: None,
        {"device_id": "d1", "event_type": "OTA_ROLLBACK", "severity": "critical"},
        "https://127.0.0.1:8443",
    )
    assert db.get_device("d1")["led_state"] == "rollback"
    db.set_device_status("d1", "offline")
    assert db.get_device("d1")["led_state"] == "rollback"
    db.upsert_telemetry({"device_id": "d1", "version": "1.0.0", "boot_count": 3, "status": "online"})
    assert db.get_device("d1")["led_state"] == "healthy"

    # Extinction électrique -> offline -> off
    db.set_device_status("d1", "offline")
    assert db.get_device("d1")["led_state"] == "off"


def test_canary_auto_halts_on_network_cut(tmp_path: Path):
    db = FleetDB(tmp_path / "fleet.db")
    _seed_fleet(db, 3)
    sent: list[tuple[str, dict]] = []

    rollout = start_canary_rollout(db, lambda d, p: sent.append((d, p)), "1.1.0", "https://127.0.0.1:8443", 10)
    handle_device_event(
        db,
        lambda d, p: sent.append((d, p)),
        {"device_id": "esp32s3-01", "event_type": "OTA_ABORTED_NETWORK", "severity": "warning", "rollout_id": rollout["id"]},
        "https://127.0.0.1:8443",
    )
    res = db.get_rollout(rollout["id"])
    assert res["state"] == "halted_rollback"
    assert next(t for t in res["targets"] if t["device_id"] == "esp32s3-01")["status"] == "rolled_back"
    assert len(sent) == 1
