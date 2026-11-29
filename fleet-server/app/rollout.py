"""Moteur de déploiement progressif Canary (10% -> validation -> 100%) et arrêt automatique."""

from __future__ import annotations

import math
from typing import Any, Callable

from .db import FleetDB

PublishOTAFn = Callable[[str, dict[str, Any]], None]

HALT_EVENTS = {
    "OTA_ROLLBACK",
    "OTA_ABORTED_NETWORK",
    "OTA_FAILED",
    "SECURITY_REJECT_SIGNATURE",
    "SECURITY_REJECT_UNSIGNED",
    "SECURITY_REJECT_HASH",
    "SECURITY_REJECT_DOWNGRADE",
}

EVENT_TO_LED = {
    "OTA_STARTED": "ota_progress",
    "OTA_VERIFIED": "ota_progress",
    "OTA_APPLIED": "booting",
    "OTA_VALIDATED": "healthy",
    "OTA_ABORTED_NETWORK": "healthy",
    "OTA_FAILED": "healthy",
    "OTA_ROLLBACK": "rollback",
    "SECURITY_REJECT_UNSIGNED": "security_alert",
    "SECURITY_REJECT_DOWNGRADE": "security_alert",
    "SECURITY_REJECT_INSECURE_URL": "security_alert",
    "SECURITY_REJECT_HASH": "security_alert",
    "SECURITY_REJECT_SIGNATURE": "security_alert",
}


class RolloutConflictError(Exception):
    pass


def select_canary_devices(devices: list[dict[str, Any]], canary_percent: int) -> list[str]:
    online = [d for d in devices if d.get("status") == "online"]
    if not online:
        return []
    count = max(1, math.ceil(len(online) * canary_percent / 100))
    count = min(count, len(online))
    ordered = sorted(online, key=lambda d: (0 if d.get("is_canary") else 1, d["device_id"]))
    return [d["device_id"] for d in ordered[:count]]


def _build_ota_payload(fw: dict[str, Any], base_url: str, rollout_id: int) -> dict[str, Any]:
    return {
        "version": fw["version"],
        "url": f"{base_url.rstrip('/')}/api/firmwares/{fw['version']}/binary?rollout_id={rollout_id}",
        "sha256": fw["sha256"],
        "signature": fw["signature"],
        "size": fw["size"],
        "rollout_id": rollout_id,
    }


def start_canary_rollout(
    db: FleetDB,
    publish_ota: PublishOTAFn,
    version: str,
    base_url: str,
    canary_percent: int = 10,
    auto_promote: bool = False,
) -> dict[str, Any]:
    fw = db.get_firmware(version)
    if not fw:
        raise ValueError(f"Firmware v{version} introuvable")

    devices = db.list_devices()
    online_ids = [d["device_id"] for d in devices if d.get("status") == "online"]
    if not online_ids:
        raise RolloutConflictError("Aucun appareil en ligne pour démarrer le déploiement")

    canary_ids = select_canary_devices(devices, canary_percent)
    prod_ids = [did for did in online_ids if did not in canary_ids]

    rollout = db.create_rollout_record(version, canary_percent, auto_promote, canary_ids, prod_ids)
    payload = _build_ota_payload(fw, base_url, rollout["id"])
    for did in canary_ids:
        publish_ota(did, payload)

    db.insert_event(
        device_id="fleet-server",
        event_type="ROLLOUT_CANARY_STARTED",
        severity="info",
        to_version=version,
        detail=f"Canary {canary_percent}% envoyé à {', '.join(canary_ids)}",
        rollout_id=rollout["id"],
    )
    return rollout


def promote_rollout(
    db: FleetDB,
    publish_ota: PublishOTAFn,
    rollout_id: int,
    base_url: str,
) -> dict[str, Any]:
    rollout = db.get_rollout(rollout_id)
    if not rollout:
        raise ValueError("Déploiement introuvable")
    if rollout["state"] == "halted_rollback":
        raise RolloutConflictError("Promotion refusée : déploiement bloqué suite à un rollback ou rejet sécurité")
    if rollout["state"] != "canary_passed":
        raise RolloutConflictError(f"Promotion impossible dans l'état '{rollout['state']}' (canary non validé)")

    fw = db.get_firmware(rollout["version"])
    if not fw:
        raise ValueError("Firmware cible introuvable")

    prod_targets = [t["device_id"] for t in rollout["targets"] if t["wave"] == "production"]
    if not prod_targets:
        db.update_rollout_state(rollout_id, "completed")
        return db.get_rollout(rollout_id)  # type: ignore[return-value]

    db.update_rollout_state(rollout_id, "rolling_out_all")
    db.mark_wave_dispatched(rollout_id, "production")
    payload = _build_ota_payload(fw, base_url, rollout_id)
    for did in prod_targets:
        publish_ota(did, payload)

    db.insert_event(
        device_id="fleet-server",
        event_type="ROLLOUT_PROMOTED",
        severity="info",
        to_version=rollout["version"],
        detail=f"Promotion 100% envoyée à {', '.join(prod_targets)}",
        rollout_id=rollout_id,
    )
    return db.get_rollout(rollout_id)  # type: ignore[return-value]


