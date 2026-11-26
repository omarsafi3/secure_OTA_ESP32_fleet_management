#!/usr/bin/env python3
"""Vérifie l'exécution et la réussite de tous les scénarios de sécurité & robustesse."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def main() -> int:
    proc = subprocess.run([sys.executable, str(ROOT / "simulation" / "attack_demo.py")], check=False)
    if proc.returncode != 0:
        return proc.returncode
    results = json.loads((ROOT / "tests" / "security" / "attack_results.json").read_text(encoding="utf-8"))
    assert results["all_passed"] is True
    assert len(results["scenarios"]) == 6
    assert all(s["passed"] for s in results["scenarios"])
    print(f"[SECURITY SUITE] {len(results['scenarios'])}/6 scénarios PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
