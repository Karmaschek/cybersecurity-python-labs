"""Тести перевірки даних і правила варіанта 9 (score >= 5.0 і attackVector == LOCAL)."""

import copy

import pytest

from labs.lab04.analysis import build_report, extract_record

CVE_ID = "CVE-2099-10001"
VARIANT = 9


def cve_of(payload: dict) -> dict:
    return payload["vulnerabilities"][0]["cve"]


def cvss_data_of(payload: dict) -> dict:
    return cve_of(payload)["metrics"]["cvssMetricV31"][0]["cvssData"]


def make_metric(
    score, attack_vector="LOCAL", metric_type="Primary", source="nvd@nist.gov"
):
    return {
        "source": source,
        "type": metric_type,
        "cvssData": {
            "version": "3.1",
            "baseScore": score,
            "attackVector": attack_vector,
        },
    }


def analyze(payload: dict) -> dict:
    record = extract_record(payload, CVE_ID)
    return build_report(record, CVE_ID, VARIANT)


# --- правило варіанта ------------------------------------------------------


def test_sample_gives_other_for_variant_9(sample_payload):
    report = analyze(sample_payload)
    assert report["observed"] == "NETWORK"
    assert report["score"] == 9.8
    assert report["decision"] == "other"


@pytest.mark.parametrize(
    "score, expected",
    [
        (4.9, "other"),  # нижче порога
        (5.0, "review"),  # рівно на порозі
        (5.1, "review"),  # вище порога
    ],
)
def test_threshold_with_local_vector(sample_payload, score, expected):
    data = cvss_data_of(sample_payload)
    data["attackVector"] = "LOCAL"
    data["baseScore"] = score

    assert analyze(sample_payload)["decision"] == expected


def test_high_score_with_other_vector_is_other(sample_payload):
    cvss_data_of(sample_payload)["baseScore"] = 10.0  # attackVector лишається NETWORK
    assert analyze(sample_payload)["decision"] == "other"


def test_report_contains_rule_of_variant(sample_payload):
    report = analyze(sample_payload)
    assert report["rule"] == {
        "threshold": 5.0,
        "field": "attackVector",
        "expected": "LOCAL",
    }
    assert report["variant"] == 9


# --- not_found, rejected, insufficient_data --------------------------------


def test_empty_search_result_is_not_found():
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}

    record = extract_record(payload, CVE_ID)
    report = build_report(record, CVE_ID, VARIANT)

    assert record is None
    assert report == {
        "cve_id": CVE_ID,
        "variant": 9,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": 5.0, "field": "attackVector", "expected": "LOCAL"},
        "observed": None,
        "decision": "not_found",
    }


def test_rejected_ignores_scores(sample_payload):
    cve_of(sample_payload)["vulnStatus"] = "Rejected"
    data = cvss_data_of(sample_payload)
    data["attackVector"] = "LOCAL"  # навіть "підхожа" оцінка не аналізується

    report = analyze(sample_payload)

    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Synthetic vulnerability for offline API testing."
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_status_is_insufficient_data(sample_payload):
    del cve_of(sample_payload)["vulnStatus"]

    report = analyze(sample_payload)

    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["score"] is None


def test_missing_metrics_is_insufficient_data(sample_payload):
    del cve_of(sample_payload)["metrics"]
    assert analyze(sample_payload)["decision"] == "insufficient_data"


def test_missing_cvss_v31_is_insufficient_data(sample_payload):
    cve_of(sample_payload)["metrics"] = {"cvssMetricV2": []}
    assert analyze(sample_payload)["decision"] == "insufficient_data"


def test_empty_cvss_v31_list_is_insufficient_data(sample_payload):
    cve_of(sample_payload)["metrics"]["cvssMetricV31"] = []
    assert analyze(sample_payload)["decision"] == "insufficient_data"


def test_missing_variant_field_is_insufficient_data(sample_payload):
    del cvss_data_of(sample_payload)["attackVector"]

    report = analyze(sample_payload)

    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8  # оцінка є, бракує лише поля варіанта
    assert report["observed"] is None


# --- вибір оцінки ----------------------------------------------------------


