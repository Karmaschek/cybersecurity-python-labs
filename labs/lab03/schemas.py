"""Pydantic-моделі запитів і відповідей."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["new", "in_progress", "done"]


class CategoryCreate(BaseModel):
    """Тіло запиту для створення категорії."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=40, description="Назва категорії")


class CategoryRead(BaseModel):
    """Категорія у відповіді."""

    id: int
    name: str


class RecordCreate(BaseModel):
    """Тіло запиту для створення запису (id задає база даних)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    code: str = Field(
        min_length=3, max_length=40, description="Унікальний код вимірювання"
    )
    title: str = Field(min_length=3, max_length=120, description="Назва вимірювання")
    category_id: int = Field(gt=0, strict=True, description="Ідентифікатор категорії")
    value: float = Field(
        ge=0,
        strict=True,
        allow_inf_nan=False,
        description="Тривалість опрацювання, хвилини (>= 0)",
    )
    status: Status = Field(description="Стан перевірки вимірювання")


class RecordReplace(RecordCreate):
    """Тіло запиту PUT: усі змінювані поля обов’язкові."""


class RecordRead(RecordCreate):
    """Запис у відповіді разом з назвою категорії."""

    id: int
    category_name: str


class StudentRead(BaseModel):
    """Дані студента."""

    student_name: str
    group_name: str
    variant_number: int


class PingRead(BaseModel):
    """Відповідь перевірки доступності."""

    status: str


class ErrorRead(BaseModel):
    """Повідомлення про помилку."""

    detail: str
