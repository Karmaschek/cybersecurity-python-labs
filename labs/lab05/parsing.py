"""Розбір HTML-сторінки на первинні записи (завдання 1)."""

from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = f"{CONTAINER_SELECTOR} article.measurement"
TEXT_FIELDS = ("group", "x", "y")


class PageStructureError(ValueError):
    """Сторінка не містить контейнера з картками."""


def _text(card: Tag, selector: str) -> str:
    """Текст першого елемента всередині картки або "", якщо елемента немає."""
    element = card.select_one(selector)
    return element.get_text(" ", strip=True) if element else ""


def _attr(element: Tag | None, name: str) -> str:
    """Значення атрибута без пробілів по краях або "", якщо його немає."""
    if element is None:
        return ""
    return str(element.get(name) or "").strip()


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Повертає по одному словнику на кожну картку main#measurements article.measurement.

    Усі поля лишаються рядками: числа перетворює модуль analysis.
    """
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one(CONTAINER_SELECTOR) is None:
        raise PageStructureError(
            f"{source_file}: немає контейнера {CONTAINER_SELECTOR}"
        )

    cards = soup.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері немає карток article.measurement"
        )

    return [
        {
            "source_file": source_file,
            "card_index": index,
            "record_id": _attr(card, "data-id"),
            "observed_at": _attr(card.select_one("time"), "datetime"),
            **{field: _text(card, f".{field}") for field in TEXT_FIELDS},
        }
        for index, card in enumerate(cards, start=1)
    ]
