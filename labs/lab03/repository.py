"""Параметризовані SQL-запити до таблиць categories і records."""

import sqlite3
from contextlib import closing
from typing import Any

from .database import get_connection


class RepositoryError(Exception):
    """Базовий клас помилок шару доступу до даних."""


class RecordNotFoundError(RepositoryError):
    """Запис із указаним id не існує."""


class CategoryNotFoundError(RepositoryError):
    """Категорія з указаним id не існує."""


class DuplicateError(RepositoryError):
    """Порушено унікальність code запису або назви категорії."""


class CategoryNotEmptyError(RepositoryError):
    """Категорія містить записи, тому її не можна видалити."""


_RECORD_SELECT = (
    "SELECT r.id, r.code, r.title, r.category_id, "
    "c.name AS category_name, r.value, r.status "
    "FROM records AS r JOIN categories AS c ON c.id = r.category_id"
)

_INSERT_RECORD = (
    "INSERT INTO records (code, title, category_id, value, status) "
    "VALUES (?, ?, ?, ?, ?)"
)


def _connect() -> sqlite3.Connection:
    """Відкрити з’єднання, що повертає рядки як sqlite3.Row."""
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    return connection


def _is_unique_violation(error: sqlite3.IntegrityError) -> bool:
    """Перевірити, що IntegrityError спричинено порушенням UNIQUE."""
    return "UNIQUE constraint failed" in str(error)


def _category_exists(connection: sqlite3.Connection, category_id: int) -> bool:
    """Перевірити існування категорії."""
    row = connection.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    return row is not None


def _fetch_record(
    connection: sqlite3.Connection, record_id: int
) -> dict[str, Any] | None:
    """Прочитати запис разом із назвою категорії."""
    row = connection.execute(
        _RECORD_SELECT + " WHERE r.id = ?", (record_id,)
    ).fetchone()
    return dict(row) if row is not None else None


def _record_params(data: dict[str, Any]) -> tuple[Any, ...]:
    """Зібрати параметри INSERT/UPDATE у фіксованому порядку."""
    return (
        data["code"],
        data["title"],
        data["category_id"],
        data["value"],
        data["status"],
    )


# --- Категорії --------------------------------------------------------------


def create_category(name: str) -> dict[str, Any]:
    """Створити категорію й повернути її разом з id."""
    with closing(_connect()) as connection:
        try:
            with connection:
                cursor = connection.execute(
                    "INSERT INTO categories (name) VALUES (?)", (name,)
                )
        except sqlite3.IntegrityError as error:
            if _is_unique_violation(error):
                raise DuplicateError("Категорія з такою назвою вже існує") from error
            raise
        return {"id": cursor.lastrowid, "name": name}


def list_categories() -> list[dict[str, Any]]:
    """Повернути всі категорії за зростанням id."""
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT id, name FROM categories ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]


def delete_category(category_id: int) -> None:
    """Видалити порожню категорію."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if not _category_exists(connection, category_id):
                    raise CategoryNotFoundError(category_id)
                used = connection.execute(
                    "SELECT COUNT(*) FROM records WHERE category_id = ?",
                    (category_id,),
                ).fetchone()[0]
                if used > 0:
                    raise CategoryNotEmptyError(category_id)
                connection.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
        except sqlite3.IntegrityError as error:
            # Запасний захист: ON DELETE RESTRICT спрацював на рівні БД.
            raise CategoryNotEmptyError(category_id) from error


# --- Записи -----------------------------------------------------------------


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    """Додати запис і повернути його разом із category_name."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if not _category_exists(connection, data["category_id"]):
                    raise CategoryNotFoundError(data["category_id"])
                cursor = connection.execute(_INSERT_RECORD, _record_params(data))
                created = _fetch_record(connection, cursor.lastrowid)
        except sqlite3.IntegrityError as error:
            if _is_unique_violation(error):
                raise DuplicateError("Запис із таким code вже існує") from error
            raise
        assert created is not None
        return created


def get_record(record_id: int) -> dict[str, Any]:
    """Повернути запис за id."""
    with closing(_connect()) as connection:
        record = _fetch_record(connection, record_id)
        if record is None:
            raise RecordNotFoundError(record_id)
        return record


def list_records(
    *,
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Повернути записи з фільтрами (через AND) і поділом на сторінки."""
    conditions: list[str] = []
    params: list[Any] = []
    # SQL-фрагменти нижче — фіксовані рядки; значення йдуть лише в params.
    if category_id is not None:
        conditions.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        conditions.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        conditions.append("instr(r.title, ?) > 0")
        params.append(q)

    query = _RECORD_SELECT
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY r.id ASC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with closing(_connect()) as connection:
        rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def replace_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Повністю замінити змінювані поля запису; id не змінюється."""
    with closing(_connect()) as connection:
        try:
            with connection:
                if _fetch_record(connection, record_id) is None:
                    raise RecordNotFoundError(record_id)
                if not _category_exists(connection, data["category_id"]):
                    raise CategoryNotFoundError(data["category_id"])
                connection.execute(
                    "UPDATE records SET code = ?, title = ?, category_id = ?, "
                    "value = ?, status = ? WHERE id = ?",
                    (*_record_params(data), record_id),
                )
                updated = _fetch_record(connection, record_id)
        except sqlite3.IntegrityError as error:
            if _is_unique_violation(error):
                raise DuplicateError("Запис із таким code вже існує") from error
            raise
        assert updated is not None
        return updated


def delete_record(record_id: int) -> None:
    """Видалити запис за id."""
    with closing(_connect()) as connection:
        with connection:
            if _fetch_record(connection, record_id) is None:
                raise RecordNotFoundError(record_id)
            connection.execute("DELETE FROM records WHERE id = ?", (record_id,))


def create_records_bulk(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Атомарно додати пакет записів в одній транзакції.

    Якщо будь-який елемент має неіснуючу категорію або дублікат code,
    транзакція скасовується й жоден елемент не зберігається.
    """
    with closing(_connect()) as connection:
        try:
            with connection:
                for category_id in sorted({item["category_id"] for item in items}):
                    if not _category_exists(connection, category_id):
                        raise CategoryNotFoundError(category_id)
                new_ids = [
                    connection.execute(_INSERT_RECORD, _record_params(item)).lastrowid
                    for item in items
                ]
                created = [_fetch_record(connection, new_id) for new_id in new_ids]
        except sqlite3.IntegrityError as error:
            if _is_unique_violation(error):
                raise DuplicateError("Дублікат code у пакеті або в базі") from error
            raise
        return [record for record in created if record is not None]
