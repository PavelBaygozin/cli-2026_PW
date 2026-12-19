#!/usr/bin/env python3
"""Одна команда сборки: analyze.py + build_report.py (без сети).

Запуск:
    .venv/bin/python scripts/build.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def run(script_name: str) -> None:
    script = SCRIPTS / script_name
    print(f"\n=== {script.relative_to(SCRIPTS.parent)} ===", flush=True)
    result = subprocess.run([sys.executable, str(script)], check=False)
    if result.returncode != 0:
        raise SystemExit(f"Скрипт {script_name} завершился с кодом {result.returncode}")


def main() -> int:
    run("analyze.py")
    run("build_report.py")
    print("\nГотово: reports/report.html пересобран из data/processed/*.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
