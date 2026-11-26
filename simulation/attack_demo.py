#!/usr/bin/env python3
"""Démonstration automatisée des 6 scénarios Canary, Robustesse et Attaque contre la flotte."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
RELEASES_DIR = ROOT / "firmware" / "releases"
CA_CERT = ROOT / "certs" / "ca.crt"
RESULTS_PATH = ROOT / "tests" / "security" / "attack_results.json"

BASE_URL = "https://127.0.0.1:8443"
HEADERS = {"X-API-Key": "isims-ota-admin-key-2026"}


def wait_until(predicate, timeout_s: float = 20.0, step_s: float = 0.4) -> Any:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        val = predicate()
        if val:
            return val
        time.sleep(step_s)
    raise TimeoutError("Délai d'attente dépassé")


def upload_release(client: httpx.Client, bin_name: str, manifest_name: str, notes: str) -> dict[str, Any]:
    manifest = json.loads((RELEASES_DIR / manifest_name).read_text(encoding="utf-8"))
    bin_bytes = (RELEASES_DIR / bin_name).read_bytes()
    resp = client.post(
        f"{BASE_URL}/api/firmwares",
        headers=HEADERS,
        data={"version": manifest["version"], "signature": manifest["signature"], "notes": notes},
        files={"file": (bin_name, bin_bytes, "application/octet-stream")},
    )
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    results: list[dict[str, Any]] = []

    with httpx.Client(verify=str(CA_CERT), timeout=20.0) as client:
        # Vérifier que les 3 ESP32-S3 virtuels sont en ligne
        devices = wait_until(
            lambda: (ds := client.get(f"{BASE_URL}/api/devices").json())
            if len([d for d in client.get(f"{BASE_URL}/api/devices").json() if d["status"] == "online"]) >= 3
            else None,
            timeout_s=25.0,
        )
        print(f"[DEMO] {len(devices)} appareils détectés en ligne.")

        # Publier v1.0.0 de référence pour le test de downgrade
        upload_release(client, "firmware_v1.0.0.bin", "manifest_firmware_v1.0.0.json", "Baseline stable")

        # SCÉNARIO 1 : Déploiement progressif Canary v1.0.0 -> v1.1.0 (10% puis 100%)
        t0 = time.monotonic()
        upload_release(client, "firmware_v1.1.0.bin", "manifest_firmware_v1.1.0.json", "Mise à jour stable v1.1.0")
        r1 = client.post(f"{BASE_URL}/api/rollouts", headers=HEADERS, json={"version": "1.1.0", "canary_percent": 10}).json()
        rid1 = r1["id"]
        wait_until(lambda: next((r for r in client.get(f"{BASE_URL}/api/rollouts").json() if r["id"] == rid1 and r["state"] == "canary_passed"), None))
        client.post(f"{BASE_URL}/api/rollouts/{rid1}/promote", headers=HEADERS).raise_for_status()
        wait_until(lambda: next((r for r in client.get(f"{BASE_URL}/api/rollouts").json() if r["id"] == rid1 and r["state"] == "completed"), None))
        ds1 = client.get(f"{BASE_URL}/api/devices").json()
        assert all(d["version"] == "1.1.0" and d["partition"] == "ota_1" for d in ds1), ds1
        results.append({
            "scenario": "1_canary_rollout_v1_1_0",
            "title": "Déploiement Canary 10% puis Promotion 100% (v1.0.0 -> v1.1.0)",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": "3/3 ESP32-S3 passés sur ota_1 v1.1.0",
        })
        print("[PASS] Scénario 1 : Canary -> 100% v1.1.0")

        # SCÉNARIO 2 : Attaque firmware non signé
        t0 = time.monotonic()
        before_id = client.get(f"{BASE_URL}/api/events?limit=1").json()[0]["id"]
        client.post(f"{BASE_URL}/api/attacks/dispatch", headers=HEADERS, json={
            "device_id": "esp32s3-01", "attack_type": "unsigned", "version": "1.9.0", "base_version": "1.1.0"
        }).raise_for_status()
        ev2 = wait_until(lambda: next((e for e in client.get(f"{BASE_URL}/api/events?limit=20").json() if e["id"] > before_id and e["event_type"] == "SECURITY_REJECT_UNSIGNED"), None))
        results.append({
            "scenario": "2_attack_unsigned_firmware",
            "title": "Injection de firmware non signé",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": ev2["detail"],
        })
        print("[PASS] Scénario 2 : Firmware non signé rejeté")

        # SCÉNARIO 3 : Attaque binaire altéré (1 octet modifié)
        t0 = time.monotonic()
        before_id = client.get(f"{BASE_URL}/api/events?limit=1").json()[0]["id"]
        client.post(f"{BASE_URL}/api/attacks/dispatch", headers=HEADERS, json={
            "device_id": "esp32s3-01", "attack_type": "tampered", "version": "1.9.1", "base_version": "1.1.0"
        }).raise_for_status()
        ev3 = wait_until(lambda: next((e for e in client.get(f"{BASE_URL}/api/events?limit=20").json() if e["id"] > before_id and e["event_type"] == "SECURITY_REJECT_SIGNATURE"), None))
        results.append({
            "scenario": "3_attack_tampered_binary",
            "title": "Altération binaire (1 octet modifié, signature RSA-3072 invalide)",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": ev3["detail"],
        })
        print("[PASS] Scénario 3 : Binaire altéré rejeté")

        # SCÉNARIO 4 : Coupure réseau / alimentation à 45% pendant le téléchargement OTA
        t0 = time.monotonic()
        before_id = client.get(f"{BASE_URL}/api/events?limit=1").json()[0]["id"]
        client.post(f"{BASE_URL}/api/attacks/dispatch", headers=HEADERS, json={
            "device_id": "esp32s3-02", "attack_type": "network_cut", "version": "1.9.2", "base_version": "1.1.0", "truncate_pct": 45
        }).raise_for_status()
        ev4 = wait_until(lambda: next((e for e in client.get(f"{BASE_URL}/api/events?limit=20").json() if e["id"] > before_id and e["event_type"] == "OTA_ABORTED_NETWORK"), None))
        d2 = next(d for d in client.get(f"{BASE_URL}/api/devices").json() if d["device_id"] == "esp32s3-02")
        assert d2["version"] == "1.1.0" and d2["partition"] == "ota_1"
        results.append({
            "scenario": "4_robustness_power_cut_mid_ota",
            "title": "Coupure à 45% du téléchargement OTA (aucun briquage)",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": ev4["detail"],
        })
        print("[PASS] Scénario 4 : Coupure mid-OTA gérée sans briquage")

        # SCÉNARIO 5 : Firmware défectueux signé v1.2.0-faulty -> Rollback auto + Arrêt Canary
        t0 = time.monotonic()
        upload_release(client, "firmware_v1.2.0-faulty.bin", "manifest_firmware_v1.2.0-faulty.json", "Firmware avec panne au boot")
        r5 = client.post(f"{BASE_URL}/api/rollouts", headers=HEADERS, json={"version": "1.2.0", "canary_percent": 10}).json()
        rid5 = r5["id"]
        halted = wait_until(lambda: next((r for r in client.get(f"{BASE_URL}/api/rollouts").json() if r["id"] == rid5 and r["state"] == "halted_rollback"), None))
        # Vérifier que la promotion forcée est bloquée (HTTP 409) et que esp32s3-02/03 sont intacts
        promote_resp = client.post(f"{BASE_URL}/api/rollouts/{rid5}/promote", headers=HEADERS)
        assert promote_resp.status_code == 409, promote_resp.text
        ds5 = client.get(f"{BASE_URL}/api/devices").json()
        assert all(d["version"] == "1.1.0" for d in ds5), ds5
        canary_dev = next(d for d in ds5 if d["device_id"] == "esp32s3-01")
        assert canary_dev["rollback_count"] >= 1
        results.append({
            "scenario": "5_faulty_firmware_auto_rollback_canary_halt",
            "title": "Firmware signé défaillant v1.2.0 -> Rollback auto & Arrêt Canary",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": f"Rollback #{canary_dev['rollback_count']} sur {canary_dev['device_id']}; état={halted['state']}; flotte prod intacte",
        })
        print("[PASS] Scénario 5 : Rollback automatique & arrêt Canary")

        # SCÉNARIO 6 : Tentative de rétrogradation (Downgrade v1.1.0 -> v1.0.0)
        t0 = time.monotonic()
        before_id = client.get(f"{BASE_URL}/api/events?limit=1").json()[0]["id"]
        client.post(f"{BASE_URL}/api/attacks/dispatch", headers=HEADERS, json={
            "device_id": "esp32s3-03", "attack_type": "downgrade", "version": "1.0.0", "base_version": "1.0.0"
        }).raise_for_status()
        ev6 = wait_until(lambda: next((e for e in client.get(f"{BASE_URL}/api/events?limit=20").json() if e["id"] > before_id and e["event_type"] == "SECURITY_REJECT_DOWNGRADE"), None))
        results.append({
            "scenario": "6_attack_version_downgrade",
            "title": "Tentative de rétrogradation (Anti-Rollback SemVer v1.1.0 -> v1.0.0)",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": ev6["detail"],
        })
        print("[PASS] Scénario 6 : Downgrade bloqué")

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps({"all_passed": True, "scenarios": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[DEMO] Tous les scénarios ont réussi. Résultats enregistrés dans {RESULTS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
