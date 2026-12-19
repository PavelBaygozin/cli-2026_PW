#!/usr/bin/env python3
"""Расчёты по сырым данным pypistats: data/raw/ -> data/processed/*.csv.

Запуск:
    .venv/bin/python scripts/analyze.py

Формулы зафиксированы в PLAN.md (§5).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

PACKAGES = ("pandas", "polars", "duckdb")
WINDOWS = ("day", "week", "month")
WINDOW_FIELDS = {"day": "last_day", "week": "last_week", "month": "last_month"}
DAYS_IN_WINDOW = {"day": 1, "week": 7, "month": 30}


def latest_raw_file() -> Path:
    files = sorted(RAW_DIR.glob("pypistats_recent_*.json"))
    if not files:
        raise SystemExit("Нет сырых данных в data/raw/. Сначала запустите scripts/fetch.py")
    return files[-1]


def load_raw(path: Path) -> tuple[dict, pd.DataFrame]:
    document = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for package in PACKAGES:
        data = document["packages"][package]["payload"]["data"]
        rows.append(
            {
                "package": package,
                "last_day": int(data["last_day"]),
                "last_week": int(data["last_week"]),
                "last_month": int(data["last_month"]),
            }
        )
    return document, pd.DataFrame(rows)


def build_summary(downloads: pd.DataFrame) -> pd.DataFrame:
    summary = downloads[["package", "last_day", "last_week", "last_month"]].copy()
    for window in WINDOWS:
        field = WINDOW_FIELDS[window]
        pace = downloads[field] / DAYS_IN_WINDOW[window]
        summary[f"pace_{window}"] = pace.round(1)
        summary[f"rank_{window}"] = (
            downloads[field].rank(ascending=False, method="min").astype(int)
        )
    order = ["package"]
    for window in WINDOWS:
        order += [f"last_{window}"]
    order += ["pace_day", "pace_week", "pace_month"]
    order += ["rank_day", "rank_week", "rank_month"]
    return summary[order]


def build_shares(downloads: pd.DataFrame) -> pd.DataFrame:
    shares = downloads[["package"]].copy()
    exact: dict[str, pd.Series] = {}
    for window in WINDOWS:
        field = WINDOW_FIELDS[window]
        exact[window] = downloads[field] / downloads[field].sum() * 100
        shares[f"share_{window}_pct"] = exact[window].round(2)
    shares["delta_share_day_month_pp"] = (exact["day"] - exact["month"]).round(2)
    return shares


def build_momentum(downloads: pd.DataFrame) -> pd.DataFrame:
    paces = pd.DataFrame(
        {
            window: downloads[WINDOW_FIELDS[window]] / DAYS_IN_WINDOW[window]
            for window in WINDOWS
        }
    )
    momentum = downloads[["package"]].copy()
    ratios = {
        "momentum_day_vs_week": paces["day"] / paces["week"],
        "momentum_day_vs_month": paces["day"] / paces["month"],
        "momentum_week_vs_month": paces["week"] / paces["month"],
    }
    for column, values in ratios.items():
        momentum[column] = values.round(3)
        momentum[f"rank_mom_{column.removeprefix('momentum_')}"] = (
            values.rank(ascending=False, method="min").astype(int)
        )
    return momentum


def main() -> int:
    raw_file = latest_raw_file()
    document, downloads = load_raw(raw_file)

    summary = build_summary(downloads)
    shares = build_shares(downloads)
    momentum = build_momentum(downloads)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(PROCESSED_DIR / "summary.csv", index=False)
    shares.to_csv(PROCESSED_DIR / "shares.csv", index=False)
    momentum.to_csv(PROCESSED_DIR / "momentum.csv", index=False)

    print(f"Сырые данные: {raw_file.relative_to(ROOT)}")
    print(f"Дата выгрузки: {document['fetched_date']} ({document['fetched_at_utc']})")
    print()
    print("== summary.csv ==")
    print(summary.to_string(index=False))
    print()
    print("== shares.csv ==")
    print(shares.to_string(index=False))
    print()
    print("== momentum.csv ==")
    print(momentum.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
