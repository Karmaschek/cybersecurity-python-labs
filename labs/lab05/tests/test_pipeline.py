import json
import math

import pandas as pd
import pytest

from labs.lab05.analysis import build_summary, clean_data, correlation, group_summary
from labs.lab05.main import main
from labs.lab05.parsing import PageStructureError, parse_page


def card(record_id="A-1", date="2026-10-19", group="group-1", x="1", y="10"):
    return (
        f'<article class="measurement" data-id="{record_id}"><time datetime="{date}"></time>'
        f'<span class="group"> {group} </span><span class="x"> {x} </span>'
        f'<span class="y"> {y} </span></article>'
    )


def page(*cards):
    return f'<aside><span class="y">999</span></aside><main id="measurements">{"".join(cards)}</main>'


def raw_table(*rows):
    """rows: кортежі (record_id, group, x, y) → первинна таблиця."""
    return pd.DataFrame(
        {
            "source_file": "page_1.html",
            "card_index": i,
            "record_id": rid,
            "observed_at": "2026-10-19",
            "group": group,
            "x": x,
            "y": y,
        }
        for i, (rid, group, x, y) in enumerate(rows, start=1)
    )


def test_parse_takes_cards_only_inside_container():
    records = parse_page(page(card(y="12,5")), "page_1.html")
    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "A-1",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "1",
            "y": "12,5",
        }
    ]


def test_parse_reports_missing_container():
    with pytest.raises(PageStructureError):
        parse_page("<html><body>немає даних</body></html>", "page_1.html")


def test_clean_converts_comma_keeps_missing_and_rejects_text():
    raw = raw_table(
        ("A", "group-1", "1", "12,5"),
        ("B", "group-1", "2", "—"),
        ("C", "group-1", "3", "abc"),
    )
    clean, rejected, quality = clean_data(raw)

    assert clean["record_id"].tolist() == ["A", "B"]
    assert clean.loc[0, "y"] == pytest.approx(12.5)
    assert math.isnan(clean.loc[1, "y"])
    assert rejected["record_id"].tolist() == ["C"]
    assert rejected.loc[0, "reason"].startswith("y ")
    assert quality["missing_y_count"] == 1


def test_duplicate_keeps_first_valid_record():
    raw = raw_table(("A", "group-1", "1", "5"), ("A", "group-2", "9", "9"))
    clean, _, quality = clean_data(raw)

    assert clean[["group", "card_index"]].values.tolist() == [["group-1", 1]]
    assert quality == {
        "raw_count": 2,
        "rejected_count": 0,
        "duplicate_count": 1,
        "clean_count": 1,
        "missing_y_count": 0,
    }


def test_control_example_from_section_6_2():
    raw = raw_table(
        ("A", "group-1", "1", "10"),
        ("B", "group-1", "2", ""),
        ("C", "group-1", "3", "30"),
    )
    clean, _, quality = clean_data(raw)
    row = group_summary(clean, threshold=30).iloc[0]
    summary = build_summary(clean, quality, variant=1, threshold=30)

    assert (row["rows"], row["known_y"], row["missing_y"], row["above_count"]) == (
        3,
        2,
        1,
        1,
    )
    assert row["mean_y"] == pytest.approx(20) and row["median_y"] == pytest.approx(20)
    assert summary["numpy_summary"] == {
        "mean_y": pytest.approx(20),
        "std_y": pytest.approx(10),
    }
    expected = {"pairs": 2, "r": None, "status": "insufficient_data"}
    assert summary["correlation"] == {
        "overall": expected,
        "by_group": {"group-1": expected},
    }


def test_perfect_negative_correlation():
    result = correlation(pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [3.0, 2.0, 1.0]}))
    assert result["status"] == "ok"
    assert result["r"] == pytest.approx(-1)


def test_constant_column_gives_constant_input():
    result = correlation(pd.DataFrame({"x": [5.0, 5.0, 5.0], "y": [1.0, 2.0, 3.0]}))
    assert result == {"pairs": 3, "r": None, "status": "constant_input"}


def test_main_writes_four_files_and_refuses_overwrite(tmp_path, capsys):
    data = tmp_path / "data"
    data.mkdir()
    (data / "page_1.html").write_text(
        page(card("A", x="1", y="1"), card("B", x="2", y="2")), encoding="utf-8"
    )
    (data / "page_2.html").write_text(
        page(card("C", x="3", y="4"), card("A")), encoding="utf-8"
    )
    out = tmp_path / "out"

    assert main(["--input-dir", str(data), "--output-dir", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "clean.csv",
        "group_summary.csv",
        "rejected.csv",
        "summary.json",
    ]
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["quality"]["duplicate_count"] == 1
    assert summary["correlation"]["overall"]["status"] == "ok"

    assert main(["--input-dir", str(data), "--output-dir", str(out)]) == 1
    assert "непорожній" in capsys.readouterr().err


def test_main_reports_missing_file(tmp_path, capsys):
    assert (
        main(["--input-dir", str(tmp_path), "--output-dir", str(tmp_path / "out")]) == 1
    )
    assert "page_1.html" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
