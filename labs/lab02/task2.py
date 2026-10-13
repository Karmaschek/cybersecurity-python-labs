"""Завдання 2 (варіант 9): аудитор безпеки HTTP-заголовків відповідей."""

from __future__ import annotations

import csv
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("headers_audit")

# Вага кожного обов'язкового заголовка у підсумковому індексі (разом 90).
SECURITY_HEADERS: dict[str, int] = {
    "Strict-Transport-Security": 25,
    "Content-Security-Policy": 30,
    "X-Frame-Options": 20,
    "X-Content-Type-Options": 15,
}
# Заголовки, що можуть розкривати версію ПЗ; відсутність витоку дає по 5 балів.
LEAK_HEADERS = ("Server", "X-Powered-By")
NO_LEAK_BONUS = 5
HSTS_MIN_AGE = 31_536_000  # 1 рік, для режиму --strict
# Назва/версія: Apache/2.4.41, PHP/7.4.3, "nginx 1.18.0"
VERSION_RE = re.compile(r"[A-Za-z][\w.\-]*[/ ]v?\d+(?:\.\d+)+")
URL_KEYS = ("url", "resource", "target", "host", "name", "site")
HEADERS_KEYS = ("headers", "response_headers")


@dataclass
class ResourceReport:
    resource: str
    score: int
    grade: str
    status: str
    missing: list[str] = field(default_factory=list)
    leaks: list[tuple[str, str]] = field(default_factory=list)


def load_resources(path: Path) -> list[tuple[str, dict[str, str]]]:
    """Читає JSON і повертає [(ресурс, {заголовок_у_нижньому_регістрі: значення})]."""
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)

    pairs: list[tuple[str, dict]] = []
    if isinstance(data, dict):
        pairs = [(str(k), v) for k, v in data.items() if isinstance(v, dict)]
    elif isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            name = next((str(item[k]) for k in URL_KEYS if k in item), "unknown")
            hdrs = next(
                (item[k] for k in HEADERS_KEYS if isinstance(item.get(k), dict)), None
            )
            if hdrs is None:
                hdrs = {k: v for k, v in item.items() if k not in URL_KEYS}
            pairs.append((name, hdrs))
    if not pairs:
        raise ValueError(
            "Невідомий формат JSON: очікується словник або список ресурсів"
        )

    result = []
    for name, hdrs in pairs:
        norm = {
            str(k).lower(): ", ".join(map(str, v)) if isinstance(v, list) else str(v)
            for k, v in hdrs.items()
        }
        result.append((name, norm))
    return result


def is_value_strong(header: str, value: str) -> bool:
    """Перевірка якості значення (лише в режимі --strict)."""
    v = value.strip().lower()
    if header == "Strict-Transport-Security":
        m = re.search(r"max-age=(\d+)", v)
        return bool(m) and int(m.group(1)) >= HSTS_MIN_AGE
    if header == "X-Content-Type-Options":
        return v == "nosniff"
    if header == "X-Frame-Options":
        return v in {"deny", "sameorigin"}
    if header == "Content-Security-Policy":
        return "unsafe-inline" not in v and "unsafe-eval" not in v
    return True


def grade_for(score: int) -> str:
    for limit, letter in ((95, "A+"), (85, "A"), (75, "B"), (60, "C"), (40, "D")):
        if score >= limit:
            return letter
    return "F"


def audit_resource(name: str, headers: dict[str, str], strict: bool) -> ResourceReport:
    score = 0
    missing: list[str] = []
    for header, weight in SECURITY_HEADERS.items():
        value = headers.get(header.lower())
        if value is None:
            missing.append(header)
        elif strict and not is_value_strong(header, value):
            missing.append(f"{header} (weak)")
        else:
            score += weight

    leaks: list[tuple[str, str]] = []
    for header in LEAK_HEADERS:
        value = headers.get(header.lower())
        if value and VERSION_RE.search(value):
            leaks.append((header, value))
        else:
            score += NO_LEAK_BONUS

    if score >= 80 and not (strict and (missing or leaks)):
        status = "PASS"
    elif score >= 50:
        status = "WARN"
    else:
        status = "FAIL"
    return ResourceReport(name, score, grade_for(score), status, missing, leaks)


def write_csv(reports: list[ResourceReport], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["resource", "score", "grade", "status", "missing_headers", "leaks"]
        )
        for r in reports:
            leaks = "; ".join(f"{h}: {v}" for h, v in r.leaks)
            writer.writerow(
                [r.resource, r.score, r.grade, r.status, "; ".join(r.missing), leaks]
            )


def print_report(reports: list[ResourceReport]) -> None:
    print(f"{'Target Resource':<38}{'Score':<14}{'Status':<8}Missing Security Headers")
    print("-" * 100)
    for r in reports:
        score = f"{r.score}/100 ({r.grade})"
        print(
            f"{r.resource:<38}{score:<14}{r.status:<8}{', '.join(r.missing) or 'None'}"
        )
    print("\n=== Server Software Leak Alerts ===")
    leaks = [(r.resource, h, v) for r in reports for h, v in r.leaks]
    if not leaks:
        print("No version leaks detected.")
    for resource, header, value in leaks:
        print(f"[LEAK] {resource} leaks version in '{header}': {value}")


def run(args) -> int:
    logging.basicConfig(level=args.log_level, format="[%(levelname)s] %(message)s")
    logger.info("Auditing HTTP response headers from %s...", args.headers_file)
    try:
        resources = load_resources(args.headers_file)
    except FileNotFoundError:
        logger.error("File not found: %s", args.headers_file)
        return 1
    except (json.JSONDecodeError, ValueError) as exc:
        logger.error("Cannot parse %s: %s", args.headers_file, exc)
        return 1

    reports = [audit_resource(n, h, args.strict) for n, h in resources]
    for r in reports:
        for header in r.missing:
            logger.warning("%s: missing/weak header %s", r.resource, header)

    print_report(reports)
    try:
        write_csv(reports, args.output_csv)
    except OSError as exc:
        logger.error("Cannot write %s: %s", args.output_csv, exc)
        return 1
    logger.info("Header audit report generated at %s", args.output_csv)
    if args.strict and any(r.status != "PASS" for r in reports):
        return 2
    return 0
