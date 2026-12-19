---
name: html-report
description: Собирает автономный HTML-отчёт из CSV в data/processed по шаблону template.html. Использовать, когда нужно собрать или пересобрать reports/report.html без ручной правки HTML.
---

# Skill html-report

Единый способ сборки отчёта по теме проекта: `reports/report.html`.

## Когда использовать

- Нужно собрать или пересобрать отчёт из `data/processed/*.csv`.
- Нельзя править HTML руками: изменения цифр, формулировок и вёрстки — только
  через скрипты и этот шаблон.

## Как использовать

1. Убедиться, что есть `data/processed/summary.csv`, `shares.csv`, `momentum.csv`.
   Если их нет — сначала `.venv/bin/python scripts/analyze.py` (нужен снимок в
   `data/raw/`, его создаёт `.venv/bin/python scripts/fetch.py`).
2. Из корня репозитория выполнить одну команду:
   ```bash
   .venv/bin/python scripts/build.py
   ```
   или только отчёт: `.venv/bin/python scripts/build_report.py`.
3. `scripts/build_report.py` читает CSV, сверяет их с
   `data/raw/pypistats_recent_YYYY-MM-DD.json`, рендерит `template.html`
   (Jinja2, автоэкранирование) и пишет `reports/report.html`.

## Правила

- Все числа — только из `data/processed/*.csv`; в шаблоне нет захардкоженных
  значений, текст выводов генерируется из данных.
- Отчёт автономный: инлайн-CSS, без внешних CDN, шрифтов и скриптов.
- После правки шаблона пересобрать отчёт и сверить цифры с CSV.

## Файлы

- `template.html` — Jinja2-шаблон отчёта, его использует `scripts/build_report.py`.
