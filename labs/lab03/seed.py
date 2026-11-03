"""Початкове заповнення бази з data/seed.json."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .database import get_connection, initialize_database
from .schemas import RecordCreate

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


class SeedCategory(BaseModel):
    """Категорія з явним id у початкових даних."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: int = Field(gt=0, strict=True)
    name: str = Field(min_length=2, max_length=40)


class SeedData(BaseModel):
    """Структура seed.json: три категорії та вісім записів."""

    model_config = ConfigDict(extra="forbid")

    categories: list[SeedCategory] = Field(min_length=3, max_length=3)
    records: list[RecordCreate] = Field(min_length=8, max_length=8)


def load_seed(path: Path = SEED_PATH) -> SeedData:
    """Прочитати й перевірити JSON із початковими даними."""
    raw: Any = json.loads(path.read_text(encoding="utf-8"))
    data = SeedData.model_validate(raw)
    category_ids = {category.id for category in data.categories}
    if len(category_ids) != len(data.categories):
        raise ValueError("Ідентифікатори категорій повторюються")
    codes = [record.code for record in data.records]
    if len(set(codes)) != len(codes):
        raise ValueError("Значення code у записах повторюються")
    for record in data.records:
        if record.category_id not in category_ids:
            raise ValueError(f"Запис {record.code} посилається на невідому категорію")
    return data


def seed_database() -> bool:
    """Заповнити порожню базу в одній транзакції.

    Повертає True, якщо дані додано, і False, якщо база вже не порожня.
    """
    data = load_seed()
    initialize_database()
    with closing(get_connection()) as connection:
        with connection:
            categories_count = connection.execute(
                "SELECT COUNT(*) FROM categories"
            ).fetchone()[0]
            records_count = connection.execute(
                "SELECT COUNT(*) FROM records"
            ).fetchone()[0]
            if categories_count or records_count:
                return False
            connection.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                [(category.id, category.name) for category in data.categories],
            )
            connection.executemany(
                "INSERT INTO records (code, title, category_id, value, status) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (r.code, r.title, r.category_id, r.value, r.status)
                    for r in data.records
                ],
            )
    return True


def main() -> int:
    """Запустити заповнення та вивести зрозуміле повідомлення."""
    try:
        added = seed_database()
    except (OSError, ValueError, ValidationError) as error:
        print(f"Початкові дані некоректні, зміни не збережено: {error}")
        return 1
    except sqlite3.Error as error:
        print(f"Помилка бази даних, усі зміни скасовано: {error}")
        return 1
    if added:
        print("Базу заповнено: 3 категорії та 8 записів.")
    else:
        print("База вже містить дані, заповнення пропущено; дані не змінено.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
