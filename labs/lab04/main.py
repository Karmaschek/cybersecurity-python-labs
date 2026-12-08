"""Консольна утиліта: запис CVE з NVD + звіт за правилом варіанта.

Приклад:
    python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")

EXIT_OK = 0
EXIT_DATA_ERROR = 1
EXIT_USAGE_ERROR = 2


class SourceError(Exception):
    """Не вдалося отримати чи прочитати дані (повідомлення вже зрозуміле людині)."""


def cve_id(value: str) -> str:
    """Тип аргументу --cve: повний збіг із шаблоном CVE-РРРР-NNNN..."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"неправильний ідентифікатор {value!r}, очікується формат CVE-2021-44228"
        )
    return value


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Розбирає аргументи командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab04.main",
        description="Перегляд запису CVE з NVD і перевірка за правилом варіанта.",
    )
    parser.add_argument("--cve", required=True, type=cve_id, help="ідентифікатор CVE")
    parser.add_argument(
        "--input",
        type=Path,
        help="локальний JSON-файл з відповіддю NVD (тоді запит у мережу не робиться)",
    )
    return parser.parse_args(argv)


def is_valid_variant(value: object) -> bool:
    """Номер варіанта: ціле число 1-15, але не bool."""
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 15


def load_response(path: Path) -> object:
    """Читає UTF-8 JSON-файл з відповіддю NVD."""
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def read_local(path: Path) -> object:
    """Локальний режим: файл -> JSON, помилки перетворюються на SourceError."""
    try:
        return load_response(path)
    except FileNotFoundError:
        raise SourceError(f"файл не знайдено: {path}") from None
    except OSError as error:
        raise SourceError(
            f"не вдалося прочитати файл {path}: {error.strerror}"
        ) from None
    except UnicodeDecodeError:
        raise SourceError(f"файл {path} не в кодуванні UTF-8") from None
    except json.JSONDecodeError as error:
        raise SourceError(
            f"файл {path} містить некоректний JSON (рядок {error.lineno}, стовпець {error.colno})"
        ) from None


def read_remote(cve: str) -> object:
    """Мережевий режим: один запит до NVD, помилки перетворюються на SourceError.

    Текст винятків Requests навмисно не виводиться: там може бути зайве
    (адреса, частина відповіді), тому пишемо власні короткі повідомлення.
    """
    try:
        return api_client.fetch_response(cve)
    # JSONDecodeError з Requests теж є RequestException, тому він має йти першим
    except requests.exceptions.JSONDecodeError:
        raise SourceError("відповідь NVD не є коректним JSON") from None
    except requests.Timeout:
        raise SourceError("сервер NVD не відповів вчасно (таймаут)") from None
    except requests.ConnectionError:
        raise SourceError("не вдалося з'єднатися з сервером NVD") from None
    except requests.HTTPError as error:
        status = (
            error.response.status_code if error.response is not None else "невідомий"
        )
        raise SourceError(
            f"сервер NVD повернув HTTP-помилку, статус {status}"
        ) from None
    except api_client.UnexpectedStatusError as error:
        raise SourceError(
            f"неочікуваний статус відповіді NVD: {error.status_code}"
        ) from None
    except requests.RequestException:
        raise SourceError("не вдалося виконати запит до NVD") from None


def main(argv: list[str] | None = None) -> int:
    """Точка входу. Повертає код завершення: 0 - звіт сформовано, 1 - помилка даних,
    2 - неправильні аргументи чи номер варіанта."""
    if not is_valid_variant(VARIANT_NUMBER):
        print(
            "Помилка: VARIANT_NUMBER у shared/student.py має бути цілим числом від 1 до 15",
            file=sys.stderr,
        )
        return EXIT_USAGE_ERROR

    args = parse_args(argv)

    try:
        payload = read_local(args.input) if args.input else read_remote(args.cve)
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except SourceError as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return EXIT_DATA_ERROR
    except ValueError as error:
        print(f"Помилка в даних NVD: {error}", file=sys.stderr)
        return EXIT_DATA_ERROR

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
