"""Клієнт NVD CVE API 2.0: заголовки запиту та один GET-запит."""

import os

import requests

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"

# (час на встановлення з'єднання, час очікування даних від сервера), секунди
REQUEST_TIMEOUT = (3.05, 10)


class UnexpectedStatusError(Exception):
    """Сервер відповів без HTTP-помилки, але статус не 200 (наприклад, 204 або 3xx)."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"неочікуваний статус відповіді: {status_code}")
        self.status_code = status_code


def build_headers() -> dict[str, str]:
    """Повертає заголовки запиту.

    Ключ читається зі змінної NVD_API_KEY саме під час виклику.
    Якщо змінної немає або вона порожня (чи лише з пробілів) - працюємо без ключа.
    """
    headers = {"Accept": "application/json"}
    api_key = os.getenv("NVD_API_KEY", "").strip()
    if api_key:
        headers["apiKey"] = api_key
    return headers


def fetch_response(cve_id: str) -> object:
    """Виконує один GET-запит до NVD і повертає декодований JSON.

    Винятки Requests (Timeout, ConnectionError, HTTPError, JSONDecodeError)
    тут не перехоплюються - зрозумілі повідомлення про них формує main.py.
    Структура даних тут не перевіряється, це робить analysis.extract_record().
    """
    response = requests.get(
        NVD_API_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=REQUEST_TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
