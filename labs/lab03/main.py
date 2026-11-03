"""FastAPI-застосунок: ініціалізація, службові маршрути, обробка помилок."""

import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from shared import student

from .config import APP_DESCRIPTION, APP_TITLE
from .database import initialize_database
from .routers import categories, records
from .schemas import PingRead, StudentRead

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Під час запуску створити відсутні таблиці, не змінюючи дані."""
    initialize_database()
    yield


app = FastAPI(title=APP_TITLE, description=APP_DESCRIPTION, lifespan=lifespan)
app.include_router(categories.router)
app.include_router(records.router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request, error: RequestValidationError
) -> JSONResponse:
    """Повернути 422 без вхідних значень (вони можуть бути NaN або Infinity)."""
    details = [
        {"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.exception_handler(sqlite3.Error)
async def sqlite_error_handler(request: Request, error: sqlite3.Error) -> JSONResponse:
    """Записати технічну помилку в журнал і повернути клієнту безпечну відповідь."""
    logger.error(
        "Помилка SQLite під час %s %s: %r", request.method, request.url.path, error
    )
    return JSONResponse(
        status_code=500, content={"detail": "Внутрішня помилка сервера"}
    )


@app.get("/ping", response_model=PingRead, tags=["Службові"], summary="Перевірка API")
def ping() -> dict[str, str]:
    """Перевірити доступність API."""
    return {"status": "ok"}


@app.get(
    "/student",
    response_model=StudentRead,
    tags=["Службові"],
    summary="Дані студента",
)
def get_student() -> dict[str, str | int]:
    """Повернути ПІБ, групу та номер варіанта."""
    return {
        "student_name": student.STUDENT_NAME,
        "group_name": student.GROUP_NAME,
        "variant_number": student.VARIANT_NUMBER,
    }
