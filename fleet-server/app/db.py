"""Couche SQLite thread-safe pour l'inventaire, les firmwares, déploiements et journaux."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class FleetDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._alert_expiries: dict[str, float] = {}
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA foreign_keys=ON;")
                yield conn
                conn.commit()
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY,
                    version TEXT NOT NULL DEFAULT '0.0.0',
                    partition TEXT NOT NULL DEFAULT 'ota_0',
                    ota_state TEXT NOT NULL DEFAULT 'VALID',
                    status TEXT NOT NULL DEFAULT 'offline',
                    rssi_dbm INTEGER NOT NULL DEFAULT -100,
                    free_heap INTEGER NOT NULL DEFAULT 0,
                    temp_c REAL NOT NULL DEFAULT 0.0,
                    uptime_s INTEGER NOT NULL DEFAULT 0,
                    boot_count INTEGER NOT NULL DEFAULT 0,
                    rollback_count INTEGER NOT NULL DEFAULT 0,
                    secure_boot INTEGER NOT NULL DEFAULT 0,
                    flash_enc INTEGER NOT NULL DEFAULT 0,
                    is_canary INTEGER NOT NULL DEFAULT 0,
                    canary_overridden INTEGER NOT NULL DEFAULT 0,
                    led_state TEXT NOT NULL DEFAULT 'off',
                    last_seen TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS firmwares (
                    version TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    sha256 TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    uploaded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rollouts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT NOT NULL,
                    canary_percent INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    auto_promote INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS rollout_targets (
                    rollout_id INTEGER NOT NULL,
                    device_id TEXT NOT NULL,
                    wave TEXT NOT NULL,
                    status TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (rollout_id, device_id),
                    FOREIGN KEY (rollout_id) REFERENCES rollouts(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT NOT NULL,
                    rollout_id INTEGER NOT NULL DEFAULT 0,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    from_version TEXT NOT NULL DEFAULT '',
                    to_version TEXT NOT NULL DEFAULT '',
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(devices)").fetchall()}
            if "led_state" not in cols:
                conn.execute("ALTER TABLE devices ADD COLUMN led_state TEXT NOT NULL DEFAULT 'off'")

    def upsert_telemetry(self, data: dict[str, Any]) -> None:
        now = utc_now_iso()
        device_id = data["device_id"]
        new_boot = int(data.get("boot_count", 0))
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT is_canary, canary_overridden, boot_count, led_state, status FROM devices WHERE device_id = ?",
                (device_id,),
            ).fetchone()
            # Préserver le flag canary uniquement s'il a été modifié manuellement depuis l'UI
            if existing is not None and existing["canary_overridden"]:
                is_canary = existing["is_canary"]
            else:
                is_canary = int(bool(data.get("is_canary", False)))

            explicit_led = data.get("led_state")
            if explicit_led:
                led_state = str(explicit_led)
            elif (
                existing is None
                or existing["led_state"] in ("off", "booting", "rollback")
                or new_boot > existing["boot_count"]
            ):
                # Après démarrage/reset physique ou reprise de connexion saine, main.c passe en LED_HEALTHY
                led_state = "healthy"
            else:
                led_state = existing["led_state"]

            conn.execute(
                """
                INSERT INTO devices (
                    device_id, version, partition, ota_state, status,
                    rssi_dbm, free_heap, temp_c, uptime_s, boot_count,
                    rollback_count, secure_boot, flash_enc, is_canary, led_state, last_seen
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    version=excluded.version,
                    partition=excluded.partition,
                    ota_state=excluded.ota_state,
                    status=excluded.status,
                    rssi_dbm=excluded.rssi_dbm,
                    free_heap=excluded.free_heap,
                    temp_c=excluded.temp_c,
                    uptime_s=excluded.uptime_s,
                    boot_count=excluded.boot_count,
                    rollback_count=excluded.rollback_count,
                    secure_boot=excluded.secure_boot,
                    flash_enc=excluded.flash_enc,
                    is_canary=excluded.is_canary,
                    led_state=excluded.led_state,
                    last_seen=excluded.last_seen
                """,
                (
                    device_id,
                    str(data.get("version", "0.0.0")),
                    str(data.get("partition", "ota_0")),
                    str(data.get("ota_state", "VALID")),
                    str(data.get("status", "online")),
                    int(data.get("rssi_dbm", -100)),
                    int(data.get("free_heap", 0)),
                    float(data.get("temp_c", 0.0)),
                    int(data.get("uptime_s", 0)),
                    new_boot,
                    int(data.get("rollback_count", 0)),
                    int(bool(data.get("secure_boot", False))),
                    int(bool(data.get("flash_enc", False))),
                    is_canary,
                    led_state,
                    now,
                ),
            )

    def set_device_status(self, device_id: str, status: str) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            row = conn.execute("SELECT led_state FROM devices WHERE device_id = ?", (device_id,)).fetchone()
            if status == "offline":
                # Garder 'booting'/'rollback' pendant un reboot OTA; sinon alimentation coupée -> LEDs éteintes
                led_state = row["led_state"] if (row and row["led_state"] in ("booting", "rollback")) else "off"
            else:
                led_state = "healthy" if (row and row["led_state"] == "off") else (row["led_state"] if row else "booting")
            conn.execute(
                """
                INSERT INTO devices (device_id, status, led_state, last_seen)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    status=excluded.status,
                    led_state=excluded.led_state,
                    last_seen=excluded.last_seen
                """,
                (device_id, status, led_state, now),
            )

    def set_device_led_state(self, device_id: str, led_state: str) -> None:
        now = utc_now_iso()
        if led_state == "security_alert":
            self._alert_expiries[device_id] = time.monotonic() + 5.0
        else:
            self._alert_expiries.pop(device_id, None)
        with self._conn() as conn:
            conn.execute(
                "UPDATE devices SET led_state = ?, last_seen = ? WHERE device_id = ?",
                (led_state, now, device_id),
            )

    def set_device_canary(self, device_id: str, is_canary: bool) -> dict[str, Any] | None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE devices SET is_canary = ?, canary_overridden = 1 WHERE device_id = ?",
                (int(is_canary), device_id),
            )
            row = conn.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
            return self._normalize_device(dict(row), conn) if row else None

    def _normalize_device(self, row: dict[str, Any], conn: sqlite3.Connection | None = None) -> dict[str, Any]:
        did = row.get("device_id")
        if row.get("led_state") == "security_alert" and did in self._alert_expiries:
            if time.monotonic() >= self._alert_expiries[did]:
                self._alert_expiries.pop(did, None)
                row["led_state"] = "healthy"
                if conn is not None:
                    conn.execute("UPDATE devices SET led_state = 'healthy' WHERE device_id = ? AND led_state = 'security_alert'", (did,))
        if row.get("status") == "offline" and row.get("led_state") in ("booting", "rollback"):
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(row["last_seen"])).total_seconds()
                if age > 18.0:
                    row["led_state"] = "off"
            except Exception:
                pass
        return row

    def list_devices(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM devices ORDER BY is_canary DESC, device_id ASC").fetchall()
            return [self._normalize_device(dict(r), conn) for r in rows]

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM devices WHERE device_id = ?", (device_id,)).fetchone()
            return self._normalize_device(dict(row), conn) if row else None

    def save_firmware(self, version: str, filename: str, size: int, sha256: str, signature: str, notes: str = "") -> dict[str, Any]:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO firmwares (version, filename, size, sha256, signature, notes, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(version) DO UPDATE SET
                    filename=excluded.filename,
                    size=excluded.size,
                    sha256=excluded.sha256,
                    signature=excluded.signature,
                    notes=excluded.notes,
                    uploaded_at=excluded.uploaded_at
                """,
                (version, filename, size, sha256, signature, notes, now),
            )
            row = conn.execute("SELECT * FROM firmwares WHERE version = ?", (version,)).fetchone()
            return dict(row)

    def list_firmwares(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM firmwares ORDER BY uploaded_at DESC").fetchall()
            return [dict(r) for r in rows]

    def get_firmware(self, version: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM firmwares WHERE version = ?", (version,)).fetchone()
            return dict(row) if row else None

    def insert_event(
        self,
        device_id: str,
        event_type: str,
        severity: str,
        from_version: str = "",
        to_version: str = "",
        detail: str = "",
        rollout_id: int = 0,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO events (device_id, rollout_id, event_type, severity, from_version, to_version, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (device_id, rollout_id, event_type, severity, from_version, to_version, detail, now),
            )
            row = conn.execute("SELECT * FROM events WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def list_events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    def create_rollout_record(
        self, version: str, canary_percent: int, auto_promote: bool, canary_ids: list[str], prod_ids: list[str]
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO rollouts (version, canary_percent, state, auto_promote, created_at, updated_at)
                VALUES (?, ?, 'canary_in_progress', ?, ?, ?)
                """,
                (version, canary_percent, int(auto_promote), now, now),
            )
            rid = cur.lastrowid
            for did in canary_ids:
                conn.execute(
                    "INSERT INTO rollout_targets (rollout_id, device_id, wave, status, updated_at) VALUES (?, ?, 'canary', 'dispatched', ?)",
                    (rid, did, now),
                )
            for did in prod_ids:
                conn.execute(
                    "INSERT INTO rollout_targets (rollout_id, device_id, wave, status, updated_at) VALUES (?, ?, 'production', 'pending', ?)",
                    (rid, did, now),
                )
        return self.get_rollout(rid)  # type: ignore[return-value]

    def get_rollout(self, rollout_id: int) -> dict[str, Any] | None:
        with self._conn() as conn:
            r = conn.execute("SELECT * FROM rollouts WHERE id = ?", (rollout_id,)).fetchone()
            if not r:
                return None
            targets = conn.execute(
                "SELECT * FROM rollout_targets WHERE rollout_id = ? ORDER BY wave ASC, device_id ASC",
                (rollout_id,),
            ).fetchall()
            data = dict(r)
            data["targets"] = [dict(t) for t in targets]
            return data

    def list_rollouts(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT id FROM rollouts ORDER BY id DESC LIMIT 20").fetchall()
        return [r for row in rows if (r := self.get_rollout(row["id"])) is not None]

    def find_active_rollout_for_device(self, device_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT r.id FROM rollouts r
                JOIN rollout_targets t ON t.rollout_id = r.id
                WHERE t.device_id = ?
                  AND r.state IN ('canary_in_progress', 'canary_passed', 'rolling_out_all')
                ORDER BY r.id DESC LIMIT 1
                """,
                (device_id,),
            ).fetchone()
        return self.get_rollout(row["id"]) if row else None

    def update_target_status(self, rollout_id: int, device_id: str, status: str) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE rollout_targets SET status = ?, updated_at = ? WHERE rollout_id = ? AND device_id = ?",
                (status, now, rollout_id, device_id),
            )

    def update_rollout_state(self, rollout_id: int, state: str) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE rollouts SET state = ?, updated_at = ? WHERE id = ?",
                (state, now, rollout_id),
            )

    def mark_wave_dispatched(self, rollout_id: int, wave: str) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE rollout_targets SET status = 'dispatched', updated_at = ? WHERE rollout_id = ? AND wave = ?",
                (now, rollout_id, wave),
            )

    def abort_pending_targets(self, rollout_id: int) -> None:
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE rollout_targets SET status = 'aborted', updated_at = ? WHERE rollout_id = ? AND status IN ('pending', 'dispatched')",
                (now, rollout_id),
            )
