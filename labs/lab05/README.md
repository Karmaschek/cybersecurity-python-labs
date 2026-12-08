# Лабораторна робота №5 — парсинг HTML та аналіз даних

**Варіант 9.** Погода: добове спостереження станції.
`x` — кількість опадів, мм; `y` — швидкість вітру, м/с; відбір: `y >= 15` м/с.

## Встановлення

```powershell
pip install beautifulsoup4 "numpy>=2,<3" "pandas>=2.2.2,<4" "scipy>=1.13,<2"
```

Перевірено з Python 3.13.5, beautifulsoup4 4.15.0, numpy 2.5.5, pandas 3.1.2,
scipy 1.18.1, pytest 9.2.0, ruff 0.17.6.

## Запуск (з кореня репозиторію)

```powershell
python -m labs.lab05.main --input-dir labs/lab05/data/variant_09 --output-dir labs/lab05/results/run_01
```

Каталог результатів має бути новим або порожнім: наявні результати програма не перезаписує.

## Модулі

| Файл | Що робить |
|---|---|
| `parsing.py` | `parse_page(html, source_file)`: HTML → список записів (селектор `main#measurements article.measurement`) |
| `analysis.py` | очищення за правилами 3.3, групове зведення, середнє та std у NumPy, кореляція Пірсона |
| `main.py` | аргументи, читання UTF-8, обробка помилок, запис результатів |

## Вихідні файли

| Файл | Вміст |
|---|---|
| `clean.csv` | придатні рядки без дублікатів; пропущений `y` записано порожньою коміркою |
| `rejected.csv` | непридатні рядки з первинними полями та колонкою `reason` |
| `group_summary.csv` | `rows`, `known_y`, `missing_y`, `mean_y`, `median_y`, `above_count` для кожної групи |
| `summary.json` | варіант, поріг, показники якості, результати NumPy та кореляції |

## Перевірки

```powershell
python -m pytest labs/lab05/tests -q
ruff check labs/lab05
ruff format --check labs/lab05
```
