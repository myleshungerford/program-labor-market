import pytest

from labor_market.acquire import downloader


class _FakeResp:
    def __init__(self, status_code, content=b""):
        self.status_code = status_code
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise downloader.requests.HTTPError(str(self.status_code), response=self)


def test_cache_hit_returns_without_network(tmp_path, monkeypatch):
    dest = tmp_path / "already.txt"
    dest.write_text("cached")
    monkeypatch.setattr(downloader.requests, "get", _no_network)
    assert downloader.download("http://example.invalid/x", dest, user_agent="t") == dest
    assert dest.read_text() == "cached"


def test_sends_user_agent_and_saves(tmp_path, monkeypatch):
    seen = {}

    def fake_get(url, headers, timeout):
        seen.update(headers)
        return _FakeResp(200, b"data")

    monkeypatch.setattr(downloader.requests, "get", fake_get)
    dest = downloader.download(
        "http://example.invalid/x", tmp_path / "f.bin", user_agent="ua-1"
    )
    assert seen["User-Agent"] == "ua-1"
    assert dest.read_bytes() == b"data"


def test_failure_names_the_file_to_place_by_hand(tmp_path, monkeypatch):
    dest = tmp_path / "missing.bin"
    monkeypatch.setattr(downloader.requests, "get", lambda *a, **k: _FakeResp(404))
    with pytest.raises(RuntimeError, match="missing.bin"):
        downloader.download(
            "http://example.invalid/missing", dest, user_agent="t", retries=1
        )
    assert not dest.exists()  # never leave a partial file


def test_client_errors_are_not_retried(tmp_path, monkeypatch):
    calls = []

    def fake_get(*a, **k):
        calls.append(1)
        return _FakeResp(403)

    monkeypatch.setattr(downloader.requests, "get", fake_get)
    with pytest.raises(RuntimeError, match="contact email"):
        downloader.download(
            "http://example.invalid/x", tmp_path / "x", user_agent="t", retries=4
        )
    assert len(calls) == 1


def _no_network(*a, **k):
    raise AssertionError("network called")


def test_query_string_never_logged_or_shown(tmp_path, monkeypatch, caplog):
    # Signed download links carry a temporary token in the query string.
    url = "https://example.invalid/file.csv?X-Amz-Security-Token=SECRET123"
    monkeypatch.setattr(downloader.requests, "get", lambda *a, **k: _FakeResp(200, b"ok"))
    with caplog.at_level("INFO"):
        downloader.download(url, tmp_path / "ok.csv", user_agent="t")
    assert "SECRET123" not in caplog.text and "file.csv" in caplog.text

    monkeypatch.setattr(downloader.requests, "get", lambda *a, **k: _FakeResp(404))
    with pytest.raises(RuntimeError) as e:
        downloader.download(url, tmp_path / "bad.csv", user_agent="t", retries=1)
    assert "SECRET123" not in str(e.value)
