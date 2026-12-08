# Лабораторна робота №2 — Консольні утиліти для задач кібербезпеки

**Варіант 9:** Аудитор безпеки HTTP-заголовків відповідей.

## Встановлення
```bash
.venv\Scripts\activate          # Windows
pip install -r requirements.txt # у requirements.txt має бути рядок: ruff
```

## Структура
```
labs/lab02/
├── main.py      # команди demo та analyze
├── task1.py     # User, Admin, Session, AuditLog, UserAccount
├── task2.py     # аудитор HTTP-заголовків
└── data/data_v09/http_headers.json   # вхідний файл (з lab2_data.zip)
```

## Запуск
```bash
.\.venv\Scripts\Activate.ps1
python -m labs.lab02.main demo
python -m labs.lab02.main analyze --headers-file labs/lab02/data/data_v09/headers.json --output-csv labs/lab02/data/headers_audit.csv
python -m labs.lab02.main analyze --headers-file labs/lab02/data/data_v09/headers.json --strict --log-level DEBUG
```

## Параметри `analyze`
| Параметр | Опис |
|---|---|
| `--headers-file` | (обов'язковий) JSON із заголовками відповідей |
| `--output-csv` | шлях до CSV-звіту (типово `labs/lab02/data/headers_audit.csv`) |
| `--strict` | перевіряє ще й значення заголовків; код виходу 2, якщо є не-PASS |
| `--log-level` | DEBUG / INFO / WARNING / ERROR / CRITICAL |

## Індекс безпеки (0–100)
HSTS 25 + CSP 30 + X-Frame-Options 20 + X-Content-Type-Options 15 + по 5 за відсутність витоку версії в `Server` та `X-Powered-By`.
Оцінки: A+ ≥95, A ≥85, B ≥75, C ≥60, D ≥40, інакше F. Статус: PASS ≥80, WARN ≥50, FAIL <50.

## Поведінка при помилках
Файл не знайдено / некоректний JSON / помилка запису → повідомлення `[ERROR]` і код виходу 1 (без traceback).
