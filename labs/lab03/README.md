# Лабораторна робота №3 — FastAPI та SQLite (варіант 9)

**Предметна область:** облік тривалості перевірки повідомлень про події
безпеки. Категорії: `siem`, `helpdesk`, `monitoring` (джерело повідомлення).

| Поле     | Значення                                                      |
|----------|---------------------------------------------------------------|
| `value`  | тривалість опрацювання, **хвилини** (`minutes`), число `>= 0` |
| `status` | `new`, `in_progress`, `done`                                  |
| Поріг    | 15.0 хв (довідковий, автоматичної реакції немає)              |

## Встановлення

З кореня репозиторію, у віртуальному середовищі з Python 3.10+:

```bash
pip install -r requirements.txt
```

## Запуск

```bash
python -m labs.lab03.seed          # створює базу та заповнює її з data/seed.json
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```

* Swagger UI: http://127.0.0.1:8000/docs
* OpenAPI-схема: http://127.0.0.1:8000/openapi.json

Лише створити таблиці (без даних): `python -m labs.lab03.database`.
Повторний запуск `seed` не змінює вже заповнену базу.

## Перевірка стилю

```bash
ruff check .
ruff format --check .
```

## Автоматичні сценарії (завдання 3)

```bash
python -m labs.lab03.scenarios
```

Скрипт працює з тимчасовою базою й друкує запит, код і відповідь для кожного
сценарію.

## Приклади запитів (Bash)

```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/student"
curl -i "http://127.0.0.1:8000/records?category_id=1&status=new&limit=5&offset=0"
curl -i "http://127.0.0.1:8000/records?min_value=15&q=опрацювання"

curl -i -X POST "http://127.0.0.1:8000/records" \
  -H "Content-Type: application/json" \
  -d '{"code":"V09-TEST","title":"Навчальне вимірювання","category_id":1,"value":7.5,"status":"new"}'

# Скасування пакета: V09-01 уже є в базі -> 409, V09-ROLLBACK не зберігається
curl -i -X POST "http://127.0.0.1:8000/records/bulk" \
  -H "Content-Type: application/json" \
  -d '[{"code":"V09-ROLLBACK","title":"Перший елемент","category_id":1,"value":4.0,"status":"new"},{"code":"V09-01","title":"Дублікат коду","category_id":2,"value":5.0,"status":"new"}]'
```

## Структура модулів

* `database.py` — з’єднання (`PRAGMA foreign_keys = ON`) та виконання `schema.sql`;
* `repository.py` — усі параметризовані SQL-запити й транзакції;
* `schemas.py` — Pydantic-моделі запитів і відповідей;
* `routers/` — HTTP-маршрути та перетворення помилок у коди відповідей;
* `seed.py` + `data/seed.json` — початкові навчальні дані;
* `main.py` — застосунок, `lifespan`, обробники помилок, `/ping`, `/student`.
