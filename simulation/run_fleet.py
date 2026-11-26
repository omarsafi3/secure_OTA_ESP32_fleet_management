#!/usr/bin/env python3
"""Lance une flotte virtuelle séparée d'ESP32-S3 N8R2 connectés au serveur via MQTT TLS & HTTPS."""

from __future__ import annotations

import argparse
import shutil
import signal
import time
from pathlib import Path

from rich.console import Console
from rich.live import Live
from rich.table import Table

from virtual_esp32 import VirtualESP32S3

SIM_DIR = Path(__file__).resolve().parent


def build_table(nodes: list[VirtualESP32S3]) -> Table:
    table = Table(title="Flotte Virtuelle ESP32-S3 N8R2 (Simulation Séparée)")
    table.add_column("Device ID", style="cyan")
    table.add_column("Rôle")
    table.add_column("Version", style="green")
    table.add_column("Partition")
    table.add_column("État OTA")
    table.add_column("Boots / Rollbacks")
    table.add_column("Dernier événement")

    for n in nodes:
        m = n.read_meta()
        slot = m["active_slot"]
        table.add_row(
            n.device_id,
            "Canary 10%" if m["is_canary"] else "Production",
            f"v{m['versions'].get(slot)}",
            slot,
            m["ota_state"],
            f"{m['boot_count']} / {m['rollback_count']}",
            n.last_event[:60],
        )
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulateur de flotte ESP32-S3 N8R2")
    parser.add_argument("--count", type=int, default=3, help="Nombre de cartes ESP32-S3 simulées")
    parser.add_argument("--broker-host", default="127.0.0.1")
    parser.add_argument("--broker-port", type=int, default=8883)
    parser.add_argument("--initial-version", default="1.0.0")
    parser.add_argument("--clean", action="store_true", help="Réinitialiser les partitions simulées")
    parser.add_argument("--headless", action="store_true", help="Mode sans interface TUI (CI/automatisation)")
    args = parser.parse_args()

    state_dir = SIM_DIR / "state"
    if args.clean and state_dir.exists():
        shutil.rmtree(state_dir)

    nodes: list[VirtualESP32S3] = []
    for i in range(1, args.count + 1):
        nodes.append(
            VirtualESP32S3(
                device_id=f"esp32s3-{i:02d}",
                state_dir=state_dir,
                ca_cert_path=SIM_DIR / "certs" / "ca_cert.pem",
                pub_key_path=SIM_DIR / "certs" / "fw_sign_pub.pem",
                broker_host=args.broker_host,
                broker_port=args.broker_port,
                initial_version=args.initial_version,
                is_canary=(i == 1),
            )
        )

    running = True

    def handle_sig(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, handle_sig)
    signal.signal(signal.SIGTERM, handle_sig)

    for node in nodes:
        node.start()

    console = Console()
    try:
        if args.headless:
            console.print(f"[green]Flotte virtuelle démarrée ({len(nodes)} ESP32-S3)[/green]")
            while running:
                time.sleep(0.5)
        else:
            with Live(build_table(nodes), refresh_per_second=2, console=console) as live:
                while running:
                    time.sleep(0.5)
                    live.update(build_table(nodes))
    finally:
        for node in nodes:
            node.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
