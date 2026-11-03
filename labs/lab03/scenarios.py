"""Відтворювані перевірки завдання 3 (потрібен httpx для TestClient).

Запуск із кореня репозиторію: python -m labs.lab03.scenarios
Використовується тимчасова база, робочий файл lab3.sqlite3 не змінюється.
"""

import json
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from . import database, seed
from .main import app

BULK_URL = "/records/bulk"


def _show(client: TestClient, number: int, method: str, url: str, **kwargs) -> dict:
    """Виконати запит і надрукувати метод, адресу, код і відповідь."""
    response = client.request(method, url, **kwargs)
    body = response.text if response.text else "(порожнє тіло)"
    print(f"  {method} {url} -> {response.status_code}")
    print(f"  відповідь: {body[:300]}")
    return {"status": response.status_code, "json": _safe_json(response)}


def _safe_json(response) -> object:
    """Повернути JSON відповіді або None."""
    try:
        return response.json()
    except json.JSONDecodeError:
        return None


def _count(client: TestClient) -> int:
    """Порахувати всі записи, пройшовши всі сторінки."""
    total, offset = 0, 0
    while True:
        page = client.get("/records", params={"limit": 100, "offset": offset}).json()
        total += len(page)
        if len(page) < 100:
            return total
        offset += 100


def _has_code(client: TestClient, code: str) -> bool:
    """Перевірити наявність запису з указаним code."""
    return any(r["code"] == code for r in client.get("/records?limit=100").json())


def _payload(code: str, **changes) -> dict:
    """Зібрати коректне тіло запиту та застосувати зміни."""
    body = {
        "code": code,
        "title": "Навчальне вимірювання",
        "category_id": 1,
        "value": 7.5,
        "status": "new",
    }
    body.update(changes)
    return body


def run() -> None:
    """Виконати всі сценарії."""
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        database.DATABASE_PATH = Path(tmp) / "lab3_test.sqlite3"
        with TestClient(app) as client:
            print("[1] Початкове заповнення та повторний запуск seed")
            print("  перший запуск, додано:", seed.seed_database())
            print("  другий запуск, додано:", seed.seed_database())
            print("  категорій:", len(client.get("/categories").json()))
            print("  записів:", _count(client))

            print("[2] GET /ping, /student, /categories")
            for url in ("/ping", "/student", "/categories"):
                _show(client, 2, "GET", url)

            print("[3] CRUD одного запису")
            created = _show(client, 3, "POST", "/records", json=_payload("V09-TEST"))
            rid = created["json"]["id"]
            _show(client, 3, "GET", f"/records/{rid}")
            _show(
                client,
                3,
                "PUT",
                f"/records/{rid}",
                json=_payload("V09-TEST", value=22.0, status="done", category_id=2),
            )
            _show(client, 3, "DELETE", f"/records/{rid}")
            _show(client, 3, "GET", f"/records/{rid}")

            print("[4] Фільтри, limit і offset")
            _show(client, 4, "GET", "/records?category_id=1")
            _show(client, 4, "GET", "/records?category_id=1&status=done")
            _show(client, 4, "GET", "/records?min_value=15&status=new")
            _show(client, 4, "GET", "/records?limit=3&offset=0")
            _show(client, 4, "GET", "/records?limit=3&offset=3")

            print("[5] Некоректні дані -> 422, база не змінюється")
            before = _count(client)
            _show(client, 5, "POST", "/records", json=_payload("V09-N1", value=-1))
            _show(client, 5, "POST", "/records", json=_payload("V09-N2", title="   "))
            _show(client, 5, "POST", "/records", json=_payload("V09-N3", status="x"))
            _show(client, 5, "GET", "/records?limit=0")
            print(f"  записів до: {before}, після: {_count(client)}")

            print("[6] Неправильний тип value та nan/inf")
            _show(client, 6, "POST", "/records", json=_payload("V09-N4", value="abc"))
            _show(client, 6, "POST", "/records", json=_payload("V09-N5", value=True))
            raw = (
                '{"code":"V09-N6","title":"Навчальне","category_id":1,'
                '"value":NaN,"status":"new"}'
            )
            _show(
                client,
                6,
                "POST",
                "/records",
                content=raw.encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            _show(client, 6, "GET", "/records?min_value=-5")

            print("[7] Неіснуючі record_id та category_id")
            _show(client, 7, "GET", "/records/9999")
            _show(
                client, 7, "POST", "/records", json=_payload("V09-N7", category_id=99)
            )

            print("[8] Дублікати -> 409")
            _show(client, 8, "POST", "/records", json=_payload("V09-01"))
            _show(client, 8, "POST", "/categories", json={"name": "siem"})
            print("  записів:", _count(client))

            print("[9] Видалення категорій")
            _show(client, 9, "DELETE", "/categories/1")
            new_cat = _show(client, 9, "POST", "/categories", json={"name": "audit"})
            _show(client, 9, "DELETE", f"/categories/{new_cat['json']['id']}")

            print("[10] Коректний пакет із двох записів")
            before = _count(client)
            _show(
                client,
                10,
                "POST",
                BULK_URL,
                json=[_payload("V09-B1"), _payload("V09-B2", category_id=2)],
            )
            print(f"  записів до: {before}, після: {_count(client)}")

            print("[11] Пакет: другий запис має code із бази -> 409, відкат")
            before = _count(client)
            _show(
                client,
                11,
                "POST",
                BULK_URL,
                json=[_payload("V09-ROLLBACK"), _payload("V09-01", category_id=2)],
            )
            print(f"  записів до: {before}, після: {_count(client)}")
            print("  V09-ROLLBACK існує:", _has_code(client, "V09-ROLLBACK"))

            print("[12] Пакет: другий запис має неіснуючу категорію -> 404")
            before = _count(client)
            _show(
                client,
                12,
                "POST",
                BULK_URL,
                json=[_payload("V09-ROLLBACK2"), _payload("V09-X", category_id=77)],
            )
            print(f"  записів до: {before}, після: {_count(client)}")
            print("  V09-ROLLBACK2 існує:", _has_code(client, "V09-ROLLBACK2"))

            print("[12b] Пакет: дублікат code усередині пакета -> 409")
            before = _count(client)
            _show(
                client,
                12,
                "POST",
                BULK_URL,
                json=[_payload("V09-D"), _payload("V09-D")],
            )
            print(f"  записів до: {before}, після: {_count(client)}")

            print("[12c] Пакет: порожній масив і 101 елемент -> 422")
            _show(client, 12, "POST", BULK_URL, json=[])
            _show(
                client,
                12,
                "POST",
                BULK_URL,
                json=[_payload(f"V09-M{i:03d}") for i in range(101)],
            )

            print("[13] SQL-ін'єкція в q")
            before = _count(client)
            _show(client, 13, "GET", "/records", params={"q": "' OR 1=1 --"})
            print(f"  записів до: {before}, після: {_count(client)}")

            print("[14] Запис після перезапуску застосунку")
            _show(client, 14, "POST", "/records", json=_payload("V09-PERSIST"))
        with TestClient(app) as restarted:
            print("  --- застосунок перезапущено ---")
            print("  V09-PERSIST існує:", _has_code(restarted, "V09-PERSIST"))


if __name__ == "__main__":
    run()