def abort_rollout(db: FleetDB, rollout_id: int, publish_ota: PublishOTAFn | None = None) -> dict[str, Any]:
    rollout = db.get_rollout(rollout_id)
    if not rollout:
        raise ValueError("Déploiement introuvable")
    db.update_rollout_state(rollout_id, "aborted")
    db.abort_pending_targets(rollout_id)
    if publish_ota:
        for t in rollout["targets"]:
            publish_ota(t["device_id"], {"action": "abort", "rollout_id": rollout_id})
    db.insert_event(
        device_id="fleet-server",
        event_type="ROLLOUT_ABORTED",
        severity="warning",
        to_version=rollout["version"],
        detail="Déploiement interrompu manuellement",
        rollout_id=rollout_id,
    )
    return db.get_rollout(rollout_id)  # type: ignore[return-value]


def handle_device_event(
    db: FleetDB,
    publish_ota: PublishOTAFn,
    event: dict[str, Any],
    base_url: str,
) -> None:
    device_id = str(event.get("device_id", "unknown"))
    event_type = str(event.get("event_type", "UNKNOWN"))
    severity = str(event.get("severity", "info"))
    from_version = str(event.get("from_version", ""))
    to_version = str(event.get("to_version", ""))
    detail = str(event.get("detail", ""))
    rollout_id = int(event.get("rollout_id", 0) or 0)

    rollout = db.get_rollout(rollout_id) if rollout_id > 0 else db.find_active_rollout_for_device(device_id)
    effective_rid = rollout["id"] if rollout else rollout_id

    db.insert_event(
        device_id=device_id,
        event_type=event_type,
        severity=severity,
        from_version=from_version,
        to_version=to_version,
        detail=detail,
        rollout_id=effective_rid,
    )
    if event_type in EVENT_TO_LED:
        db.set_device_led_state(device_id, EVENT_TO_LED[event_type])

    if not rollout:
        return

    rid = rollout["id"]
    if event_type in HALT_EVENTS and rollout["state"] in ("canary_in_progress", "canary_passed", "rolling_out_all"):
        target_status = "rolled_back" if event_type in ("OTA_ROLLBACK", "OTA_ABORTED_NETWORK", "OTA_FAILED") else "rejected"
        db.update_target_status(rid, device_id, target_status)
        db.abort_pending_targets(rid)
        db.update_rollout_state(rid, "halted_rollback")
        db.insert_event(
            device_id="fleet-server",
            event_type="ROLLOUT_AUTO_HALTED",
            severity="critical",
            to_version=rollout["version"],
            detail=f"Arrêt automatique suite à {event_type} sur {device_id}",
            rollout_id=rid,
        )
        return

    if event_type == "OTA_VALIDATED" and rollout["state"] in ("canary_in_progress", "rolling_out_all"):
        db.update_target_status(rid, device_id, "validated")
        refreshed = db.get_rollout(rid)
        if not refreshed:
            return
        targets = refreshed["targets"]
        canary_targets = [t for t in targets if t["wave"] == "canary"]
        prod_targets = [t for t in targets if t["wave"] == "production"]

        if refreshed["state"] == "canary_in_progress" and canary_targets and all(
            t["status"] == "validated" for t in canary_targets
        ):
            if not prod_targets:
                db.update_rollout_state(rid, "completed")
            else:
                db.update_rollout_state(rid, "canary_passed")
                if refreshed["auto_promote"]:
                    promote_rollout(db, publish_ota, rid, base_url)
        elif refreshed["state"] == "rolling_out_all" and all(t["status"] == "validated" for t in targets):
            db.update_rollout_state(rid, "completed")
