#!/usr/bin/env python3
"""Сборка reports/report.html из data/processed/*.csv по шаблону skill html-report.

Все числа отчёта берутся из CSV (и сверяются с data/raw/); руками HTML не правится.

Запуск:
    .venv/bin/python scripts/build_report.py
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
SKILL_DIR = ROOT / ".opencode" / "skills" / "html-report"
TEMPLATE_NAME = "template.html"
OUTPUT_NAME = "report.html"

PACKAGES = ("pandas", "polars", "duckdb")
COLORS = {"pandas": "#2563eb", "polars": "#0d9488", "duckdb": "#d97706"}
WINDOWS = (
    ("day", "День", "last_day"),
    ("week", "Неделя", "last_week"),
    ("month", "Месяц", "last_month"),
)
METRICS = (
    ("momentum_day_vs_week", "день / неделя"),
    ("momentum_day_vs_month", "день / месяц"),
    ("momentum_week_vs_month", "неделя / месяц"),
)


# --------------------------------------------------------------------------- #
# Форматирование
# --------------------------------------------------------------------------- #
def fmt_int(value: float | int) -> str:
    return f"{int(round(float(value))):,}".replace(",", "\u202f")


def fmt_pace(value: float) -> str:
    v = float(value)
    if v.is_integer():
        return fmt_int(v)
    return f"{v:,.1f}".replace(",", "\u202f").replace(".", ",")


def ru(value: float, digits: int) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",")


def fmt_pct(value: float) -> str:
    return f"{ru(value, 2)}%"


def fmt_signed_pp(value: float, digits: int = 2) -> str:
    text = f"{float(value):+.{digits}f}".replace(".", ",")
    if text.startswith("-"):
        text = "\u2212" + text[1:]
    return text + " п.п."


def fmt_date_ru(iso_date: str) -> str:
    return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d.%m.%Y")


# --------------------------------------------------------------------------- #
# Загрузка и проверки
# --------------------------------------------------------------------------- #
def latest_raw_file() -> Path:
    files = sorted(RAW_DIR.glob("pypistats_recent_*.json"))
    if not files:
        raise SystemExit("Нет сырых данных в data/raw/. Сначала запустите scripts/fetch.py")
    return files[-1]


def load_processed() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frames = {}
    for name in ("summary", "shares", "momentum"):
        path = PROCESSED_DIR / f"{name}.csv"
        if not path.exists():
            raise SystemExit(f"Нет {path.relative_to(ROOT)}. Сначала запустите scripts/analyze.py")
        df = pd.read_csv(path)
        if set(df["package"]) != set(PACKAGES):
            raise SystemExit(f"{path.name}: неожиданный набор пакетов {list(df['package'])}")
        frames[name] = df.set_index("package").loc[list(PACKAGES)].reset_index()
    return frames["summary"], frames["shares"], frames["momentum"]


def check_against_raw(summary: pd.DataFrame, raw_doc: dict) -> None:
    """CSV должны совпадать с сырым снимком — иначе отчёт не собираем."""
    for _, row in summary.iterrows():
        package = row["package"]
        raw = raw_doc["packages"][package]["payload"]["data"]
        for field in ("last_day", "last_week", "last_month"):
            if int(row[field]) != int(raw[field]):
                raise SystemExit(
                    f"Расхождение {package}.{field}: CSV={row[field]} != raw={raw[field]}"
                )


# --------------------------------------------------------------------------- #
# Таблицы и графики
# --------------------------------------------------------------------------- #
def build_summary_rows(summary: pd.DataFrame) -> list[dict]:
    rows = []
    for _, r in summary.iterrows():
        rows.append(
            {
                "package": r["package"],
                "color": COLORS[r["package"]],
                "last_day": fmt_int(r["last_day"]),
                "last_week": fmt_int(r["last_week"]),
                "last_month": fmt_int(r["last_month"]),
                "pace_day": fmt_pace(r["pace_day"]),
                "pace_week": fmt_pace(r["pace_week"]),
                "pace_month": fmt_pace(r["pace_month"]),
                "ranks": f'{int(r["rank_day"])} / {int(r["rank_week"])} / {int(r["rank_month"])}',
            }
        )
    return rows


def build_shares_rows(shares: pd.DataFrame) -> list[dict]:
    rows = []
    for _, r in shares.iterrows():
        rows.append(
            {
                "package": r["package"],
                "color": COLORS[r["package"]],
                "share_day_pct": fmt_pct(r["share_day_pct"]),
                "share_week_pct": fmt_pct(r["share_week_pct"]),
                "share_month_pct": fmt_pct(r["share_month_pct"]),
                "delta": fmt_signed_pp(r["delta_share_day_month_pp"]),
            }
        )
    return rows


def build_momentum_rows(momentum: pd.DataFrame, shares: pd.DataFrame) -> list[dict]:
    deltas = shares.set_index("package")["delta_share_day_month_pp"]
    rows = []
    for _, r in momentum.iterrows():
        rows.append(
            {
                "package": r["package"],
                "color": COLORS[r["package"]],
                "day_week": ru(r["momentum_day_vs_week"], 3),
                "day_month": ru(r["momentum_day_vs_month"], 3),
                "week_month": ru(r["momentum_week_vs_month"], 3),
                "ranks": (
                    f'{int(r["rank_mom_day_vs_week"])} / '
                    f'{int(r["rank_mom_day_vs_month"])} / '
                    f'{int(r["rank_mom_week_vs_month"])}'
                ),
                "delta": fmt_signed_pp(deltas[r["package"]]),
            }
        )
    return rows


def build_download_charts(summary: pd.DataFrame) -> tuple[list[dict], str]:
    values = [float(v) for _, _, field in WINDOWS for v in summary[field]]
    floor_log = math.floor(math.log10(min(values)))
    max_log = math.log10(max(values))
    groups = []
    for _, label, field in WINDOWS:
        total = summary[field].sum()
        ordered = summary.sort_values(field, ascending=False)
        bars = []
        for _, r in ordered.iterrows():
            value = float(r[field])
            width = (math.log10(value) - floor_log) / (max_log - floor_log) * 100
            bars.append(
                {
                    "package": r["package"],
                    "color": COLORS[r["package"]],
                    "value": fmt_int(value),
                    "width": round(max(width, 2.0), 1),
                }
            )
        groups.append({"label": label, "total": fmt_int(total), "bars": bars})
    note = (
        f"Шкала логарифмическая: ширина столбца пропорциональна log10(числа скачиваний); "
        f"нижняя граница шкалы — 10^{floor_log}, верхняя — {fmt_int(max(values))}. Точные значения подписаны."
    )
    return groups, note


def build_share_charts(shares: pd.DataFrame) -> list[dict]:
    groups = []
    for window, label, _ in WINDOWS:
        column = f"share_{window}_pct"
        ordered = shares.sort_values(column, ascending=False)
        segments = []
        for _, r in ordered.iterrows():
            pct = float(r[column])
            segments.append(
                {
                    "package": r["package"],
                    "color": COLORS[r["package"]],
                    "pct": round(pct, 2),
                    "width": round(pct, 2),
                    "label": fmt_pct(pct),
                }
            )
        groups.append({"label": label, "segments": segments})
    return groups


def build_momentum_chart(momentum: pd.DataFrame) -> tuple[list[dict], str]:
    all_values = [float(momentum[col].iloc[i]) for col, _ in METRICS for i in range(len(momentum))]
    max_excess = max(v - 1.0 for v in all_values)
    groups = []
    below_one = []
    for _, r in momentum.iterrows():
        bars = []
        for column, label in METRICS:
            value = float(r[column])
            excess = max(value - 1.0, 0.0)
            width = 0.0 if max_excess <= 0 else max(excess / max_excess * 100, 1.5 if excess > 0 else 0.0)
            if value > 1.0:
                excess_text = f"+{ru(excess * 100, 1)}%"
            else:
                excess_text = fmt_signed_pp((value - 1.0) * 100, 1)
                below_one.append(f"{r['package']} ({label}) — {ru(value, 3)}")
            bars.append(
                {
                    "label": label,
                    "value": ru(value, 3),
                    "excess": excess_text,
                    "width": round(width, 1),
                }
            )
        groups.append(
            {"package": r["package"], "color": COLORS[r["package"]], "bars": bars}
        )
    if below_one:
        tail = (
            "значения не выше 1,000 (столбец не строится): "
            + "; ".join(below_one)
            + "."
        )
    else:
        tail = "все значения больше 1,000."
    note = (
        "Длина столбца пропорциональна превышению над 1,000: (значение − 1) × 100%. "
        f"В скобках — это превышение; {tail}"
    )
    return groups, note


# --------------------------------------------------------------------------- #
# Ответы и выводы (текст генерируется из CSV)
# --------------------------------------------------------------------------- #
def build_answers(
    summary: pd.DataFrame, shares: pd.DataFrame, momentum: pd.DataFrame
) -> tuple[list[dict], list[str]]:
    s = summary.set_index("package")
    sh = shares.set_index("package")
    m = momentum.set_index("package")
    pkgs = list(PACKAGES)

    # --- Вопрос 1: лидеры по окнам -----------------------------------------
    leaders = {w: s[f"last_{w}"].idxmax() for w in ("day", "week", "month")}
    if len(set(leaders.values())) == 1:
        q1_lead = (
            f"Во всех трёх окнах лидирует {leaders['day']}: он скачивается чаще "
            f"остальных и за день, и за неделю, и за месяц."
        )
    else:
        q1_lead = (
            f"Лидеры по окнам различаются: день — {leaders['day']}, "
            f"неделя — {leaders['week']}, месяц — {leaders['month']}."
        )
    q1_parts = []
    for window, label, _ in WINDOWS:
        ranked = s[f"last_{window}"].sort_values(ascending=False)
        q1_parts.append(
            f"{label}: "
            + ", ".join(f"{p} — {fmt_int(s.loc[p, f'last_{window}'])}" for p in ranked.index)
            + "."
        )
    q1 = {"num": 1, "question": QUESTIONS[0], "lead": q1_lead, "detail": " ".join(q1_parts)}

    # --- Вопрос 2: доли ------------------------------------------------------
    top_share_pkg = sh["share_day_pct"].idxmax()
    top_share_values = [
        float(sh.loc[top_share_pkg, f"share_{w}_pct"]) for w in ("day", "week", "month")
    ]
    q2_lead = (
        f"Основной объём скачиваний тройки в каждом окне даёт {top_share_pkg}: "
        f"от {ru(min(top_share_values), 2)}% до {ru(max(top_share_values), 2)}% в зависимости от окна."
    )
    q2_parts = []
    for window, label, _ in WINDOWS:
        ranked = sh[f"share_{window}_pct"].sort_values(ascending=False)
        q2_parts.append(
            f"{label}: "
            + ", ".join(f"{p} — {fmt_pct(sh.loc[p, f'share_{window}_pct'])}" for p in ranked.index)
            + "."
        )
    q2 = {"num": 2, "question": QUESTIONS[1], "lead": q2_lead, "detail": " ".join(q2_parts)}

    # --- Вопрос 3: импульс последнего дня ----------------------------------
    leader_dw = m["momentum_day_vs_week"].idxmax()
    leader_dm = m["momentum_day_vs_month"].idxmax()
    if leader_dw == leader_dm:
        q3_lead = (
            f"Самый высокий импульс последнего дня — у {leader_dw}: скачивания за день "
            f"в {ru(m.loc[leader_dw, 'momentum_day_vs_week'], 3)} раза выше среднего дневного "
            f"темпа недели и в {ru(m.loc[leader_dw, 'momentum_day_vs_month'], 3)} раза выше месячного."
        )
    else:
        q3_lead = (
            f"Метрики указывают на разных лидеров: день к неделе — {leader_dw} "
            f"({ru(m.loc[leader_dw, 'momentum_day_vs_week'], 3)}), день к месяцу — {leader_dm} "
            f"({ru(m.loc[leader_dm, 'momentum_day_vs_month'], 3)}); по правилу плана приводим обе."
        )
    ordered_dw = m["momentum_day_vs_week"].sort_values(ascending=False).index
    q3_detail = (
        "Значение больше 1,000 означает, что последний день идёт быстрее среднего дневного темпа окна. "
        + "; ".join(
            f"{p}: день/неделя — {ru(m.loc[p, 'momentum_day_vs_week'], 3)}, "
            f"день/месяц — {ru(m.loc[p, 'momentum_day_vs_month'], 3)}"
            for p in ordered_dw
        )
        + "."
    )
    q3 = {"num": 3, "question": QUESTIONS[2], "lead": q3_lead, "detail": q3_detail}

    # --- Вопрос 4: неделя к месяцу -----------------------------------------
    ranked_wm = m["momentum_week_vs_month"].sort_values(ascending=False)
    leader_wm = ranked_wm.index[0]
    val_wm = float(ranked_wm.iloc[0])
    q4_lead = (
        f"Быстрее всех растёт {leader_wm}: средний дневной темп недели составляет "
        f"{ru(val_wm, 3)} от месячного, то есть на {ru((val_wm - 1) * 100, 1)}% выше."
    )
    q4_detail = "Неделя к месяцу: " + ", ".join(
        f"{p} — {ru(ranked_wm.loc[p], 3)}" for p in ranked_wm.index
    ) + "."
    q4 = {"num": 4, "question": QUESTIONS[3], "lead": q4_lead, "detail": q4_detail}

    # --- Вопрос 5: изменение доли день к месяцу ----------------------------
    total_day = float(s["last_day"].sum())
    total_month = float(s["last_month"].sum())
    exact_delta = {
        p: (float(s.loc[p, "last_day"]) / total_day - float(s.loc[p, "last_month"]) / total_month) * 100
        for p in pkgs
    }
    order_delta = sorted(pkgs, key=lambda p: exact_delta[p], reverse=True)
    top_delta = order_delta[0]
    q5_lead = (
        f"Сильнее всех доля выросла у {top_delta}: {fmt_signed_pp(exact_delta[top_delta])} "
        f"относительно месяца."
    )
    q5_detail = "Δ доли (день − месяц): " + "; ".join(
        f"{p} {fmt_signed_pp(exact_delta[p])} (точно {fmt_signed_pp(exact_delta[p], 4)})"
        for p in order_delta
    ) + "."
    rounded = {p: round(exact_delta[p], 2) for p in pkgs}
    tied = sorted(
        [p for p in pkgs if list(rounded.values()).count(rounded[p]) > 1],
        key=lambda p: exact_delta[p],
        reverse=True,
    )
    if tied:
        q5_detail += (
            " При округлении до 0,01 п.п. значения "
            + " и ".join(tied)
            + " совпадают; точные значения различаются в пределах округления, "
            "поэтому места между ними не присваиваются."
        )
    q5 = {"num": 5, "question": QUESTIONS[4], "lead": q5_lead, "detail": q5_detail}

    answers = [q1, q2, q3, q4, q5]

    # --- Ключевые выводы ----------------------------------------------------
    conclusions = [
        q1_lead,
        q3_lead,
        q4_lead,
        q5_lead
        + " Остальные: "
        + "; ".join(f"{p}: {fmt_signed_pp(exact_delta[p])}" for p in order_delta[1:]),
        (
            f"Итог: {leaders['day']} сохраняет абсолютное лидерство во всех окнах "
            f"(доля {fmt_pct(sh.loc[leaders['day'], 'share_day_pct'])} за день), "
            f"а {leader_dw} показывает самый сильный импульс последнего дня."
        ),
    ]
    return answers, conclusions


QUESTIONS = [
    "Какая из библиотек pandas, polars, duckdb лидирует по числу скачиваний в каждом из трёх окон — за день, за неделю и за месяц?",
    "Какую долю (%) от суммарных скачиваний тройки занимает каждая библиотека в каждом окне?",
    "У какой библиотеки самый высокий импульс последнего дня относительно среднего дневного темпа недели и месяца?",
    "Какая библиотека быстрее растёт по среднему дневному темпу при переходе от месячного окна к недельному?",
    "Как изменилась доля каждой библиотеки в самом свежем окне (день) относительно месяца?",
]

LIMITATIONS = [
    "История по дням (эндпоинт /overall) на 19.12.2026 недоступна — запрос завершается таймаутом более 300 с. Поэтому нет анализа многолетних трендов и сезонности: только три окна recent.",
    "Скачивания ≠ пользователи: учитываются CI, зеркала, автоматические загрузки и повторные установки.",
    "Окна перекрываются (день входит в неделю, неделя — в месяц), поэтому сравнение импульсов — индикатор свежести спроса, а не независимые измерения роста.",
    "last_day — один календарный день: день недели или праздник может смещать импульс дня и изменение доли сразу у всех пакетов.",
    "last_week / 7 и last_month / 30 — средний дневной темп при фиксированной длине окна 7 и 30 дней, как её отдаёт API.",
    "Эндпоинт recent не даёт разбивки по зеркалам, версиям и платформам; фильтр mirrors доступен только у недоступного /overall.",
    "Срез мгновенный: при повторной выгрузке цифры изменятся; отчёт всегда фиксирует дату и время выгрузки.",
]

METHOD_ROWS = [
    ("Скачивания за окно", "last_day, last_week, last_month — как отдаёт API", "data/raw/pypistats_recent_YYYY-MM-DD.json"),
    ("Средний дневной темп", "pace_day = last_day; pace_week = last_week / 7; pace_month = last_month / 30", "data/processed/summary.csv"),
    ("Доля в тройке", "share_окно = скачивания пакета в окне / сумма трёх пакетов в окне × 100%", "data/processed/shares.csv"),
    ("Импульс", "день/неделя = pace_day / pace_week; день/месяц = pace_day / pace_month; неделя/месяц = pace_week / pace_month", "data/processed/momentum.csv"),
    ("Изменение доли", "Δshare = share_day − share_month, процентные пункты", "data/processed/shares.csv"),
    ("Ранги", "1 — максимум; по каждому окну отдельно и по каждой метрике импульса отдельно", "summary.csv, momentum.csv"),
]


# --------------------------------------------------------------------------- #
# Сборка
# --------------------------------------------------------------------------- #
def main() -> int:
    raw_file = latest_raw_file()
    raw_doc = json.loads(raw_file.read_text(encoding="utf-8"))
    summary, shares, momentum = load_processed()
    check_against_raw(summary, raw_doc)

    answers, conclusions = build_answers(summary, shares, momentum)
    download_charts, download_scale_note = build_download_charts(summary)
    share_charts = build_share_charts(shares)
    momentum_chart, momentum_scale_note = build_momentum_chart(momentum)

    fetched_at = datetime.strptime(raw_doc["fetched_at_utc"], "%Y-%m-%dT%H:%M:%SZ")

    context = {
        "title": "Python-библиотеки для аналитики: pandas, polars и duckdb",
        "subtitle": (
            "Сравнение скачиваний с PyPI по данным pypistats.org: "
            "последний день, неделя и месяц"
        ),
        "snapshot_date": fmt_date_ru(raw_doc["fetched_date"]),
        "fetched_time": fetched_at.strftime("%H:%M"),
        "fetched_at_utc": raw_doc["fetched_at_utc"],
        "raw_file": str(raw_file.relative_to(ROOT)),
        "source_url": "https://pypistats.org/api/packages/{package}/recent",
        "packages": list(PACKAGES),
        "conclusions": conclusions,
        "answers": answers,
        "summary_rows": build_summary_rows(summary),
        "shares_rows": build_shares_rows(shares),
        "momentum_rows": build_momentum_rows(momentum, shares),
        "chart_downloads": download_charts,
        "download_scale_note": download_scale_note,
        "chart_shares": share_charts,
        "chart_momentum": momentum_chart,
        "momentum_scale_note": momentum_scale_note,
        "limitations": LIMITATIONS,
        "method_rows": METHOD_ROWS,
        "generated_date": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }

    env = Environment(
        loader=FileSystemLoader(str(SKILL_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    html = env.get_template(TEMPLATE_NAME).render(**context)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    target = REPORTS_DIR / OUTPUT_NAME
    target.write_text(html, encoding="utf-8")
    print(f"[saved] {target.relative_to(ROOT)} ({len(html):,} символов)")
    print(f"Сырые данные: {raw_file.relative_to(ROOT)}")
    print(f"Срез: {context['snapshot_date']} {context['fetched_time']} UTC")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
