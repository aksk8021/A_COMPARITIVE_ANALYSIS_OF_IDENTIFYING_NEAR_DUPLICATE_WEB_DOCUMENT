from pathlib import Path

import pytest
import requests

from Localhost import app as app_module
from Localhost.validate_document_dataset import (
    extract_document_words,
    find_duplicate_pairs,
    load_urls,
    validate_url,
)


@pytest.fixture()
def client():
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as test_client:
        yield test_client


def test_root_route_returns_root_template(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"hello world" in response.data


def test_existing_document_route_returns_document(client):
    response = client.get("/p1")
    assert response.status_code == 200


def test_missing_document_route_returns_404(client):
    response = client.get("/p803")
    assert response.status_code == 404


@pytest.mark.parametrize("url", ["", "   ", "ftp://example.com/page", "not-a-url", "http:///missing-host", "http://example.com:bad/path", "http://example.com/a b"])
def test_validate_url_rejects_invalid_values(url):
    with pytest.raises(ValueError):
        validate_url(url)


def test_validate_url_accepts_http_and_https():
    assert validate_url(" https://example.com/doc ") == "https://example.com/doc"
    assert validate_url("http://127.0.0.1:8000/p1") == "http://127.0.0.1:8000/p1"


def test_extract_document_words_rejects_empty_paragraph_content(monkeypatch):
    class FakeResponse:
        text = "<html><body><div>No paragraph element</div></body></html>"

        @staticmethod
        def raise_for_status():
            return None

    monkeypatch.setattr("Localhost.validate_document_dataset.requests.get", lambda *args, **kwargs: FakeResponse())

    with pytest.raises(ValueError, match="No paragraph text"):
        extract_document_words("http://example.com/page")


def test_extract_document_words_limits_word_count(monkeypatch):
    class FakeResponse:
        text = "<p>one two three four</p>"

        @staticmethod
        def raise_for_status():
            return None

    monkeypatch.setattr("Localhost.validate_document_dataset.requests.get", lambda *args, **kwargs: FakeResponse())

    assert extract_document_words("http://example.com/page", word_limit=2) == ["one", "two"]


def test_extract_document_words_raises_for_http_failure(monkeypatch):
    def fail_request(*args, **kwargs):
        raise requests.Timeout("request timed out")

    monkeypatch.setattr("Localhost.validate_document_dataset.requests.get", fail_request)

    with pytest.raises(requests.Timeout):
        extract_document_words("http://example.com/page")


def test_find_duplicate_pairs_compares_each_pair_once(monkeypatch):
    content_by_url = {
        "http://example.com/a": ["same", "text"],
        "http://example.com/b": ["same", "text"],
        "http://example.com/c": ["different", "text"],
    }
    monkeypatch.setattr(
        "Localhost.validate_document_dataset.extract_document_words",
        lambda url, word_limit, timeout: content_by_url[url],
    )

    result = find_duplicate_pairs(list(content_by_url), word_limit=400, timeout=15)

    assert result == [("http://example.com/a", "http://example.com/b")]


def test_load_urls_rejects_invalid_excel_url(monkeypatch, tmp_path: Path):
    import pandas as pd

    monkeypatch.setattr(
        "Localhost.validate_document_dataset.pd.read_excel",
        lambda path: pd.DataFrame({"links": ["https://example.com/a", "bad-url"]}),
    )

    excel_path = tmp_path / "urls.xlsx"
    excel_path.touch()

    with pytest.raises(ValueError, match="Excel row 3"):
        load_urls(excel_path)


def test_load_urls_requires_links_column(monkeypatch, tmp_path: Path):
    import pandas as pd

    monkeypatch.setattr(
        "Localhost.validate_document_dataset.pd.read_excel",
        lambda path: pd.DataFrame({"url": ["https://example.com/a"]}),
    )

    excel_path = tmp_path / "urls.xlsx"
    excel_path.touch()

    with pytest.raises(ValueError, match="'links' column"):
        load_urls(excel_path)
