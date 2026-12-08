"""Перевірка відповіді NVD і застосування правила варіанта.

Функції цього модуля працюють лише з переданими аргументами: нічого не читають,
не друкують і не змінюють отриманий payload. Порушення контракту -> ValueError.
"""

import math
from typing import Any

# Варіант -> (поріг, поле cvssData, очікуване значення)
VARIANT_RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}

# Допустимі значення полів cvssData (CVSS v3.1)
ALLOWED_VALUES: dict[str, set[str]] = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": {"NONE", "LOW", "HIGH"},
    "integrityImpact": {"NONE", "LOW", "HIGH"},
    "availabilityImpact": {"NONE", "LOW", "HIGH"},
}


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевіряє відповідь NVD і повертає внутрішній запис або None, якщо запису немає.

    Формат запису:
        {
            "vuln_status": str | None,
            "description": str | None,   # перший непорожній опис англійською
            "cvss": None | {
                "version": str | None,
                "score": int | float,
                "source": str | None,
                "vector": str | None,
                "data": dict,            # копія cvssData вибраної оцінки
            },
        }

    "cvss" дорівнює None, якщо оцінки CVSS v3.1 немає, а також для статусу
    Rejected або відсутнього статусу (тоді оцінки взагалі не аналізуються).
    """
    _require(isinstance(payload, dict), "відповідь має бути JSON-об'єктом")

    vulnerabilities = payload.get("vulnerabilities")
    _require(isinstance(vulnerabilities, list), "поле vulnerabilities має бути списком")
    if not vulnerabilities:
        return None
    if len(vulnerabilities) > 1:
        raise ValueError("у vulnerabilities очікувався щонайбільше один запис")

    item = vulnerabilities[0]
    _require(
        isinstance(item, dict) and isinstance(item.get("cve"), dict),
        "елемент vulnerabilities має містити об'єкт cve",
    )
    cve = item["cve"]
    if cve.get("id") != cve_id:
        raise ValueError("cve.id не збігається із запитаним ідентифікатором")

    status = _optional_string(cve, "vulnStatus")
    record: dict[str, Any] = {
        "vuln_status": status,
        "description": _english_description(cve),
        "cvss": None,
    }
    if status is None or status == "Rejected":
        return record

    record["cvss"] = _select_cvss(cve)
    return record


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта до запису і повертає словник звіту.

    Порядок станів: not_found -> rejected -> insufficient_data -> review / other.
    """
    if isinstance(variant, bool) or variant not in VARIANT_RULES:
        raise ValueError("номер варіанта має бути цілим числом від 1 до 15")
    threshold, field, expected = VARIANT_RULES[variant]

    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]

    if record["vuln_status"] == "Rejected":
        report["decision"] = "rejected"
        return report

    cvss = record["cvss"]
    if record["vuln_status"] is None or cvss is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = cvss["version"]
    report["score"] = cvss["score"]
    report["score_source"] = cvss["source"]
    report["vector"] = cvss["vector"]

    if field not in cvss["data"]:
        report["decision"] = "insufficient_data"
        return report

    observed = cvss["data"][field]
    if not isinstance(observed, str) or observed not in ALLOWED_VALUES[field]:
        raise ValueError(f"недопустиме значення поля {field}: {observed!r}")
    report["observed"] = observed

    if cvss["score"] >= threshold and observed == expected:
        report["decision"] = "review"
    else:
        report["decision"] = "other"
    return report


# --- допоміжні перевірки ---------------------------------------------------


def _require(condition: bool, message: str) -> None:
    """Порушення контракту даних -> ValueError (саме його вимагає завдання)."""
    if not condition:
        raise ValueError(message)


def _optional_string(container: dict[str, Any], key: str) -> str | None:
    """None, якщо поля немає; інакше поле має бути непорожнім рядком."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"поле {key} має бути непорожнім рядком")
    return value


def _english_description(cve: dict[str, Any]) -> str | None:
    """Повертає перший непорожній опис англійською або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    _require(isinstance(descriptions, list), "поле descriptions має бути списком")

    for entry in descriptions:
        _require(
            isinstance(entry, dict)
            and isinstance(entry.get("lang"), str)
            and isinstance(entry.get("value"), str),
            "кожен опис має містити рядки lang і value",
        )

    for entry in descriptions:
        if entry["lang"] == "en" and entry["value"].strip():
            return entry["value"]
    return None


def _select_cvss(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Вибирає оцінку CVSS v3.1: перша Primary, а якщо її немає - перша у списку."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    _require(isinstance(metrics, dict), "поле metrics має бути об'єктом")

    if "cvssMetricV31" not in metrics:
        return None
    entries = metrics["cvssMetricV31"]
    _require(isinstance(entries, list), "поле cvssMetricV31 має бути списком")
    if not entries:
        return None
    _require(
        all(isinstance(entry, dict) for entry in entries),
        "елементи cvssMetricV31 мають бути об'єктами",
    )

    chosen = next((e for e in entries if e.get("type") == "Primary"), entries[0])

    cvss_data = chosen.get("cvssData")
    _require(isinstance(cvss_data, dict), "поле cvssData має бути об'єктом")

    version = _optional_string(cvss_data, "version")
    if version is not None and version != "3.1":
        raise ValueError(f"очікувалась версія CVSS 3.1, отримано {version!r}")

    return {
        "version": version,
        "score": _check_score(cvss_data.get("baseScore")),
        "source": _optional_string(chosen, "source"),
        "vector": _optional_string(cvss_data, "vectorString"),
        "data": dict(cvss_data),
    }


def _check_score(score: Any) -> int | float:
    """baseScore має бути скінченним числом від 0 до 10 (bool не рахується)."""
    # bool - підклас int, тому True пройшов би просту перевірку isinstance
    _require(
        isinstance(score, (int, float)) and not isinstance(score, bool),
        "baseScore має бути числом",
    )
    _require(
        math.isfinite(score) and 0 <= score <= 10,
        "baseScore має бути в межах від 0 до 10",
    )
    return score
