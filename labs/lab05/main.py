"""Запуск: python -m labs.lab05.main --input-dir ... --output-dir ... (завдання 5)."""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05.analysis import AnalysisError, build_summary, clean_data, group_summary
from labs.lab05.parsing import PageStructureError, parse_page
from shared.student import VARIANT_NUMBER

PAGE_FILES = ("page_1.html", "page_2.html")
VARIANTS = {
    9: {
        "domain": "Погода: добове спостереження станції",
        "x": "Кількість опадів, мм",
        "y": "Швидкість вітру, м/с",
        "threshold": 15,
    },
}


class InputError(RuntimeError):
    """Вхідні або вихідні шляхи непридатні для запуску."""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Лабораторна 5: HTML → аналітичний звіт"
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        required=True,
        help="каталог з page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir", type=Path, required=True, help="новий або порожній каталог"
    )
    return parser.parse_args(argv)


def load_raw(input_dir: Path) -> pd.DataFrame:
    """Читає обидві сторінки в UTF-8 і повертає первинну таблицю."""
    records = []
    for name in PAGE_FILES:
        path = input_dir / name
        try:
            html = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise InputError(f"файл не знайдено: {path}") from None
        except UnicodeDecodeError:
            raise InputError(f"файл не в кодуванні UTF-8: {path}") from None
        except OSError as error:
            raise InputError(f"не вдалося прочитати {path}: {error.strerror}") from None
        records.extend(parse_page(html, name))
    return pd.DataFrame(records)


def check_output_dir(output_dir: Path) -> None:
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        raise InputError(
            f"каталог результатів непорожній, перезапис заборонено: {output_dir}"
        )


def write_outputs(
    output_dir: Path, tables: dict[str, pd.DataFrame], summary: dict
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(
            output_dir / name, index=False, encoding="utf-8", date_format="%Y-%m-%d"
        )
    text = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
    (output_dir / "summary.json").write_text(text + "\n", encoding="utf-8")


def print_report(
    settings: dict, groups: pd.DataFrame, summary: dict, output_dir: Path
) -> None:
    q, stats = summary["quality"], summary["numpy_summary"]
    corr = summary["correlation"]
    print(f"Варіант {summary['variant']}: {settings['domain']}")
    print(
        f"x — {settings['x']}; y — {settings['y']}; відбір: y >= {summary['threshold']}"
    )
    print(
        f"Рядки: {q['raw_count']} = {q['rejected_count']} відхилено + "
        f"{q['duplicate_count']} дублікатів + {q['clean_count']} чистих "
        f"(з них без y: {q['missing_y_count']})"
    )
    print(groups.to_string(index=False, float_format="{:.2f}".format))
    if stats["mean_y"] is not None:
        print(
            f"Усі відомі y: середнє {stats['mean_y']:.3f}, std (ddof=0) {stats['std_y']:.3f}"
        )
    for name, item in {"overall": corr["overall"], **corr["by_group"]}.items():
        r = "—" if item["r"] is None else f"{item['r']:+.4f}"
        print(f"  r[{name}] = {r}  ({item['status']}, пар: {item['pairs']})")
    print(f"Готово: 4 файли записано до {output_dir}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = VARIANTS.get(VARIANT_NUMBER)
    if settings is None:
        print(
            f"Помилка: немає налаштувань для варіанта {VARIANT_NUMBER}", file=sys.stderr
        )
        return 1

    try:
        check_output_dir(args.output_dir)
        raw = load_raw(args.input_dir)
        clean, rejected, quality = clean_data(raw)
        if clean.empty:
            raise AnalysisError("після очищення не лишилося жодного придатного рядка")
        groups = group_summary(clean, settings["threshold"])
        summary = build_summary(clean, quality, VARIANT_NUMBER, settings["threshold"])
    except (InputError, PageStructureError) as error:
        print(f"Помилка вхідних даних: {error}", file=sys.stderr)
        return 1
    except AnalysisError as error:
        print(f"Помилка обчислення: {error}", file=sys.stderr)
        return 1

    tables = {"clean.csv": clean, "rejected.csv": rejected, "group_summary.csv": groups}
    try:
        write_outputs(args.output_dir, tables, summary)
    except (OSError, ValueError) as error:
        print(
            f"Помилка запису до {args.output_dir}: {error}. Результат неповний.",
            file=sys.stderr,
        )
        return 1

    print_report(settings, groups, summary, args.output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
