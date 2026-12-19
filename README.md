# Python-библиотеки для аналитики: pandas, polars и duckdb

Учебный проект курса **CLI-агенты** (Grade Analytica). Сравнение популярности
трёх Python-библиотек для аналитики данных по открытым данным о скачиваниях с
PyPI через API [pypistats.org](https://pypistats.org).

## Тема и источник

- **Тема:** Python-библиотеки для аналитики — `pandas`, `polars`, `duckdb`.
- **Источник:** `https://pypistats.org/api/packages/{package}/recent`
  (JSON, открытый доступ, без ключей и регистрации).
- **Окна данных:** последний день (`last_day`), последняя неделя (`last_week`),
  последний месяц (`last_month`) на дату выгрузки.

> История по дням (`/overall`) на момент подготовки проекта недоступна: запрос
> завершается таймаутом. Поэтому анализ ограничен тремя агрегированными окнами;
> это зафиксировано в разделе «Ограничения» отчёта.

## Структура репозитория

```text
.
├── AGENTS.md                  # правила для агента: тема, источник, структура, запреты
├── PLAN.md                    # вопросы, метод, ожидаемые таблицы и графики
├── PLAN_REVIEW.md             # ревью плана субагентом plan-reviewer (APPROVED)
├── README.md                  # описание проекта и команда воспроизведения
├── opencode.json              # права и настройки OpenCode для проекта
├── requirements.txt           # зависимости Python
├── .opencode/
│   ├── agents/plan-reviewer.md
│   └── skills/html-report/    # skill и HTML-шаблон отчёта
├── scripts/
│   ├── fetch.py               # загрузка сырых данных pypistats в data/raw/
│   ├── analyze.py             # расчёты и таблицы в data/processed/
│   ├── build_report.py        # сборка reports/report.html по шаблону
│   └── build.py               # одна команда: analyze + build_report
├── data/
│   ├── raw/                   # сырые ответы API с датой выгрузки
│   └── processed/             # таблицы для отчёта
└── reports/
    ├── report.html            # отчёт по теме
    └── harness.html           # отчёт о харнессе проекта
```

## Как воспроизвести

Заполняется после появления скриптов (следующий коммит).
