"""Маршрути для роботи з категоріями."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from .. import repository
from ..schemas import CategoryCreate, CategoryRead, ErrorRead

router = APIRouter(prefix="/categories", tags=["Категорії"])


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Список категорій",
    description="Повертає всі категорії за зростанням `id`.",
)
def list_categories() -> list[dict]:
    """Отримати список категорій."""
    return repository.list_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=201,
    summary="Створити категорію",
    responses={409: {"model": ErrorRead, "description": "Така назва вже існує"}},
)
def create_category(payload: CategoryCreate) -> dict:
    """Створити нову категорію."""
    try:
        return repository.create_category(payload.name)
    except repository.DuplicateError as error:
        raise HTTPException(
            status_code=409, detail="Категорія з такою назвою вже існує"
        ) from error


@router.delete(
    "/{category_id}",
    status_code=204,
    summary="Видалити порожню категорію",
    responses={
        404: {"model": ErrorRead, "description": "Категорію не знайдено"},
        409: {"model": ErrorRead, "description": "Категорія містить записи"},
    },
)
def delete_category(
    category_id: Annotated[
        int, Path(gt=0, description="Ідентифікатор категорії (додатне ціле)")
    ],
) -> None:
    """Видалити категорію, якщо в ній немає записів."""
    try:
        repository.delete_category(category_id)
    except repository.CategoryNotFoundError as error:
        raise HTTPException(status_code=404, detail="Категорію не знайдено") from error
    except repository.CategoryNotEmptyError as error:
        raise HTTPException(
            status_code=409, detail="Категорія містить записи, видалення неможливе"
        ) from error
