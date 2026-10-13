"""Точка входу: python -m labs.lab02.main {demo|analyze}."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from labs.lab02 import task1, task2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m labs.lab02.main",
        description="ЛР №2: ООП-демо та аудитор HTTP-заголовків (варіант 9)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="демонстрація Завдання 1 (User/Session/AuditLog)")

    an = sub.add_parser("analyze", help="аудит HTTP-заголовків (Завдання 2)")
    an.add_argument(
        "--headers-file", type=Path, required=True, help="JSON із заголовками"
    )
    an.add_argument(
        "--output-csv",
        type=Path,
        default=Path("labs/lab02/data/headers_audit.csv"),
        help="шлях до CSV-звіту",
    )
    an.add_argument("--strict", action="store_true", help="сувора перевірка значень")
    an.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="рівень логування",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        task1.run_demo()
        return 0
    return task2.run(args)


if __name__ == "__main__":
    sys.exit(main())
