"""Тести HTTP-клієнта: підміняється requests.get, а викликається справжня fetch_response()."""

from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

CVE_ID = "CVE-2099-10001"
EMPTY_PAYLOAD = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}


def make_response(status_code=200, payload=None):
    """Двійник відповіді Requests."""
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload
    return response


def patch_get(monkeypatch, response=None, error=None):
    fake_get = Mock(return_value=response, side_effect=error)
    monkeypatch.setattr(api_client.requests, "get", fake_get)
    return fake_get


# --- заголовки -------------------------------------------------------------


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  fake-key-123  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-key-123",
    }


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_key_is_ignored(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


# --- запит -----------------------------------------------------------------


def test_fetch_uses_expected_request(monkeypatch):
    response = make_response(payload=EMPTY_PAYLOAD)
    fake_get = patch_get(monkeypatch, response)

    assert api_client.fetch_response(CVE_ID) == EMPTY_PAYLOAD
    fake_get.assert_called_once_with(
        "https://services.nvd.nist.gov/rest/json/cves/2.0",
        params={"cveId": CVE_ID},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_sends_key_in_header_not_in_url(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "fake-key-123")
    fake_get = patch_get(monkeypatch, make_response(payload=EMPTY_PAYLOAD))

    api_client.fetch_response(CVE_ID)

    kwargs = fake_get.call_args.kwargs
    assert kwargs["headers"]["apiKey"] == "fake-key-123"
    assert kwargs["params"] == {"cveId": CVE_ID}


def test_http_error_is_raised(monkeypatch):
    response = make_response(status_code=500)
    response.raise_for_status.side_effect = requests.HTTPError(response=response)
    patch_get(monkeypatch, response)

    with pytest.raises(requests.HTTPError):
        api_client.fetch_response(CVE_ID)
    response.json.assert_not_called()


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_network_errors_are_raised(monkeypatch, error):
    patch_get(monkeypatch, error=error("boom"))
    with pytest.raises(error):
        api_client.fetch_response(CVE_ID)


@pytest.mark.parametrize("status", [204, 301])
def test_non_200_status_is_rejected(monkeypatch, status):
    # raise_for_status() не піднімає винятків для 2xx і 3xx, тому перевіряємо статус окремо
    response = make_response(status_code=status)
    patch_get(monkeypatch, response)

    with pytest.raises(api_client.UnexpectedStatusError):
        api_client.fetch_response(CVE_ID)


def test_invalid_json_is_raised(monkeypatch):
    response = make_response()
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    patch_get(monkeypatch, response)

    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(CVE_ID)