def test_primary_has_priority_over_earlier_secondary(sample_payload):
    cve_of(sample_payload)["metrics"]["cvssMetricV31"] = [
        make_metric(4.0, metric_type="Secondary", source="secondary@example.invalid"),
        make_metric(6.0, metric_type="Primary", source="nvd@nist.gov"),
    ]

    report = analyze(sample_payload)

    assert report["score"] == 6.0
    assert report["score_source"] == "nvd@nist.gov"
    assert report["decision"] == "review"


def test_first_metric_is_used_without_primary(sample_payload):
    cve_of(sample_payload)["metrics"]["cvssMetricV31"] = [
        make_metric(4.0, metric_type="Secondary", source="first@example.invalid"),
        make_metric(9.0, metric_type="Secondary", source="second@example.invalid"),
    ]

    report = analyze(sample_payload)

    assert report["score"] == 4.0
    assert report["score_source"] == "first@example.invalid"
    assert report["decision"] == "other"


def test_missing_optional_report_fields_become_none(sample_payload):
    cve_of(sample_payload)["metrics"]["cvssMetricV31"] = [
        {"cvssData": {"baseScore": 7.5, "attackVector": "LOCAL"}}
    ]

    report = analyze(sample_payload)

    assert report["cvss_version"] is None
    assert report["score_source"] is None
    assert report["vector"] is None
    assert report["decision"] == "review"


def test_first_non_empty_english_description_is_used(sample_payload):
    cve_of(sample_payload)["descriptions"] = [
        {"lang": "es", "value": "Descripción"},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "Real description"},
    ]
    assert analyze(sample_payload)["description"] == "Real description"


def test_payload_is_not_modified(sample_payload):
    original = copy.deepcopy(sample_payload)
    analyze(sample_payload)
    assert sample_payload == original


# --- помилки в даних -------------------------------------------------------


@pytest.mark.parametrize("value", [None, "local", "", 5, ["LOCAL"]])
def test_invalid_variant_field_raises(sample_payload, value):
    cvss_data_of(sample_payload)["attackVector"] = value
    record = extract_record(sample_payload, CVE_ID)

    with pytest.raises(ValueError):
        build_report(record, CVE_ID, VARIANT)


@pytest.mark.parametrize(
    "score", ["9.8", True, None, float("nan"), float("inf"), -0.1, 10.1]
)
def test_invalid_base_score_raises(sample_payload, score):
    cvss_data_of(sample_payload)["baseScore"] = score
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


def test_missing_base_score_raises(sample_payload):
    del cvss_data_of(sample_payload)["baseScore"]
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"vulnerabilities": None},
        {"totalResults": 0},
        {"vulnerabilities": [{}]},
        {"vulnerabilities": ["CVE-2099-10001"]},
    ],
)
def test_broken_response_structure_raises(payload):
    with pytest.raises(ValueError):
        extract_record(payload, CVE_ID)


def test_two_records_raise(sample_payload):
    sample_payload["vulnerabilities"].append(
        copy.deepcopy(sample_payload["vulnerabilities"][0])
    )
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


def test_other_cve_id_raises(sample_payload):
    with pytest.raises(ValueError):
        extract_record(sample_payload, "CVE-2021-44228")


@pytest.mark.parametrize("metrics", [None, [], "metrics"])
def test_metrics_of_wrong_type_raise(sample_payload, metrics):
    cve_of(sample_payload)["metrics"] = metrics
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize("entries", [None, {}, [None], ["metric"]])
def test_cvss_v31_of_wrong_type_raises(sample_payload, entries):
    cve_of(sample_payload)["metrics"]["cvssMetricV31"] = entries
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize(
    "field, value",
    [
        ("version", "3.0"),
        ("version", ""),
        ("vectorString", 123),
    ],
)
def test_invalid_optional_cvss_fields_raise(sample_payload, field, value):
    cvss_data_of(sample_payload)[field] = value
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


def test_missing_cvss_data_raises(sample_payload):
    del cve_of(sample_payload)["metrics"]["cvssMetricV31"][0]["cvssData"]
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize("status", ["", None, 1])
def test_invalid_status_raises(sample_payload, status):
    cve_of(sample_payload)["vulnStatus"] = status
    with pytest.raises(ValueError):
        extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize("variant", [0, 16, True, "9"])
def test_build_report_rejects_bad_variant(variant):
    with pytest.raises(ValueError):
        build_report(None, CVE_ID, variant)
