#!/usr/bin/env python3
"""Suite de tests de bout en bout sur les 3 cartes physiques ESP32-S3 N8R2."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent.parent
RELEASES_DIR = ROOT / "firmware" / "releases"
DEFAULT_CA = ROOT / "certs" / "ca.crt"
RESULTS_OUT = Path(__file__).resolve().parent / "hardware_test_results.json"


def wait_until(predicate, timeout_s: float = 120.0, step_s: float = 0.8) -> Any:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        val = predicate()
        if val:
            return val
        time.sleep(step_s)
    raise TimeoutError(f"Délai d'attente dépassé ({timeout_s:.0f}s)")


def upload_release(
    client: httpx.Client,
    base_url: str,
    headers: dict[str, str],
    bin_name: str,
    manifest_name: str,
    notes: str,
) -> dict[str, Any]:
    manifest = json.loads((RELEASES_DIR / manifest_name).read_text(encoding="utf-8"))
    bin_bytes = (RELEASES_DIR / bin_name).read_bytes()
    resp = client.post(
        f"{base_url}/api/firmwares",
        headers=headers,
        data={"version": manifest["version"], "signature": manifest["signature"], "notes": notes},
        files={"file": (bin_name, bin_bytes, "application/octet-stream")},
    )
    resp.raise_for_status()
    return resp.json()


def get_devices_map(client: httpx.Client, base_url: str) -> dict[str, dict[str, Any]]:
    return {d["device_id"]: d for d in client.get(f"{base_url}/api/devices").json()}


def wait_devices(
    client: httpx.Client,
    base_url: str,
    check,
    timeout_s: float = 45.0,
) -> dict[str, dict[str, Any]]:
    def _poll():
        dm = get_devices_map(client, base_url)
        return dm if check(dm) else None

    return wait_until(_poll, timeout_s=timeout_s)


def latest_event_id(client: httpx.Client, base_url: str) -> int:
    evs = client.get(f"{base_url}/api/events?limit=1").json()
    return evs[0]["id"] if evs else 0


def wait_for_event(
    client: httpx.Client,
    base_url: str,
    after_id: int,
    device_id: str,
    event_type: str,
    timeout_s: float = 90.0,
) -> dict[str, Any]:
    def _find():
        evs = client.get(f"{base_url}/api/events?limit=40").json()
        return next(
            (e for e in evs if e["id"] > after_id and e["device_id"] == device_id and e["event_type"] == event_type),
            None,
        )

    return wait_until(_find, timeout_s=timeout_s)


OTHER_PART = {"ota_0": "ota_1", "ota_1": "ota_0"}
# Séquence disponible par version de départ : (cible_saine_1, binaire_fautif, ver_fautive, cible_reprise)
VERSION_PLAN: dict[str, tuple[str, str, str, str]] = {
    "1.0.0": ("1.1.0", "firmware_v1.2.0-faulty.bin", "1.2.0", "1.3.0"),
    "1.1.0": ("1.3.0", "firmware_v1.6.0-faulty.bin", "1.6.0", "1.4.0"),
    "1.3.0": ("1.4.0", "firmware_v1.6.0-faulty.bin", "1.6.0", "1.5.0"),
}


def run_suite(base_url: str, api_key: str, ca_cert: Path, timeout_s: float) -> list[dict[str, Any]]:
    sys.stdout.reconfigure(line_buffering=True)
    headers = {"X-API-Key": api_key}
    results: list[dict[str, Any]] = []

    with httpx.Client(verify=str(ca_cert), timeout=30.0) as client:
        health = client.get(f"{base_url}/api/health").json()
        assert health.get("mqtt_connected") is True, f"MQTT non connecté: {health}"

        devs = get_devices_map(client, base_url)
        online = [d for d in devs.values() if d["status"] == "online"]
        assert len(online) >= 3, f"3 cartes physiques en ligne requises, trouvé {len(online)}"
        canaries = [d["device_id"] for d in online if d["is_canary"]]
        prods = sorted(d["device_id"] for d in online if not d["is_canary"])
        assert len(canaries) == 1 and len(prods) >= 2, f"Topologie Canary=1/Prod>=2 requise: {devs}"

        canary_id = canaries[0]
        prod_a, prod_b = prods[0], prods[1]
        fleet_ids = (canary_id, prod_a, prod_b)
        start_versions = {x: devs[x]["version"] for x in fleet_ids}
        assert len(set(start_versions.values())) == 1, f"Versions initiales hétérogènes: {start_versions}"
        base_ver = start_versions[canary_id]
        assert base_ver in VERSION_PLAN, f"Aucun plan OTA précompilé depuis v{base_ver}: {list(VERSION_PLAN)}"
        first_ver, faulty_bin, faulty_ver, recovery_ver = VERSION_PLAN[base_ver]
        faulty_manifest = f"manifest_{faulty_bin.removesuffix('.bin')}.json"

        start_parts = {x: devs[x]["partition"] for x in fleet_ids}
        part_after_1 = {x: OTHER_PART[start_parts[x]] for x in fleet_ids}
        part_after_9 = {x: OTHER_PART[part_after_1[x]] for x in fleet_ids}
        start_boots = {x: devs[x]["boot_count"] for x in fleet_ids}
        start_rb = devs[canary_id]["rollback_count"]
        print(
            f"[HW-TEST] Flotte : Canary={canary_id} | Prod={prod_a}, {prod_b} | "
            f"v{base_ver} -> v{first_ver} -> v{faulty_ver}(fault) -> v{recovery_ver}"
        )

        # 1. Canary 10% -> 100% (base_ver -> first_ver)
        t0 = time.monotonic()
        upload_release(client, base_url, headers, f"firmware_v{first_ver}.bin", f"manifest_firmware_v{first_ver}.json", f"HW test v{first_ver}")
        r1 = client.post(f"{base_url}/api/rollouts", headers=headers, json={"version": first_ver, "canary_percent": 10}).json()
        rid1 = r1["id"]
        assert [t["device_id"] for t in r1["targets"] if t["wave"] == "canary"] == [canary_id]

        wait_until(
            lambda: next((r for r in client.get(f"{base_url}/api/rollouts").json() if r["id"] == rid1 and r["state"] == "canary_passed"), None),
            timeout_s=timeout_s,
        )
        mid_devs = wait_devices(
            client, base_url,
            lambda dm: dm[canary_id]["version"] == first_ver and dm[canary_id]["status"] == "online",
        )
        assert mid_devs[canary_id]["partition"] == part_after_1[canary_id]
        assert mid_devs[prod_a]["version"] == base_ver and mid_devs[prod_b]["version"] == base_ver

        client.post(f"{base_url}/api/rollouts/{rid1}/promote", headers=headers).raise_for_status()
        wait_until(
            lambda: next((r for r in client.get(f"{base_url}/api/rollouts").json() if r["id"] == rid1 and r["state"] == "completed"), None),
            timeout_s=timeout_s,
        )
        wait_devices(
            client, base_url,
            lambda dm: all(dm[x]["status"] == "online" and dm[x]["version"] == first_ver and dm[x]["partition"] == part_after_1[x] for x in fleet_ids),
        )
        results.append({
            "test": "1_canary_rollout",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": f"3/3 ESP32-S3 physiques v{base_ver} -> v{first_ver} sur {part_after_1[canary_id]} (Canary {canary_id} validé avant prod)",
        })
        print(f"[PASS] Test 1 ({results[-1]['duration_s']}s) : Canary -> 100% v{first_ver}")

        # 2. Contrôles d'accès & intégrité serveur
        t0 = time.monotonic()
        r_unauth = client.post(f"{base_url}/api/firmwares", data={"version": "9.9.9", "signature": "x"}, files={"file": ("x.bin", b"123")})
        assert r_unauth.status_code == 401
        r_bad = client.post(f"{base_url}/api/firmwares", headers=headers, data={"version": "9.9.9", "signature": "aW52YWxpZA=="}, files={"file": ("x.bin", b"123")})
        assert r_bad.status_code == 400
        results.append({
            "test": "2_server_auth_and_signature_gate",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": "HTTP 401 sans clé API, HTTP 400 si signature RSA-3072 invalide",
        })
        print(f"[PASS] Test 2 ({results[-1]['duration_s']}s) : Portes de sécurité serveur")

        # 3. Attaque : firmware non signé (Canary)
        t0 = time.monotonic()
        eid = latest_event_id(client, base_url)
        client.post(f"{base_url}/api/attacks/dispatch", headers=headers, json={"device_id": canary_id, "attack_type": "unsigned", "version": "1.9.0", "base_version": first_ver}).raise_for_status()
        ev = wait_for_event(client, base_url, eid, canary_id, "SECURITY_REJECT_UNSIGNED")
        assert get_devices_map(client, base_url)[canary_id]["version"] == first_ver
        results.append({"test": "3_attack_unsigned", "passed": True, "duration_s": round(time.monotonic() - t0, 2), "evidence": ev["detail"]})
        print(f"[PASS] Test 3 ({results[-1]['duration_s']}s) : Non signé rejeté par {canary_id}")

        # 4. Attaque : binaire altéré 1 octet (Prod A)
        t0 = time.monotonic()
        eid = latest_event_id(client, base_url)
        client.post(f"{base_url}/api/attacks/dispatch", headers=headers, json={"device_id": prod_a, "attack_type": "tampered", "version": "1.9.1", "base_version": first_ver}).raise_for_status()
        ev = wait_for_event(client, base_url, eid, prod_a, "SECURITY_REJECT_SIGNATURE")
        assert get_devices_map(client, base_url)[prod_a]["version"] == first_ver
        results.append({"test": "4_attack_tampered_1byte", "passed": True, "duration_s": round(time.monotonic() - t0, 2), "evidence": ev["detail"]})
        print(f"[PASS] Test 4 ({results[-1]['duration_s']}s) : Binaire altéré rejeté par {prod_a}")

        # 5. Attaque : empreinte SHA-256 non conforme (Prod B)
        t0 = time.monotonic()
        eid = latest_event_id(client, base_url)
        client.post(f"{base_url}/api/attacks/dispatch", headers=headers, json={"device_id": prod_b, "attack_type": "bad_hash", "version": "1.9.2", "base_version": first_ver}).raise_for_status()
        ev = wait_for_event(client, base_url, eid, prod_b, "SECURITY_REJECT_HASH")
        assert get_devices_map(client, base_url)[prod_b]["version"] == first_ver
        results.append({"test": "5_attack_bad_sha256", "passed": True, "duration_s": round(time.monotonic() - t0, 2), "evidence": ev["detail"]})
        print(f"[PASS] Test 5 ({results[-1]['duration_s']}s) : SHA-256 invalide rejeté par {prod_b}")

        # 6. Robustesse : coupure flux HTTPS à 45% (Prod A)
        t0 = time.monotonic()
        eid = latest_event_id(client, base_url)
        client.post(f"{base_url}/api/attacks/dispatch", headers=headers, json={"device_id": prod_a, "attack_type": "network_cut", "version": "1.9.3", "base_version": first_ver, "truncate_pct": 45}).raise_for_status()
        ev = wait_for_event(client, base_url, eid, prod_a, "OTA_ABORTED_NETWORK")
        d_cut = get_devices_map(client, base_url)[prod_a]
        assert d_cut["status"] == "online" and d_cut["version"] == first_ver and d_cut["partition"] == part_after_1[prod_a]
        results.append({"test": "6_robustness_network_cut_45pct", "passed": True, "duration_s": round(time.monotonic() - t0, 2), "evidence": ev["detail"]})
        print(f"[PASS] Test 6 ({results[-1]['duration_s']}s) : Coupure 45% gérée sans briquage sur {prod_a}")

        # 7. Attaque : downgrade first_ver -> 1.0.0 (Prod B)
        t0 = time.monotonic()
        upload_release(client, base_url, headers, "firmware_v1.0.0.bin", "manifest_firmware_v1.0.0.json", "Baseline v1.0.0")
        eid = latest_event_id(client, base_url)
        client.post(f"{base_url}/api/attacks/dispatch", headers=headers, json={"device_id": prod_b, "attack_type": "downgrade", "version": "1.0.0", "base_version": "1.0.0"}).raise_for_status()
        ev = wait_for_event(client, base_url, eid, prod_b, "SECURITY_REJECT_DOWNGRADE")
        assert get_devices_map(client, base_url)[prod_b]["version"] == first_ver
        results.append({"test": "7_attack_semver_downgrade", "passed": True, "duration_s": round(time.monotonic() - t0, 2), "evidence": ev["detail"]})
        print(f"[PASS] Test 7 ({results[-1]['duration_s']}s) : Downgrade bloqué sur {prod_b}")

        # 8. Firmware défectueux signé -> Rollback bootloader + Arrêt Canary
        t0 = time.monotonic()
        upload_release(client, base_url, headers, faulty_bin, faulty_manifest, f"Faulty rollback test v{faulty_ver}")
        r8 = client.post(f"{base_url}/api/rollouts", headers=headers, json={"version": faulty_ver, "canary_percent": 10}).json()
        rid8 = r8["id"]
        wait_until(
            lambda: next((r for r in client.get(f"{base_url}/api/rollouts").json() if r["id"] == rid8 and r["state"] == "halted_rollback"), None),
            timeout_s=timeout_s,
        )
        assert client.post(f"{base_url}/api/rollouts/{rid8}/promote", headers=headers).status_code == 409
        d_rb = wait_devices(
            client, base_url,
            lambda dm: dm[canary_id]["status"] == "online"
            and dm[canary_id]["version"] == first_ver
            and dm[canary_id]["partition"] == part_after_1[canary_id]
            and dm[canary_id]["rollback_count"] >= start_rb + 1,
            timeout_s=60.0,
        )
        assert d_rb[prod_a]["version"] == first_ver and d_rb[prod_b]["version"] == first_ver
        results.append({
            "test": "8_hardware_rollback_and_canary_halt",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": f"{canary_id} rollback_count={d_rb[canary_id]['rollback_count']} (retour {part_after_1[canary_id]} v{first_ver}); halted_rollback; HTTP 409 promote bloqué",
        })
        print(f"[PASS] Test 8 ({results[-1]['duration_s']}s) : Rollback matériel réel v{faulty_ver} -> v{first_ver} + arrêt Canary")

        # 9. Reprise après rollback : mise à jour saine recovery_ver + vérification télémétrie matérielle
        t0 = time.monotonic()
        upload_release(client, base_url, headers, f"firmware_v{recovery_ver}.bin", f"manifest_firmware_v{recovery_ver}.json", f"Recovery release v{recovery_ver}")
        r9 = client.post(f"{base_url}/api/rollouts", headers=headers, json={"version": recovery_ver, "canary_percent": 10}).json()
        rid9 = r9["id"]
        wait_until(
            lambda: next((r for r in client.get(f"{base_url}/api/rollouts").json() if r["id"] == rid9 and r["state"] == "canary_passed"), None),
            timeout_s=timeout_s,
        )
        client.post(f"{base_url}/api/rollouts/{rid9}/promote", headers=headers).raise_for_status()
        wait_until(
            lambda: next((r for r in client.get(f"{base_url}/api/rollouts").json() if r["id"] == rid9 and r["state"] == "completed"), None),
            timeout_s=timeout_s,
        )
        d_rec = wait_devices(
            client, base_url,
            lambda dm: all(dm[x]["status"] == "online" and dm[x]["version"] == recovery_ver and dm[x]["partition"] == part_after_9[x] and dm[x]["ota_state"] == "VALID" for x in fleet_ids),
        )
        for x in fleet_ids:
            assert d_rec[x]["boot_count"] > start_boots[x], f"boot_count non incrémenté sur {x}"
            assert d_rec[x]["free_heap"] > 100_000 and 5.0 <= d_rec[x]["temp_c"] <= 85.0
            assert -90 <= d_rec[x]["rssi_dbm"] <= 0
        assert d_rec[canary_id]["is_canary"] == 1 and d_rec[prod_a]["is_canary"] == 0 and d_rec[prod_b]["is_canary"] == 0
        results.append({
            "test": "9_post_rollback_recovery",
            "passed": True,
            "duration_s": round(time.monotonic() - t0, 2),
            "evidence": f"3/3 ESP32-S3 physiques validés sur {part_after_9[canary_id]} v{recovery_ver} (boots: {[d_rec[x]['boot_count'] for x in fleet_ids]})",
        })
        print(f"[PASS] Test 9 ({results[-1]['duration_s']}s) : Reprise complète v{recovery_ver} sur {part_after_9[canary_id]} (3/3)")

    RESULTS_OUT.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_OUT.write_text(json.dumps({"all_passed": True, "scenarios": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n[HW-TEST] 9/9 TESTS RÉUSSIS SUR MATÉRIEL RÉEL -> {RESULTS_OUT}")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Tests E2E sur flotte physique de 3 ESP32-S3")
    parser.add_argument("--base-url", default="https://10.42.0.1:8443")
    parser.add_argument("--api-key", default="isims-ota-admin-key-2026")
    parser.add_argument("--ca-cert", type=Path, default=DEFAULT_CA)
    parser.add_argument("--timeout", type=float, default=120.0)
    args = parser.parse_args()
    run_suite(args.base_url, args.api_key, args.ca_cert, args.timeout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
