#!/usr/bin/env python3
"""Загрузка сырых данных pypistats.org (/recent) в data/raw/.

Сохраняет один JSON-снимок на дату выгрузки:
    data/raw/pypistats_recent_YYYY-MM-DD.json

Запуск:
    .venv/bin/python scripts/fetch.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

PACKAGES = ("pandas", "polars", "duckdb")
API_URL = "https://pypistats.org/api/packages/{package}/recent"
TIMEOUT_SEC = 30
ATTEMPTS = 3
RETRY_PAUSE_SEC = 2.0
USER_AGENT = "grade-analytica-project/1.0 (educational research; pypistats /recent)"

REQUIRED_FIELDS = ("last_day", "last_week", "last_month")


def fetch_package(package: str) -> dict:
    """Запрашивает /recent для пакета с повторами. Возвращает запись для raw-файла."""
    url = API_URL.format(package=package)
    last_error: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        started = time.monotonic()
        try:
            response = requests.get(
                url, timeout=TIMEOUT_SEC, headers={"User-Agent": USER_AGENT}
            )
            elapsed = time.monotonic() - started
            response.raise_for_status()
            payload = response.json()

            data = payload.get("data")
            if payload.get("package") != package or not isinstance(data, dict):
                raise ValueError(f"неожиданная схема ответа: ключи {sorted(payload)}")
            missing = [f for f in REQUIRED_FIELDS if not isinstance(data.get(f), int)]
            if missing:
                raise ValueError(f"нет целых полей: {missing}")

            print(f"[ok] {package}: HTTP {response.status_code} за {elapsed:.2f} с")
            return {
                "url": url,
                "http_status": response.status_code,
                "elapsed_sec": round(elapsed, 2),
                "fetched_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "payload": payload,
            }
        except Exception as exc:  # noqa: BLE001 - повторяем любую сетевую/схемную ошибку
            last_error = exc
            print(f"[retry {attempt}/{ATTEMPTS}] {package}: {exc}", file=sys.stderr)
            if attempt < ATTEMPTS:
                time.sleep(RETRY_PAUSE_SEC * attempt)

    raise RuntimeError(f"не удалось получить {url}: {last_error}")


def main() -> int:
    fetched_at = datetime.now(timezone.utc)
    fetched_date = fetched_at.date().isoformat()

    packages: dict[str, dict] = {}
    for package in PACKAGES:
        packages[package] = fetch_package(package)

    document = {
        "source": API_URL,
        "description": (
            "Сырые ответы pypistats.org /recent: скачивания пакетов за последний "
            "день, неделю и месяц. История по дням (/overall) недоступна."
        ),
        "fetched_at_utc": fetched_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fetched_date": fetched_date,
        "packages": packages,
    }

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / f"pypistats_recent_{fetched_date}.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(tmp, target)

    print(f"[saved] {target.relative_to(ROOT)}")
    for package in PACKAGES:
        data = packages[package]["payload"]["data"]
        print(
            f"  {package:<7} day={data['last_day']:>12,} "
            f"week={data['last_week']:>14,} month={data['last_month']:>15,}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
