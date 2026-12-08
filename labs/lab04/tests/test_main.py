"""Тести командного інтерфейсу: коди завершення, stdout/stderr, локальний режим."""

import json
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client, main

CVE_ID = "CVE-2099-10001"

EXPECTED_SAMPLE_REPORT = {
    "cve_id": "CVE-2099-10001",
    "variant": 9,
    "description": "Synthetic vulnerability for offline API testing.",
    "vuln_status": "Analyzed",
    "cvss_version": "3.1",
    "score": 9.8,
    "score_source": "nvd@nist.gov",
    "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
    "rule": {"threshold": 5.0, "field": "attackVector", "expected": "LOCAL"},
    "observed": "NETWORK",
    "decision": "other",
}


@pytest.fixture(autouse=True)
def variant_9(monkeypatch):
    """Тести CLI не залежать від того, що записано в shared/student.py."""
    monkeypatch.setattr(main, "VARIANT_NUMBER", 9)


@pytest.fixture
def no_network(monkeypatch):
    """Двійник клієнта, який фіксує будь-яку спробу піти в мережу."""
    fake_fetch = Mock(side_effect=AssertionError("мережевий запит не очікувався"))
    monkeypatch.setattr(api_client, "fetch_response", fake_fetch)
    return fake_fetch


# --- локальний режим -------------------------------------------------------


def test_local_run_prints_report(sample_path, no_network, capsys):
    code = main.main(["--cve", CVE_ID, "--input", str(sample_path)])
    out, err = capsys.readouterr()

    assert code == 0
    assert json.loads(out) == EXPECTED_SAMPLE_REPORT
    assert err == ""
    no_network.assert_not_called()


def test_missing_file(tmp_path, no_network, capsys):
    code = main.main(["--cve", CVE_ID, "--input", str(tmp_path / "missing.json")])
    out, err = capsys.readouterr()

    assert code == 1
    assert out == ""
    assert "файл не знайдено" in err


def test_invalid_json_file(tmp_path, no_network, capsys):
    broken = tmp_path / "broken.json"
    broken.write_text('{"vulnerabilities": [', encoding="utf-8")

    code = main.main(["--cve", CVE_ID, "--input", str(broken)])
    out, err = capsys.readouterr()

    assert code == 1
    assert out == ""
    assert "некоректний JSON" in err
    assert "Traceback" not in err


def test_wrong_structure_in_file(tmp_path, no_network, capsys):
    wrong = tmp_path / "wrong.json"
    wrong.write_text('{"vulnerabilities": {}}', encoding="utf-8")

    code = main.main(["--cve", CVE_ID, "--input", str(wrong)])
    out, err = capsys.readouterr()

    assert code == 1
    assert out == ""
    assert "Помилка в даних NVD" in err


def test_not_found_is_success(tmp_path, no_network, capsys):
    empty = tmp_path / "empty.json"
    empty.write_text('{"vulnerabilities": []}', encoding="utf-8")

    code = main.main(["--cve", CVE_ID, "--input", str(empty)])
    out, _ = capsys.readouterr()

    assert code == 0
    assert json.loads(out)["decision"] == "not_found"


# --- аргументи та варіант --------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        "cve-2021-44228",
        "CVE-21-44228",
        "CVE-2021-123",
        "CVE-2021-44228x",
        " CVE-2021-44228",
    ],
)
def test_bad_cve_format_exits_with_2(value, no_network, capsys):
    with pytest.raises(SystemExit) as exc_info:
        main.main(["--cve", value])

    assert exc_info.value.code == 2
    assert "неправильний ідентифікатор" in capsys.readouterr().err


def test_cve_is_required(no_network):
    with pytest.raises(SystemExit) as exc_info:
        main.main([])
    assert exc_info.value.code == 2


@pytest.mark.parametrize("variant", [0, 16, True, "9", None])
def test_bad_variant_number(monkeypatch, sample_path, variant, capsys):
    monkeypatch.setattr(main, "VARIANT_NUMBER", variant)

    code = main.main(["--cve", CVE_ID, "--input", str(sample_path)])
    out, err = capsys.readouterr()

    assert code == 2
    assert out == ""
    assert "VARIANT_NUMBER" in err


# --- мережевий режим (клієнт підмінено) -------------------------------------


def test_network_mode_uses_client(monkeypatch, sample_payload, capsys):
    fake_fetch = Mock(return_value=sample_payload)
    monkeypatch.setattr(api_client, "fetch_response", fake_fetch)

    code = main.main(["--cve", CVE_ID])
    out, _ = capsys.readouterr()

    assert code == 0
    assert json.loads(out) == EXPECTED_SAMPLE_REPORT
    fake_fetch.assert_called_once_with(CVE_ID)


@pytest.mark.parametrize(
    "error, message",
    [
        (requests.Timeout("secret details"), "таймаут"),
        (requests.ConnectionError("secret details"), "не вдалося з'єднатися"),
        (
            requests.exceptions.JSONDecodeError("secret details", "{", 1),
            "не є коректним JSON",
        ),
        (api_client.UnexpectedStatusError(204), "204"),
    ],
)
def test_network_errors(monkeypatch, error, message, capsys):
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))

    code = main.main(["--cve", CVE_ID])
    out, err = capsys.readouterr()

    assert code == 1
    assert out == ""
    assert message in err
    assert "secret details" not in err


def test_http_error_shows_only_status(monkeypatch, capsys):
    response = Mock(spec=requests.Response)
    response.status_code = 404
    error = requests.HTTPError("404 Client Error: secret body", response=response)
    monkeypatch.setattr(api_client, "fetch_response", Mock(side_effect=error))

    code = main.main(["--cve", CVE_ID])
    out, err = capsys.readouterr()

    assert code == 1
    assert out == ""
    assert "статус 404" in err
    assert "secret body" not in err
