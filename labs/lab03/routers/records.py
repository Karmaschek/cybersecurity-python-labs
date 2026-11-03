"""Маршрути для роботи із записами."""

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, Path, Query

from .. import repository
from ..schemas import ErrorRead, RecordCreate, RecordRead, RecordReplace, Status

router = APIRouter(prefix="/records", tags=["Записи"])

_NOT_FOUND = {"model": ErrorRead, "description": "Запис або категорію не знайдено"}
_CONFLICT = {"model": ErrorRead, "description": "Дублікат унікального значення code"}

RecordId = Annotated[int, Path(gt=0, description="Ідентифікатор запису (додатне ціле)")]


def _category_missing() -> HTTPException:
    """Сформувати помилку 404 для неіснуючої категорії."""
    return HTTPException(status_code=404, detail="Категорію не знайдено")


def _record_missing() -> HTTPException:
    """Сформувати помилку 404 для неіснуючого запису."""
    return HTTPException(status_code=404, detail="Запис не знайдено")


def _duplicate(error: repository.DuplicateError) -> HTTPException:
    """Сформувати помилку 409 для дубліката."""
    return HTTPException(status_code=409, detail=str(error))


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Список записів із фільтрами",
    description=(
        "Фільтри поєднуються через AND. Результат відсортовано за `id` "
        "за зростанням. Якщо збігів немає, повертається порожній список."
    ),
)
def list_records(
    category_id: Annotated[
        int | None, Query(gt=0, description="Лише записи цієї категорії")
    ] = None,
    status: Annotated[Status | None, Query(description="Лише з цим статусом")] = None,
    min_value: Annotated[
        float | None,
        Query(ge=0, allow_inf_nan=False, description="Тривалість >= min_value, хв"),
    ] = None,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=120,
            description="Буквальний підрядок у title (з урахуванням регістру)",
        ),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Максимальна кількість записів")
    ] = 20,
    offset: Annotated[int, Query(ge=0, description="Скільки записів пропустити")] = 0,
) -> list[dict]:
    """Отримати список записів."""
    return repository.list_records(
        category_id=category_id,
        status=status,
        min_value=min_value,
        q=q,
        limit=limit,
        offset=offset,
    )


# Маршрут /bulk оголошено до маршрутів з параметром шляху для наочності.
@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=201,
    summary="Пакетне створення записів",
    description="Від 1 до 100 записів зберігаються атомарно: усі або жоден.",
    responses={404: _NOT_FOUND, 409: _CONFLICT},
)
def create_records_bulk(
    items: Annotated[list[RecordCreate], Body(min_length=1, max_length=100)],
) -> list[dict]:
    """Створити пакет записів в одній транзакції."""
    try:
        return repository.create_records_bulk([item.model_dump() for item in items])
    except repository.CategoryNotFoundError as error:
        raise _category_missing() from error
    except repository.DuplicateError as error:
        raise _duplicate(error) from error


@router.post(
    "",
    response_model=RecordRead,
    status_code=201,
    summary="Створити запис",
    responses={404: _NOT_FOUND, 409: _CONFLICT},
)
def create_record(payload: RecordCreate) -> dict:
    """Створити один запис."""
    try:
        return repository.create_record(payload.model_dump())
    except repository.CategoryNotFoundError as error:
        raise _category_missing() from error
    except repository.DuplicateError as error:
        raise _duplicate(error) from error


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    summary="Отримати запис за id",
    responses={404: _NOT_FOUND},
)
def get_record(record_id: RecordId) -> dict:
    """Отримати один запис."""
    try:
        return repository.get_record(record_id)
    except repository.RecordNotFoundError as error:
        raise _record_missing() from error


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Повністю замінити запис",
    description="Усі п’ять змінюваних полів обов’язкові; `id` не змінюється.",
    responses={404: _NOT_FOUND, 409: _CONFLICT},
)
def replace_record(record_id: RecordId, payload: RecordReplace) -> dict:
    """Замінити змінювані поля запису."""
    try:
        return repository.replace_record(record_id, payload.model_dump())
    except repository.RecordNotFoundError as error:
        raise _record_missing() from error
    except repository.CategoryNotFoundError as error:
        raise _category_missing() from error
    except repository.DuplicateError as error:
        raise _duplicate(error) from error


@router.delete(
    "/{record_id}",
    status_code=204,
    summary="Видалити запис",
    responses={404: _NOT_FOUND},
)
def delete_record(record_id: RecordId) -> None:
    """Видалити запис за id."""
    try:
        repository.delete_record(record_id)
    except repository.RecordNotFoundError as error:
        raise _record_missing() from error
